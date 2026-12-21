"""Adapt dispatch inputs and shared harness operations to attempt-specific Actions artifacts."""

import argparse
import json
from pathlib import Path

from packaging.utils import parse_wheel_filename

from .completion import complete_execution, summary
from .contracts import QualificationError, read_document, validate, write_document
from .hosted import find_job, make_execution, smoke_placements, validate_execution
from .plan import WINDOWS_TARGET, make_plan


def run_job(execution, job_id, *, interpreter, output, revision, run_id, attempt):
    validate_execution(execution, revision=revision, run_id=run_id, attempt=attempt)
    job = find_job(execution, job_id)
    output.mkdir(parents=True, exist_ok=False)
    receipt = {"execution_id": execution["execution_id"], "job_id": job_id, "operation": job["operation"]}
    try:
        from .install import install_case
        from .journeys import run_journeys
        operation = install_case if job["operation"] == "smoke" else run_journeys
        _, result = operation(execution["plan"], job["case_id"], interpreter=interpreter,
                              output=output / "records", **({"smoke": True} if job["operation"] == "smoke" else {}))
        receipt["result"] = result
    except (OSError, ValueError, RuntimeError, KeyboardInterrupt) as exc:
        receipt["diagnostic"] = {"code": getattr(exc, "code", "release-qualification.hosted-execution"),
                                 "message": str(exc) or "Execution was interrupted."}
    validate("receipt", receipt)
    write_document(output / "receipt.json", receipt)
    return receipt


def dispatch_request(inputs):
    """Translate the documented form; validation and applicability stay in make_plan."""
    if not isinstance(inputs, dict):
        raise QualificationError("dispatch-inputs", "Dispatch inputs must be an object.")
    fields = {"version", "index", "python_versions", "targets", "upgrade", "previous_version",
              "previous_index", "expected_artifacts", "latest_stable", "windows_smoke_only"}
    if set(inputs) - fields:
        raise QualificationError("dispatch-inputs", "Unknown dispatch input.")
    try:
        request = {"package": "continuous-assurance", "version": inputs["version"], "index": inputs["index"]}
        rehearsal = inputs.get("windows_smoke_only") is True
        if rehearsal or inputs.get("expected_artifacts", "").strip():
            request["expected_artifacts"] = json.loads(inputs["expected_artifacts"])
        if rehearsal:
            return {**request, "targets": [WINDOWS_TARGET], "python_versions": ["3.11"]}
        request["python_versions"] = [s.strip() for s in inputs["python_versions"].split(",")]
        request["journeys"] = {"upgrade": inputs["upgrade"], "latest_stable": inputs.get("latest_stable", False)}
        if inputs.get("targets", "").strip():
            request["targets"] = [s.strip() for s in inputs["targets"].split(",")]
        if inputs.get("previous_version", "").strip():
            request["previous"] = {"version": inputs["previous_version"].strip(), "index": inputs["previous_index"]}
    except (KeyError, AttributeError, TypeError, ValueError) as exc:
        raise QualificationError("dispatch-inputs", "Supply strings, a Boolean latest-stable selection and valid artifact JSON.") from exc
    return request


def check_build_platforms(plan):
    """Reject an incompatible build before starting any hosted installs."""
    platforms = {tag.platform for item in plan["request"].get("expected_artifacts", [])
                 for tag in parse_wheel_filename(item["filename"])[3]}
    for case in plan["cases"]:
        if not platforms.intersection(case["wheel_platforms"]):
            raise QualificationError("build-platform", f"No matching wheel for {case['target']} in the original build. "
                                     f"This driver requires {', '.join(case['wheel_platforms'])}.")


def job_exit_status(receipt):
    """Keep pending public routes distinct from an execution failure in Actions."""
    if "diagnostic" in receipt:
        return 1
    result = receipt.get("result", {})
    if result.get("outcome") == "passed":
        return 0
    routes = result.get("routes", [])
    if (receipt["operation"] == "journey" and result.get("outcome") == "incomplete"
            and any(route["outcome"] == "pending" for route in routes)
            and all(route["outcome"] in {"passed", "pending", "not-applicable"} for route in routes)):
        return 0
    return 1


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("operation", choices=("hosted-plan", "hosted-run", "hosted-finish"))
    parser.add_argument("--revision", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--attempt", required=True, type=int)
    parser.add_argument("--output", type=Path, required=True)
    options, remaining = parser.parse_known_args(argv)
    specific = argparse.ArgumentParser(allow_abbrev=False)
    if options.operation == "hosted-plan":
        selection = specific.add_mutually_exclusive_group(required=True)
        selection.add_argument("--request", type=Path)
        selection.add_argument("--inputs", type=Path)
    else:
        specific.add_argument("--manifest", type=Path, required=True)
        if options.operation == "hosted-run":
            specific.add_argument("--job", required=True)
            specific.add_argument("--python", required=True)
        else:
            specific.add_argument("--evidence", type=Path, required=True)
            specific.add_argument("--jobs", type=Path, required=True)
    extra = specific.parse_args(remaining)
    identity = {"revision": options.revision, "run_id": options.run_id, "attempt": options.attempt}
    if options.operation == "hosted-plan":
        inputs = read_document(extra.inputs) if extra.inputs else {}
        request = dispatch_request(inputs) if extra.inputs else read_document(extra.request)
        plan = make_plan(request)
        if extra.inputs:
            check_build_platforms(plan)
        if inputs.get("windows_smoke_only") is True:
            result = plan
            jobs, blocked = smoke_placements(plan)
            if blocked:
                raise QualificationError("hosted-placement", blocked[0]["reason"])
        else:
            result = make_execution(plan, **identity)
            jobs = result["jobs"]
        options.output.mkdir(parents=True, exist_ok=False)
        if "execution_id" in result:
            write_document(options.output / "execution.json", result)
        write_document(options.output / "plan.json", plan)
        write_document(options.output / "matrix.json", {"include": jobs})
        write_document(options.output / "request.json", request)
    elif options.operation == "hosted-run":
        result = run_job(read_document(extra.manifest), extra.job, interpreter=extra.python, output=options.output, **identity)
    else:
        # download-artifact keeps one directory per artifact. Never merge receipts
        # into a shared filename, and never search disposable candidate workspaces.
        receipts = [read_document(path) for path in sorted(extra.evidence.glob("*/receipt.json"))]
        result = complete_execution(read_document(extra.manifest), receipts, jobs=read_document(extra.jobs), **identity)
        options.output.mkdir(parents=True, exist_ok=False)
        write_document(options.output / "completion.json", result)
        (options.output / "summary.md").write_text(summary(result), encoding="utf-8")
    print(json.dumps(result, indent=2, sort_keys=True))
    if options.operation == "hosted-run":
        return job_exit_status(result)
    return 0 if result.get("outcome", "complete") == "complete" else 1
