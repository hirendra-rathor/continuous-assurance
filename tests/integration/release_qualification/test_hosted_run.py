"""Exercise hosted/local qualification CLIs, and retained reports offline.

Real subprocesses create plans, run invalid interpreters, publish receipts and
finish attempts. Public releases and hosted runner availability are not fixtures.
"""

import json
import subprocess
import sys

import pytest

from tools.release_qualification.__main__ import main as qualification_cli
from tools.release_qualification.contracts import ROOT
from tools.release_qualification.hosted import RUNNERS, make_execution
from tools.release_qualification.hosted_cli import main as hosted_main
from tools.release_qualification.journey_contracts import validate_journey_result
from tests.component.release_qualification.test_hosted import IDENTITY, SUCCESS, execution, receipts_for
from tests.component.release_qualification.test_journeys import pending_result, successful_manual_result


def invoke(operation, output, *args, attempt=1):
    return subprocess.run([sys.executable, "-m", "tools.release_qualification", operation,
        "--revision", IDENTITY["revision"], "--run-id", IDENTITY["run_id"], "--attempt", str(attempt),
        "--output", str(output), *map(str, args)], cwd=ROOT, text=True, capture_output=True, timeout=90)


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))
    return path


@pytest.mark.parametrize("operation", ["smoke", "journey"])
@pytest.mark.parametrize("interpreter_failure", ["command", "missing"])
def test_shared_harness_failure_retains_a_receipt_and_finish_rejects_it(tmp_path, operation, interpreter_failure):
    request = save(tmp_path / "request.json", execution()["plan"]["request"])
    plan_dir = tmp_path / "plan"
    planned = invoke("hosted-plan", plan_dir, "--request", request)
    assert planned.returncode == 0, planned.stderr
    manifest = json.loads((plan_dir / "execution.json").read_text())
    job = next(job for job in manifest["jobs"] if job["operation"] == operation)
    output = tmp_path / "evidence" / "job"
    interpreter = tmp_path / "broken-python"
    if interpreter_failure == "command":
        interpreter.write_text("#!/bin/sh\necho fixture-interpreter-failure >&2\nexit 9\n")
        interpreter.chmod(0o700)
    run = invoke("hosted-run", output, "--manifest", plan_dir / "execution.json", "--job", job["id"],
                 "--python", interpreter)
    assert run.returncode == 1, run.stderr
    receipt = json.loads((output / "receipt.json").read_text())
    assert receipt["execution_id"] == manifest["execution_id"]
    assert receipt["result"]["outcome"] == "failed"
    assert bool(list(output.rglob("commands.json"))) == (interpreter_failure == "command")
    if interpreter_failure == "missing":
        assert "interpreter-unavailable" in json.dumps(receipt)
    jobs = save(tmp_path / "jobs.json", {"plan": "success", "qualify": "failure"})
    finished = invoke("hosted-finish", tmp_path / "finish", "--manifest", plan_dir / "execution.json",
                      "--evidence", output.parent, "--jobs", jobs)
    assert finished.returncode == 1, finished.stderr
    completion = json.loads((tmp_path / "finish/completion.json").read_text())
    assert completion["failed"] == [job["id"]]
    assert completion["missing"] and completion["blocked"]
    assert (tmp_path / "finish/summary.md").is_file()
    reported = invoke("report", tmp_path / "report", "--execution", plan_dir / "execution.json",
                      "--plan", plan_dir / "plan.json", "--evidence", output.parent, "--jobs", jobs)
    assert reported.returncode == 1, reported.stderr
    report = json.loads((tmp_path / "report/report.json").read_text())
    assert report["evidence_valid"] and report["outcome"] == "failed"
    assert report["completion"]["failed"] == [job["id"]]
    assert "**failed**" in (tmp_path / "report/summary.md").read_text()
    rerun = invoke("hosted-run", tmp_path / "rerun", "--manifest", plan_dir / "execution.json",
                   "--job", job["id"], "--python", tmp_path / "missing-python", attempt=2)
    assert rerun.returncode == 2 and "execution-attempt" in rerun.stderr
    assert not (tmp_path / "rerun").exists()


def test_cli_finish_accepts_complete_scope_and_rejects_duplicate_and_old_receipts(tmp_path):
    manifest = execution(index="pypi", version="1.2.3", targets=["Linux-x86_64"], python_versions=["3.11"])
    manifest_path = save(tmp_path / "execution.json", manifest)
    jobs = save(tmp_path / "jobs.json", SUCCESS)
    receipts = receipts_for(manifest)
    evidence = tmp_path / "evidence"
    for i, receipt in enumerate(receipts):
        save(evidence / str(i) / "receipt.json", receipt)
    args = ("--manifest", manifest_path, "--jobs", jobs, "--evidence", evidence)
    finished = invoke("hosted-finish", tmp_path / "finish", *args)
    assert finished.returncode == 0, finished.stderr
    assert json.loads(finished.stdout)["release_qualified"] is False
    save(evidence / "duplicate" / "receipt.json", receipts[0])
    duplicate = invoke("hosted-finish", tmp_path / "duplicate-finish", *args)
    assert duplicate.returncode == 2 and "duplicate-receipt" in duplicate.stderr
    old = invoke("hosted-finish", tmp_path / "old-finish", *args, attempt=2)
    assert old.returncode == 2 and "execution-attempt" in old.stderr


