"""Run manually selected installation journeys and retain independent route evidence."""

from pathlib import Path

from .contracts import QualificationError, write_document
from .journey_contracts import initial_routes, overall_outcome, validate_journey_result
from .journey_steps import JourneySteps, selected_runtime
from .package_smoke import failure_diagnostic
from .plan import validate_plan
from .sandbox import Sandbox


def run_journeys(plan, case_id, *, interpreter, output, timeout=300, keep_workspace=False):
    validate_plan(plan)
    if "journeys" not in plan:
        raise QualificationError("journeys-not-selected", "Select journeys in the qualification request first.")
    if case_id != plan["journeys"]["case_id"]:
        raise QualificationError("journey-reference", "Use the planned Linux x64 Python 3.11 reference case.")
    case = next(case for case in plan["cases"] if case["id"] == case_id)
    attempt = Sandbox(output, timeout)
    write_document(attempt.root / "plan.json", plan)
    result = {"scope": "journeys", "plan_id": plan["plan_id"], "case": case, "run_id": attempt.root.name,
              "outcome": "running", "routes": initial_routes(plan), "release_qualified": False}

    def save():
        validate_journey_result(plan, result)
        write_document(attempt.root / "result.json", result)

    save()
    for route in result["routes"]:
        if route["outcome"] in {"pending", "not-applicable"}:
            continue
        if not _run_route(route, attempt, plan, case, interpreter, timeout, keep_workspace, result, save):
            return attempt.root / "result.json", result
    result["outcome"] = overall_outcome(result["routes"])
    save()
    attempt.cleanup()
    return attempt.root / "result.json", result


def _run_route(route, attempt, plan, case, interpreter, timeout, keep_workspace, result, save):
    sandbox = Sandbox(attempt.root / route["id"], timeout)
    route.update(outcome="running", workspace=str(sandbox.workspace), evidence_directory=str(sandbox.root))
    current = None

    def observe(value):
        current["observed"] = value
        save()

    steps = JourneySteps(sandbox, plan, case, route["id"], interpreter, observe)
    upgrading = route["id"].endswith("upgrade")
    index = route["id"].startswith("installer") or route["id"] == "automatic-upgrade"
    operations = {
        "environment": steps.environment, "acquire": steps.acquire,
        "install": steps.install, "identity": lambda: steps.identity(index=index),
        "activation": steps.activation,
        "setup": lambda: steps.setup(initial=True, version=plan["request"]["previous"]["version"] if upgrading else None),
        "smoke": steps.smoke, "plugin": lambda: steps.plugin("portable"),
        "preservation": steps.preservation,
        "repeat-install": lambda: steps.install(repeat=True),
        "repeat-identity": lambda: steps.identity(index=index),
        "repeat-setup": steps.setup, "repeat-smoke": steps.smoke,
        "repeat-plugin": lambda: steps.plugin("repeated"), "repeat-preservation": steps.preservation,
        "install-previous": lambda: steps.install(role="previous", index=index),
        "previous-identity": lambda: steps.identity(role="previous", index=index),
        "previous-smoke": lambda: steps.smoke(role="previous"),
        "previous-plugin": lambda: steps.plugin("previous", version=plan["request"]["previous"]["version"]),
        "upgrade": steps.upgrade, "preservation-before-export": steps.preservation,
        "cleanup": lambda: {"retained": True} if keep_workspace else _cleanup(sandbox),
    }
    runtime = (Path(sandbox.env["HOME"]) / ".virtualenvs/continuous-assurance" if route["id"] == "installer-default"
               else sandbox.workspace / "runtime space Ω")
    with selected_runtime(sandbox, runtime):
        for current in route["stages"]:
            first = len(sandbox.commands)
            try:
                current["observed"] = operations[current["id"]]()
                current["outcome"] = "passed"
            except (QualificationError, OSError, ValueError, KeyError, TypeError, RuntimeError, KeyboardInterrupt) as exc:
                current["outcome"] = "failed"
                current["diagnostic"] = failure_diagnostic(exc) if not isinstance(exc, KeyboardInterrupt) else {
                    "code": "release-qualification.interrupted", "message": "Interrupted by the operator."}
                route["outcome"] = "failed"
                if isinstance(exc, KeyboardInterrupt):
                    result["outcome"] = "failed"
                    current["commands"] = list(range(first, len(sandbox.commands)))
                    save()
                    return False
                break
            finally:
                current["commands"] = list(range(first, len(sandbox.commands)))
                save()
        else:
            route["outcome"] = "passed"
    save()
    return True


def _cleanup(sandbox):
    sandbox.cleanup()
    return {"retained": False}
