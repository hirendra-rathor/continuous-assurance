"""Evaluate a complete hosted attempt using the shared smoke and journey contracts."""

from copy import deepcopy

from .contracts import QualificationError, validate
from .hosted import find_job, validate_execution
from .journey_contracts import journey_coverage
from .plan import validate_installed_artifact


def validate_job_conclusions(execution, jobs):
    """Validate origin-specific conclusions independently of retained receipts."""
    if execution["origin"] == "local":
        if jobs is not None:
            raise QualificationError("local-job-status", "Local attempts have no Actions job conclusions.")
        return {}
    elif (not isinstance(jobs, dict) or set(jobs) != {"plan", "qualify"}
            or any(not isinstance(value, str) or value not in {"success", "failure", "cancelled", "skipped"}
                   for value in jobs.values())):
        raise QualificationError("hosted-job-status", "Supply the plan and qualification job conclusions from Actions.")
    return jobs


def receipt_outcome(execution, receipt):
    """Validate one receipt and derive its job outcome without Actions conclusions."""
    validate("receipt", receipt)
    if receipt["execution_id"] != execution["execution_id"]:
        raise QualificationError("receipt-attempt", "A receipt belongs to another execution; rerun all jobs.")
    job = find_job(execution, receipt["job_id"])
    if receipt["operation"] != job["operation"]:
        raise QualificationError("receipt-operation", "The job and receipt select different operations.")
    plan, result = execution["plan"], receipt.get("result")
    outcome = "failed"
    if result is not None:
        expected_case = next(case for case in plan["cases"] if case["id"] == job["case_id"])
        if result["plan_id"] != plan["plan_id"] or result["case"] != expected_case:
            raise QualificationError("receipt-result", "The harness result belongs to another plan or case.")
        if job["operation"] == "journey":
            outcome = journey_coverage(plan, [result])["outcome"]
        elif result["outcome"] == "passed":
            # The result schema owns required checks; shared identity checks own
            # the observed host, wheel tags, version, index and publisher digest.
            validate_installed_artifact(plan, result)
            outcome = "complete"
        else:
            outcome = "failed" if result["outcome"] == "failed" else "incomplete"
    return "failed" if "diagnostic" in receipt else outcome


def complete_execution(execution, receipts, *, revision, run_id, attempt, jobs=None):
    """Aggregate independent failures; reject invalid prerequisite evidence first."""
    validate_execution(execution, revision=revision, run_id=run_id, attempt=attempt)
    jobs = validate_job_conclusions(execution, jobs)
    plan = execution["plan"]
    found, failed, incomplete = {}, [], []
    for receipt in receipts:
        outcome = receipt_outcome(execution, receipt)
        job_id = receipt["job_id"]
        if job_id in found:
            raise QualificationError("duplicate-receipt", job_id)
        found[job_id] = outcome
        if outcome == "failed":
            failed.append(job_id)
        elif outcome != "complete":
            incomplete.append(job_id)
    missing = sorted({job["id"] for job in execution["jobs"]} - found.keys())
    job_failures = sorted(name for name, result in jobs.items() if result != "success")
    outcome = ("failed" if failed or job_failures else
               "incomplete" if missing or incomplete or execution["blocked"] else "complete")
    return {"scope": "hosted-execution", "execution_id": execution["execution_id"],
            "plan_id": plan["plan_id"], "revision": revision, "run_id": run_id, "attempt": attempt,
            "origin": execution["origin"],
            "outcome": outcome, "release_qualified": False, "jobs": found,
            "missing": missing, "failed": sorted(failed), "incomplete": sorted(incomplete),
            "job_failures": job_failures, "blocked": deepcopy(execution["blocked"]),
            "exclusions": deepcopy(plan["exclusions"])}


def summary(result):
    """Render the bounded completion outcome, leaving release reporting to its owner."""
    lines = ["## Release qualification execution", "", f"Outcome: **{result['outcome']}**",
             "", "This is execution coverage, not complete release qualification.", "",
             f"Driver: `{result['revision']}`; run `{result['run_id']}`, attempt `{result['attempt']}`.", "",
             "| Job | Outcome |", "| --- | --- |"]
    lines.extend(f"| `{name}` | {value} |" for name, value in sorted(result["jobs"].items()))
    lines.extend(f"| `{name}` | missing |" for name in result["missing"])
    for blocker in result["blocked"]:
        lines.append(f"\nBlocked `{blocker['case_id']}`: {blocker['reason']}")
    for exclusion in result["exclusions"]:
        lines.append(f"\nExcluded `{exclusion['target']}`: {exclusion['reason']}")
    if result["job_failures"]:
        lines.append("\nUnsuccessful Actions jobs: " + ", ".join(result["job_failures"]) + ".")
    lines.append("\nRetain this attempt's artifacts. Use a new dispatch or Re-run all jobs for a fresh complete attempt.")
    return "\n".join(lines) + "\n"
