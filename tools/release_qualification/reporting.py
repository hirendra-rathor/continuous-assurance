"""Assemble bounded qualification reports using the existing completion evaluator."""

from collections import Counter
from copy import deepcopy

from .completion import complete_execution, receipt_outcome, validate_job_conclusions
from .contracts import QualificationError, validate
from .hosted import validate_execution
from .report_evidence import Evidence


def assemble_report(plan, execution, evidence_root, *, revision, run_id, attempt, jobs=None):
    """Fail fast on invalid selection, then aggregate independent evidence faults.

The return value includes captured files so rendering cannot reread changed
inputs. Invalid receipts remain in the bundle but never support a pass.
"""
    validate_execution(execution, revision=revision, run_id=run_id, attempt=attempt)
    if plan != execution["plan"]:
        raise QualificationError("report-plan", "Report plan and execution manifest disagree.")
    evidence = Evidence(evidence_root)
    conclusions = evidence.attempt(lambda: validate_job_conclusions(execution, jobs))
    receipts, sources, outcomes = [], {}, {}
    for key in sorted(evidence.files):
        if key.count("/") != 1 or not key.endswith("/receipt.json"):
            continue
        readable = True
        try:
            receipt = evidence.document(key)
        except QualificationError as exc:
            evidence.issue(exc.code, str(exc))
            receipt, readable = None, False
        job_id = receipt_job_hint(execution, key, receipt)
        if job_id is not None:
            sources.setdefault(job_id, []).append(key)
        if not readable:
            continue
        try:
            outcome = receipt_outcome(execution, receipt)
        except QualificationError as exc:
            evidence.issue(exc.code, f"{key}: {exc}")
            continue
        receipts.append(receipt)
        outcomes[receipt["job_id"]] = outcome
        if "result" in receipt:
            evidence.attempt(lambda key=key, receipt=receipt: evidence.inspect_result(key, receipt["result"], plan))
    duplicates = {job_id for job_id, count in Counter(receipt["job_id"] for receipt in receipts).items() if count > 1}
    for job_id in sorted(duplicates):
        evidence.issue("duplicate-receipt", job_id)
    completion = None
    if conclusions is not None and not duplicates:
        completion = evidence.attempt(lambda: complete_execution(
            execution, receipts, revision=revision, run_id=run_id, attempt=attempt, jobs=jobs))
    # Invalid conclusions cannot suppress independent receipt and file checks.
    artifacts = artifact_rows(plan, receipts, evidence)
    identities = {}
    for artifact in artifacts:
        if not artifact["observations"]:
            continue
        key = artifact["role"], artifact["filename"], artifact["index"]
        if key in identities and identities[key] != artifact["sha256"]:
            evidence.issue("report-artifact-conflict", f"Different bytes were observed for {artifact['filename']} on {artifact['index']}.")
        identities[key] = artifact["sha256"]
    report = {
        "scope": "distribution-qualification", "execution": deepcopy(execution),
        "outcome": "invalid" if evidence.diagnostics else completion["outcome"],
        "release_qualified": not evidence.diagnostics and completion["outcome"] == "complete",
        "evidence_valid": not evidence.diagnostics,
        "diagnostics": evidence.diagnostics,
        "cases": case_rows(execution, receipts, sources, outcomes),
        "artifacts": artifacts,
        "limitations": [
            "Qualification applies only to the selected environments and declared journeys; exclusions remain outside the claim.",
            "Striped Python coverage does not establish every Python/OS combination.",
            "Source installation, model preparation/validation, and real assistant discovery or modeling are not exercised.",
            "Recorded hashes detect disagreement; they do not authenticate deliberately forged evidence.",
        ],
    }
    if completion is not None:
        report["completion"] = completion
    if jobs is not None:
        report["job_conclusions"] = deepcopy(jobs)
    validate("report", report)
    return report, evidence.files


def receipt_job_hint(execution, key, receipt):
    """Locate rejected evidence without treating its claimed identity as valid."""
    claimed = receipt.get("job_id") if isinstance(receipt, dict) else None
    directory = key.split("/", 1)[0]
    for job in execution["jobs"]:
        if claimed == job["id"]:
            return claimed
    for job in execution["jobs"]:
        if directory in {job["id"], f"qualification-job-{job['id']}-attempt-{execution['attempt']}"}:
            return job["id"]
    return None


def case_rows(execution, receipts, sources, outcomes):
    by_job = {}
    for receipt in receipts:
        by_job.setdefault(receipt["job_id"], []).append(receipt)
    rows = []
    cases = {case["id"]: case for case in execution["plan"]["cases"]}
    for job in execution["jobs"]:
        items = by_job.get(job["id"], [])
        row = {"id": job["id"], "operation": job["operation"], "expected": deepcopy(cases[job["case_id"]]),
               "outcome": "invalid" if sources.get(job["id"]) else "missing",
               "evidence": ["evidence/" + path for path in sources.get(job["id"], [])]}
        if len(items) == 1:
            receipt = items[0]
            if len(sources.get(job["id"], [])) == 1:
                row["outcome"] = outcomes[job["id"]]
            if "result" in receipt:
                row["result"] = deepcopy(receipt["result"])
            if "diagnostic" in receipt:
                row["diagnostic"] = deepcopy(receipt["diagnostic"])
        rows.append(row)
    for blocked in execution["blocked"]:
        rows.append({"id": "smoke-" + blocked["case_id"], "operation": "smoke", "outcome": "blocked",
                     "expected": deepcopy(cases[blocked["case_id"]]), "reason": blocked["reason"], "evidence": []})
    return rows


def artifact_rows(plan, receipts, evidence):
    """Index observed candidate and predecessor bytes without merging their roles."""
    inventory = {}

    def add(artifact, role, case_id, outcome):
        try:
            validate("result", artifact, fragment="#/properties/artifact")
        except QualificationError as exc:
            evidence.issue("report-reference", f"{case_id}: malformed acquired {role} artifact: {exc}")
            return
        key = role, artifact["filename"], artifact["sha256"], artifact["index"]
        item = inventory.setdefault(key, {"role": role, "filename": artifact["filename"], "sha256": artifact["sha256"],
                                          "index": artifact["index"], "publisher_verified": artifact.get("publisher_verified", False),
                                          "observations": []})
        observation = {"case_id": case_id, "outcome": outcome}
        if observation not in item["observations"]:
            item["observations"].append(observation)

    for receipt in receipts:
        result = receipt.get("result", {})
        if "artifact" in result:
            add(result["artifact"], "candidate", receipt["job_id"], result["outcome"])
        for route in result.get("routes", []):
            for stage in route["stages"]:
                if stage["id"] == "acquire":
                    for role in ("candidate", "previous"):
                        if role in stage.get("observed", {}):
                            add(stage["observed"][role], role, receipt["job_id"] + "/" + route["id"], route["outcome"])
    for expected in plan["request"].get("expected_artifacts", []):
        key = "candidate", expected["filename"], expected["sha256"], plan["request"]["index"]
        inventory.setdefault(key, {"role": "candidate", **expected, "index": plan["request"]["index"],
                                   "publisher_verified": False, "observations": []})
    return [inventory[key] for key in sorted(inventory)]
