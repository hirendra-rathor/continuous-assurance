"""Resolve a declared release matrix into striped native and compatibility cases."""

from __future__ import annotations

from copy import deepcopy
import json
import re

from packaging.utils import canonicalize_name, parse_wheel_filename
from packaging.version import Version, InvalidVersion

from .contracts import ROOT, QualificationError, digest, validate
from .acquisition import INDEX_URLS
from .sandbox import check_host

WINDOWS_TARGET = "Windows-x86_64"
DEFAULT_TARGETS = ("Linux-x86_64", "Linux-aarch64", "Darwin-x86_64", "Darwin-arm64", WINDOWS_TARGET)


def normalize_request(request: dict) -> dict:
    validate("request", request)
    request = deepcopy(request)
    request.setdefault("targets", list(DEFAULT_TARGETS))
    for field in (request, *([request["previous"]] if "previous" in request else [])):
        try:
            version = Version(field["version"])
        except InvalidVersion as exc:
            raise QualificationError("invalid-version", "Supply one PEP 440 version, not a range or URL.") from exc
        if version.local is not None:
            raise QualificationError("invalid-version", "Public-index candidates cannot use a local version.")
        field["version"] = str(version)
    versions = request["python_versions"]
    minors = [int(version.split(".")[1]) for version in versions]
    if minors != list(range(11, max(minors) + 1)):
        raise QualificationError("python-coverage", "List every Python minor from 3.11 through the selected newest version, in order.")
    if "previous" in request and Version(request["previous"]["version"]) >= Version(request["version"]):
        raise QualificationError("invalid-previous", "The upgrade baseline must precede the candidate.")
    filenames = set()
    for artifact in request.get("expected_artifacts", []):
        try:
            name, version, _, _ = parse_wheel_filename(artifact["filename"])
        except ValueError as exc:
            raise QualificationError("invalid-artifact", str(exc)) from exc
        if canonicalize_name(name) != request["package"] or version != Version(request["version"]):
            raise QualificationError("invalid-artifact", "Publisher artifacts must identify the requested package and version.")
        if artifact["filename"] in filenames:
            raise QualificationError("duplicate-artifact", artifact["filename"])
        filenames.add(artifact["filename"])
    return request


def _compatibility(platforms: list[str]):
    for platform in platforms:
        if platform == "win_amd64":
            continue  # win_amd64 declares an architecture without an OS minimum.
        match = re.fullmatch(r"(manylinux|musllinux|macosx)_(\d+)_(\d+)_(?:x86_64|aarch64|arm64)", platform)
        if not match:
            raise QualificationError("unsupported-wheel-tag", f"Declare compatibility coverage for {platform} before planning.")
        family, major, minor = match.groups()
        yield {"manylinux": "glibc", "musllinux": "musl", "macosx": "macos"}[family], f"{major}.{minor}"


def make_plan(request: dict) -> dict:
    request = normalize_request(request)
    release = json.loads((ROOT / "distribution/opa/release.json").read_text())
    targets, versions = request["targets"], request["python_versions"]
    cases = []

    def add(target, python, environment, minimum=None):
        case = {"id": f"{target}-{environment}-py{python}", "target": target, "python": python,
                "environment": environment,
                "wheel_platforms": release["targets"].get(target, {}).get("platform", "").split(".")}
        if case["wheel_platforms"] == [""]:
            case["wheel_platforms"] = []
        if minimum is not None:
            case["minimum"] = minimum
        cases.append(case)

    # Keep the Linux/macOS Python and minimum-OS assignments stable when Windows is selected.
    striped = [target for target in targets if target != WINDOWS_TARGET] or targets
    for index in range(max(len(striped), len(versions))):
        add(striped[index % len(striped)], versions[index % len(versions)], "native")
    if WINDOWS_TARGET in targets and WINDOWS_TARGET not in striped:
        add(WINDOWS_TARGET, versions[0], "native")
    for index, target in enumerate(striped):
        platforms = release["targets"].get(target, {}).get("platform")
        if platforms:
            for environment, minimum in _compatibility(platforms.split(".")):
                add(target, versions[index % len(versions)], environment, minimum)
    exclusions = [{"target": target, "reason": "Not selected by this request."}
                  for target in release["targets"] if target not in targets]
    plan = {"scope": "installation", "request": request, "support_digest": digest(release),
            "cases": cases, "exclusions": exclusions}
    from .journey_contracts import journey_plan
    journeys = journey_plan(request, cases)
    if journeys is not None:
        plan["journeys"] = journeys
    plan["plan_id"] = digest(plan)
    validate("plan", plan)
    return plan


def validate_plan(plan: dict) -> None:
    validate("plan", plan)
    if plan != make_plan(plan["request"]):
        raise QualificationError("plan-mismatch", "Plan content or packaging support changed. Generate a new plan.")


def installation_coverage(plan: dict, results: list[dict]) -> dict:
    """Compare complete case identities; installation coverage never qualifies a release."""
    validate_plan(plan)
    expected = {case["id"]: case for case in plan["cases"]}
    found = {}
    for result in results:
        validate("result", result)
        if result["scope"] != "installation":
            raise QualificationError("result-scope", "Installation coverage requires installation-scope results.")
        case = result["case"]
        if result["plan_id"] != plan["plan_id"] or expected.get(case["id"]) != case:
            raise QualificationError("result-mismatch", "Result belongs to another plan or environment case.")
        if case["id"] in found:
            raise QualificationError("duplicate-result", case["id"])
        if result["outcome"] == "installed":
            validate_installed_artifact(plan, result)
        found[case["id"]] = result["outcome"]
    missing = sorted(expected.keys() - found.keys())
    failed = sorted(key for key, outcome in found.items() if outcome != "installed")
    return {"scope": "installation", "plan_id": plan["plan_id"], "missing": missing, "failed": failed,
            "outcome": "incomplete" if missing else "failed" if failed else "complete",
            "release_qualified": False, "exclusions": deepcopy(plan["exclusions"])}


def validate_installed_artifact(plan: dict, result: dict) -> None:
    """Recheck retained host and artifact identity for either successful scope."""
    case = result["case"]
    try:
        check_host(case, result["environment"])
    except QualificationError as exc:
        raise QualificationError("result-mismatch", "Observed environment does not satisfy the recorded case.") from exc
    artifact = result["artifact"]
    try:
        name, version, _, tags = parse_wheel_filename(artifact["filename"])
        installed_version = Version(result["installed"]["version"])
    except ValueError as exc:
        raise QualificationError("result-mismatch", "Result does not identify a wheel and installed version.") from exc
    request = plan["request"]
    expected_hashes = {item["filename"]: item["sha256"] for item in request.get("expected_artifacts", [])}
    if (name != request["package"] or version != Version(request["version"])
            or installed_version != Version(request["version"])
            or artifact["index"] != request["index"]
            or artifact["index_url"] != INDEX_URLS[request["index"]]
            or not {tag.platform for tag in tags}.intersection(case["wheel_platforms"])
            or (expected_hashes and expected_hashes.get(artifact["filename"]) != artifact["sha256"])
            or artifact["publisher_verified"] != bool(expected_hashes)):
        raise QualificationError("result-mismatch", "Installed artifact does not match the candidate or publisher evidence.")