@pytest.mark.parametrize("outcome,expected", [("pending", 0), ("passed", 0), ("failed", 1),
                                             ("blocked", 1), ("running", 1), ("diagnostic", 1)])
def test_hosted_journey_exit_status_distinguishes_pending_routes_from_execution_failure(tmp_path, monkeypatch, outcome, expected):
    plan, result = successful_manual_result()
    manifest = make_execution(plan, **IDENTITY)
    if outcome == "passed":
        manifest = execution(index="pypi", version="1.2.3", targets=["Linux-x86_64"], python_versions=["3.11"])
        plan = manifest["plan"]
        result = receipts_for(manifest)[-1]["result"]
    elif outcome in {"failed", "blocked", "running"}:
        result = pending_result(plan)
        result["outcome"] = "running" if outcome == "running" else "failed" if outcome == "failed" else "incomplete"
        if outcome == "failed":
            route = result["routes"][0]
            route["outcome"] = "failed"
            route["stages"][0].update(outcome="failed", diagnostic={"code": "release-qualification.fixture", "message": "Failed environment."})
    validate_journey_result(plan, result)

    def run(*args, **kwargs):
        if outcome == "diagnostic":
            raise OSError("Startup failed before a result was available.")
        return tmp_path / "result.json", result

    # Substitute candidate execution only; real schemas, CLI parsing, receipt
    # publication and the finish command still govern interpretation.
    monkeypatch.setattr("tools.release_qualification.journeys.run_journeys", run)
    manifest_path = save(tmp_path / "execution.json", manifest)
    job = manifest["jobs"][-1]
    output = tmp_path / "evidence" / "journey"
    status = hosted_main(["hosted-run", "--revision", IDENTITY["revision"], "--run-id", IDENTITY["run_id"],
                          "--attempt", "1", "--output", str(output), "--manifest", str(manifest_path),
                          "--job", job["id"], "--python", sys.executable])
    assert status == expected
    receipt = json.loads((output / "receipt.json").read_text())
    if outcome == "pending":
        assert receipt["result"]["outcome"] == "incomplete"
        for i, smoke in enumerate(receipts_for(manifest)[:-1]):
            smoke["result"]["artifact"].update(index="testpypi", index_url="https://test.pypi.org/simple/")
            save(output.parent / str(i) / "receipt.json", smoke)
        jobs = save(tmp_path / "jobs.json", SUCCESS)
        finished = invoke("hosted-finish", tmp_path / "finish", "--manifest", manifest_path,
                          "--evidence", output.parent, "--jobs", jobs)
        assert finished.returncode == 1, finished.stderr
        completion = json.loads(finished.stdout)
        assert completion["outcome"] == "incomplete" and completion["incomplete"] == [job["id"]]
        assert not any(completion[key] for key in ("missing", "failed", "job_failures", "blocked"))


@pytest.fixture
def windows_rehearsal_inputs():
    artifact = {"filename": "continuous_assurance-0.10.0rc2-py3-none-win_amd64.whl", "sha256": "a" * 64}
    return {"windows_smoke_only": True, "version": "0.10.0rc2", "index": "testpypi",
            "expected_artifacts": json.dumps([artifact]), "upgrade": "previous-release"}


def test_windows_rehearsal_plans_one_smoke_case_and_no_release_manifest(tmp_path, windows_rehearsal_inputs):
    inputs = windows_rehearsal_inputs
    directory = tmp_path / "plan"
    result = invoke("hosted-plan", directory, "--inputs", save(tmp_path / "inputs.json", inputs))
    assert result.returncode == 0, result.stderr
    job, = json.loads((directory / "matrix.json").read_text())["include"]
    assert (job["operation"], job["case_id"], job["runner"]) == ("smoke", "Windows-x86_64-native-py3.11", "windows-2025")
    plan = json.loads((directory / "plan.json").read_text())
    assert plan["request"]["expected_artifacts"] == json.loads(inputs["expected_artifacts"])
    assert "journeys" not in plan and not (directory / "execution.json").exists()
    inputs["expected_artifacts"] = "[]"
    failed = invoke("hosted-plan", tmp_path / "invalid", "--inputs", save(tmp_path / "empty.json", inputs))
    assert failed.returncode == 2 and "invalid-request" in failed.stderr


