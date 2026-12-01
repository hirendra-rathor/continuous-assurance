"""Plan reference-host user journeys and evaluate their retained stage evidence."""

from copy import deepcopy
from pathlib import PurePosixPath
from packaging.version import Version

from .contracts import QualificationError, validate

REFERENCE = "Linux-x86_64-native-py3.11"
FRESH_STAGES = ("environment", "acquire", "install", "identity", "activation", "setup", "smoke", "plugin",
                "preservation", "repeat-install", "repeat-identity", "repeat-setup", "repeat-smoke", "repeat-plugin", "repeat-preservation", "cleanup")
UPGRADE_STAGES = ("environment", "acquire", "install-previous", "previous-identity", "setup", "previous-smoke", "previous-plugin",
                  "upgrade", "identity", "activation", "smoke", "preservation-before-export", "plugin", "preservation", "cleanup")


def journey_plan(request, cases):
    selection = request.get("journeys")
    if selection is None:
        return None
    if not any(case["id"] == REFERENCE for case in cases):
        raise QualificationError("journey-reference", "Journeys require the native Linux x64 Python 3.11 case in the plan. "
                                 "Include Linux-x86_64 and list it first in targets to assign Python 3.11.")
    if (selection["upgrade"] == "previous-release") != ("previous" in request):
        raise QualificationError("journey-baseline", "Select previous-release with a predecessor, or first-release without one.")
    if selection.get("latest_stable") and Version(request["version"]).is_prerelease:
        raise QualificationError("journey-latest", "The unpinned installer cannot qualify a prerelease as latest stable.")
    routes = []
    names = ["manual", "installer-default", "installer-custom", "manual-upgrade", "automatic-upgrade"]
    if selection.get("latest_stable", False):
        names.append("installer-latest")
    for name in names:
        upgrade = name.endswith("upgrade")
        route = {"id": name, "disposition": "run", "stages": list(UPGRADE_STAGES if upgrade else FRESH_STAGES)}
        if upgrade and selection["upgrade"] == "first-release":
            route.update(disposition="not-applicable", reason="First release: no predecessor exists.")
        elif name != "manual" and name != "manual-upgrade" and (
            request["index"] != "pypi" or (upgrade and request["previous"]["index"] != "pypi")
        ):
            route.update(disposition="pending", reason="This public command requires candidate and baseline on production PyPI.")
        routes.append(route)
    return {"case_id": REFERENCE, "routes": routes}


def initial_routes(plan):
    return [{"id": route["id"], "outcome": route["disposition"] if route["disposition"] != "run" else "blocked",
             "stages": [{"id": name, "outcome": "blocked", "commands": []} for name in route["stages"]]
             if route["disposition"] == "run" else [],
             **({"reason": route["reason"]} if "reason" in route else {})}
            for route in plan["journeys"]["routes"]]


def overall_outcome(routes):
    if any(route["outcome"] == "failed" for route in routes):
        return "failed"
    if any(route["outcome"] not in {"passed", "not-applicable"} for route in routes):
        return "incomplete"
    return "passed"


def validate_journey_result(plan, result):
    validate("journey-result", result)
    if "journeys" not in plan or result["plan_id"] != plan["plan_id"] or result["case"] != next(
        case for case in plan["cases"] if case["id"] == plan["journeys"]["case_id"]
    ):
        raise QualificationError("journey-result-mismatch", "Journey evidence must identify the selected plan and reference case.")
    expected = plan["journeys"]["routes"]
    if [item["id"] for item in result["routes"]] != [item["id"] for item in expected]:
        raise QualificationError("journey-coverage", "Every planned journey must occur once, in plan order.")
    for route, declared in zip(result["routes"], expected, strict=True):
        if declared["disposition"] != "run":
            if route["outcome"] != declared["disposition"] or route["stages"] or route.get("reason") != declared["reason"]:
                raise QualificationError("journey-coverage", "Pending or inapplicable journeys cannot be reported as executed.")
            continue
        if route["outcome"] not in {"running", "blocked", "passed", "failed"} or [s["id"] for s in route["stages"]] != declared["stages"]:
            raise QualificationError("journey-coverage", "A required journey cannot omit, duplicate or reorder its stages.")
        if route["outcome"] == "passed" and any(s["outcome"] != "passed" for s in route["stages"]):
            raise QualificationError("journey-coverage", "Passing requires every declared stage to pass.")
        seen_nonpassing = False
        identity, profiles, plugins = None, None, {}
        for stage in route["stages"]:
            if stage["outcome"] != "passed":
                seen_nonpassing = True
                continue
            if seen_nonpassing:
                raise QualificationError("journey-coverage", "A dependent stage cannot pass after an unsuccessful prerequisite.")
            if stage["id"].endswith("smoke"):
                from .package_smoke import smoke_checks
                expected_checks = smoke_checks(None, case=result["case"], configure_profiles=False).checks
                checks = stage["observed"].get("checks", [])
                if ([c.get("id") for c in checks] != [c["id"] for c in expected_checks]
                        or any(c.get("outcome") != "passed" or not c.get("commands") or not c.get("observed") for c in checks)):
                    raise QualificationError("journey-coverage", "Journey smoke evidence must include every observing check and pass.")
            if stage["id"].endswith("identity"):
                _validate_identity(plan, result["case"], route, stage)
                if identity is not None and identity["runtime"] != stage["observed"]["runtime"]:
                    raise QualificationError("journey-result-mismatch", "Repeated installation and upgrade must reuse the route's runtime.")
                identity = stage["observed"]
            elif stage["id"] == "environment":
                profiles = stage["observed"].get("profiles_before")
            elif identity is not None:
                from .journey_observations import retained_stage
                try:
                    retained_stage(stage, identity, route["workspace"], profiles, plugins, result["case"])
                except (KeyError, TypeError, ValueError) as exc:
                    raise QualificationError("journey-result-mismatch", f"Retained {stage['id']} evidence contradicts its route: {exc}") from exc
        if route["outcome"] == "failed" and not any(s["outcome"] == "failed" for s in route["stages"]):
            raise QualificationError("journey-coverage", "A failed route requires a failed stage with a diagnostic.")
    if result["outcome"] != "running" and result["outcome"] != overall_outcome(result["routes"]):
        raise QualificationError("journey-coverage", "Overall outcome disagrees with the required journeys.")


def _retained_linux_path(value):
    """Interpret the reference host's resolved paths without consulting the reporter."""
    path = PurePosixPath(value)
    if not path.is_absolute() or ".." in path.parts:
        raise ValueError(f"Expected an absolute path without parent traversal: {value}")
    return path


def _validate_identity(plan, case, route, stage):
    """Recheck retained artifact and environment identity without a live workspace."""
    from .acquisition import INDEX_URLS
    from packaging.utils import parse_wheel_filename
    from .sandbox import check_host
    from .install import verify_installation
    try:
        observed = stage["observed"]
        request = {"package": plan["request"]["package"], **plan["request"]["previous"]} if stage["id"] == "previous-identity" else plan["request"]
        host = route["stages"][0]["observed"]["host"]
        check_host(case, host)
        check_host(case, observed["runtime_host"])
        artifact, installed, payload = observed["artifact"], observed["installation"], observed["payload"]
        role = "previous" if stage["id"] == "previous-identity" else "candidate"
        acquired = route["stages"][1]["observed"][role]
        runtime = _retained_linux_path(observed["runtime"])
        verify_installation(installed, request, runtime, path_for_check=_retained_linux_path)
        name, version, _, tags = parse_wheel_filename(artifact["filename"])
        publisher = {a["filename"]: a["sha256"] for a in request.get("expected_artifacts", [])}
        index_origin = route["id"].startswith("installer") or route["id"] == "automatic-upgrade"
        if (artifact != acquired or not runtime.is_relative_to(_retained_linux_path(route["workspace"]))
                or name != request["package"] or version != Version(request["version"])
                or Version(installed["version"]) != version or installed["prefix"] != observed["runtime"]
                or installed["editable"] or installed["user_site"]
                or artifact["index"] != request["index"] or artifact["index_url"] != INDEX_URLS[request["index"]]
                or not {tag.platform for tag in tags}.intersection(case["wheel_platforms"])
                or (publisher and publisher.get(artifact["filename"]) != artifact["sha256"])
                or artifact["publisher_verified"] != bool(publisher)
                or not observed["expected_files"] or payload["files"] != observed["expected_files"]
                or (payload["origin"] is not None if index_origin else
                    payload["origin"]["archive_info"]["hashes"]["sha256"] != artifact["sha256"])):
            raise ValueError("Mismatched artifact, installation or origin")
    except (KeyError, TypeError, ValueError, QualificationError) as exc:
        raise QualificationError("journey-result-mismatch", "Retained identity does not establish the planned artifact and host.") from exc


def journey_coverage(plan, results):
    from .plan import validate_plan
    validate_plan(plan)
    if "journeys" not in plan:
        raise QualificationError("journeys-not-selected", "Select journeys in the qualification request first.")
    if len(results) > 1:
        raise QualificationError("duplicate-result", "Select one journey attempt for the reference case.")
    for result in results:
        validate_journey_result(plan, result)
    return {"scope": "journeys", "plan_id": plan["plan_id"], "release_qualified": False,
            "outcome": ("complete" if results[0]["outcome"] == "passed" else
                        "failed" if results[0]["outcome"] == "failed" else "incomplete") if results else "incomplete",
            "missing": [] if results else [plan["journeys"]["case_id"]],
            "routes": deepcopy(results[0]["routes"]) if results else [], "exclusions": deepcopy(plan["exclusions"])}