def test_windows_rehearsal_reports_missing_runner_before_writing_a_plan(tmp_path, windows_rehearsal_inputs, monkeypatch, capsys):
    monkeypatch.delitem(RUNNERS, "Windows-x86_64")
    inputs = save(tmp_path / "inputs.json", windows_rehearsal_inputs)
    output = tmp_path / "plan"
    status = qualification_cli(["hosted-plan", "--inputs", str(inputs), "--output", str(output),
                                "--revision", IDENTITY["revision"], "--run-id", IDENTITY["run_id"], "--attempt", "1"])
    assert status == 2
    assert "release-qualification.hosted-placement" in capsys.readouterr().err
    assert not output.exists()


def test_local_commands_bind_a_fresh_attempt_and_report_real_process_failure(tmp_path):
    request = save(tmp_path / "request.json", execution()["plan"]["request"])
    plan_dir = tmp_path / "local-plan"
    prefix = [sys.executable, "-m", "tools.release_qualification"]
    planned = subprocess.run([*prefix, "local-plan", "--request", str(request), "--revision", IDENTITY["revision"],
                              "--output", str(plan_dir)], cwd=ROOT, text=True, capture_output=True, timeout=90)
    assert planned.returncode == 0, planned.stderr
    manifest = json.loads((plan_dir / "execution.json").read_text())
    assert manifest["origin"] == "local" and manifest["run_id"].startswith("local-")
    identity = ["--revision", IDENTITY["revision"], "--run-id", manifest["run_id"], "--attempt", "1"]
    job = manifest["jobs"][0]
    evidence = tmp_path / "local-evidence"
    interpreter = tmp_path / "broken-python"
    interpreter.write_text("#!/bin/sh\necho fixture-interpreter-failure >&2\nexit 9\n")
    interpreter.chmod(0o700)
    ran = subprocess.run([*prefix, "local-run", *identity, "--execution", str(plan_dir / "execution.json"),
                          "--job", job["id"], "--python", str(interpreter),
                          "--output", str(evidence / job["id"])], cwd=ROOT, text=True, capture_output=True, timeout=90)
    assert ran.returncode == 1, ran.stderr
    output = tmp_path / "report"
    reported = subprocess.run([*prefix, "report", *identity, "--execution", str(plan_dir / "execution.json"),
        "--plan", str(plan_dir / "plan.json"), "--evidence", str(evidence), "--output", str(output)],
        cwd=ROOT, text=True, capture_output=True, timeout=90)
    assert reported.returncode == 1, reported.stderr
    report = json.loads((output / "report.json").read_text())
    assert report["evidence_valid"] and report["outcome"] == "failed"
    assert report["completion"]["failed"] == [job["id"]]
    assert "job_conclusions" not in report and not (output / "jobs.json").exists()
    assert list((output / "evidence").rglob("commands.json"))
    again = subprocess.run([*prefix, "local-plan", "--request", str(request), "--revision", IDENTITY["revision"],
                           "--output", str(tmp_path / "second-plan")], cwd=ROOT, text=True, capture_output=True, timeout=90)
    assert again.returncode == 0, again.stderr
    assert json.loads(again.stdout)["run_id"] != manifest["run_id"]
    hosted = save(tmp_path / "hosted.json", execution())
    rejected = subprocess.run([*prefix, "local-run", *identity, "--execution", str(hosted), "--job", job["id"],
        "--python", sys.executable, "--output", str(tmp_path / "rejected")], cwd=ROOT, text=True, capture_output=True, timeout=90)
    assert rejected.returncode == 2 and "local-execution" in rejected.stderr
    assert not (tmp_path / "rejected").exists()


def test_reporting_cli_preserves_invalid_inputs_and_returns_a_diagnostic_bundle(tmp_path):
    from tests.component.release_qualification.test_qualification_reporting import materialize
    manifest = execution(index="pypi", version="1.2.3", targets=["Linux-x86_64"], python_versions=["3.11"])
    evidence = tmp_path / "evidence"
    materialize(evidence, manifest)
    args = ("--execution", save(tmp_path / "execution.json", manifest),
            "--plan", save(tmp_path / "plan.json", manifest["plan"]),
            "--jobs", save(tmp_path / "jobs.json", SUCCESS), "--evidence", evidence)
    complete = invoke("report", tmp_path / "complete", *args)
    assert complete.returncode == 0, complete.stderr
    assert json.loads((tmp_path / "complete/report.json").read_text())["release_qualified"]
    (evidence / "0/receipt.json").write_text("malformed receipt")
    invalid = invoke("report", tmp_path / "invalid", *args)
    assert invalid.returncode == 2, invalid.stderr
    result = json.loads((tmp_path / "invalid/report.json").read_text())
    assert result["outcome"] == "invalid" and not result["release_qualified"]
    assert (tmp_path / "invalid/evidence/0/receipt.json").read_text() == "malformed receipt"
    assert "report-document" in (tmp_path / "invalid/report.md").read_text()
    assert (tmp_path / "invalid/checksums.json").is_file()
