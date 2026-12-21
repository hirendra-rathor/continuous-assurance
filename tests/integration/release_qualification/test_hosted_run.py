"""Exercise hosted/local qualification CLIs, retained reports and Actions wiring offline.

Real subprocesses read build metadata with a substitute GitHub CLI, create plans,
run invalid interpreters, publish receipts and finish attempts. Public releases
and hosted runner availability are not fixtures.
"""

import json
import os
import shutil
import subprocess
import sys

import pytest

from continuous_assurance.yaml_loader import load_yaml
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
    assert completion["missing"] and not completion["blocked"]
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


def test_build_platform_mismatch_stops_before_starting_matrix(tmp_path, windows_rehearsal_inputs):
    inputs = windows_rehearsal_inputs
    inputs.update(windows_smoke_only=False, upgrade="first-release",
                  targets="Linux-x86_64,Darwin-arm64", python_versions="3.11")
    inputs["expected_artifacts"] = json.dumps([
        {"filename": f"continuous_assurance-0.10.0rc2-py3-none-{platform}.whl", "sha256": "a" * 64}
        for platform in ("manylinux_2_17_x86_64", "macosx_13_0_arm64")
    ])
    result = invoke("hosted-plan", tmp_path / "plan", "--inputs", save(tmp_path / "inputs.json", inputs))
    assert result.returncode == 2 and "build-platform" in result.stderr
    assert "Darwin-arm64" in result.stderr and "macosx_15_0_arm64" in result.stderr
    assert not (tmp_path / "plan").exists()


@pytest.mark.parametrize("build", ["", "12", "0/1", "12/0", "12/1/2", "12/1\nrun-id=7", "testpypi:12/1"])
def test_invalid_build_fails_before_github_requests(tmp_path, build):
    result = subprocess.run(["/bin/bash", ".github/scripts/read-python-build.sh", build],
                            cwd=ROOT, capture_output=True, text=True, env={"PATH": str(tmp_path)})
    assert result.returncode == 1 and "RUN_ID/ATTEMPT" in result.stdout


@pytest.mark.parametrize("ref", ["refs/heads/main", "refs/heads/windows-rehearsal"])
def test_build_lookup_reads_selected_attempt_and_compares_to_main(tmp_path, ref):
    revision = "a" * 40
    gh = tmp_path / "gh"
    gh.write_text("""#!/bin/bash
echo "$*" >> "$RUNNER_TEMP/requests"
echo '{"head_sha":"%s"}'
""" % revision)
    gh.chmod(0o755)
    output = tmp_path / "github-output"
    steps = load_yaml(ROOT / ".github/workflows/verify-python-release.yml")["jobs"]["plan"]["steps"]
    step = next(s for s in steps if s.get("id") == "build")
    assert step["env"]["BUILD"] == "${{ inputs.build }}"
    env = {**os.environ, "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"], "GITHUB_REF": ref,
           "GITHUB_REPOSITORY": "owner/repo", "GITHUB_SHA": "b" * 40, "BUILD": "123/2",
           "GITHUB_OUTPUT": str(output), "RUNNER_TEMP": str(tmp_path)}
    subprocess.run(["bash", "-e", "-c", step["run"]], cwd=ROOT, env=env, check=True)
    base = "b" * 40 if ref == "refs/heads/main" else "main"
    run = "repos/owner/repo/actions/runs/123"
    assert (tmp_path / "requests").read_text().splitlines() == [
        f"api {run}/attempts/2", f"api repos/owner/repo/compare/{revision}...{base}",
        f"api --paginate --slurp {run}/attempts/2/jobs?per_page=100",
        f"api --paginate --slurp {run}/artifacts?per_page=100",
    ]
    assert output.read_text().splitlines() == ["run-id=123", "attempt=2", f"revision={revision}"]


def test_workflow_is_manual_preserves_attempts_and_never_invokes_pytest():
    workflow = load_yaml(ROOT / ".github/workflows/verify-python-release.yml")
    assert set(workflow["on"]) == {"workflow_dispatch"}
    assert workflow["permissions"] == {"contents": "read"}
    inputs = workflow["on"]["workflow_dispatch"]["inputs"]
    assert [key for key, field in inputs.items() if field.get("required") and "default" not in field] == ["build"]
    assert not {"version", "expected_artifacts"}.intersection(inputs)
    assert workflow["jobs"]["plan"]["permissions"] == {"contents": "read", "actions": "read"}
    steps = workflow["jobs"]["plan"]["steps"]
    candidate, = [s for s in steps if s.get("uses", "").startswith("actions/download-artifact@")]
    download = candidate["with"]
    assert download["name"] == "python-release-candidate-${{ steps.build.outputs.run-id }}-${{ steps.build.outputs.attempt }}"
    assert download["run-id"] == "${{ steps.build.outputs.run-id }}"
    assert download["github-token"] == "${{ github.token }}"
    planning = next(s["run"] for s in steps if s.get("id") == "plan")
    assert planning.index("tools.qualification_inputs") < planning.index("hosted-plan")
    assert "candidate/candidate.json" in planning
    assert workflow["jobs"]["qualify"]["strategy"]["fail-fast"] is False
    assert workflow["jobs"]["qualify"]["strategy"]["max-parallel"] == 4
    assert workflow["jobs"]["finish"]["needs"] == ["plan", "qualify"]
    repository = "github.repository == 'hirendra-rathor/continuous-assurance'"
    main = "github.ref == 'refs/heads/main'"
    assert workflow["jobs"]["plan"]["if"] == f"{repository} && ({main} || inputs.windows_smoke_only)"
    assert workflow["jobs"]["qualify"]["needs"] == "plan"
    assert workflow["jobs"]["finish"]["if"] == "${{ always() && " + repository + " && " + main + " && !inputs.windows_smoke_only }}"
    scripts = []
    for job in workflow["jobs"].values():
        assert 0 < job["timeout-minutes"] <= 60
        for step in job["steps"]:
            if "astral-sh/setup-uv@" in step.get("uses", ""):
                assert step["with"]["enable-cache"] is False
                if step["with"]["version"] == "0.13.8":
                    assert step["with"]["checksum"] == "${{ steps.uv.outputs.checksum }}"
            if "run" in step:
                scripts.append(step["run"])
            if "actions/upload-artifact@" in step.get("uses", ""):
                assert step["if"] == "${{ always() }}"
                assert step["with"]["if-no-files-found"] == "error"
            # Only the build input belongs to an earlier run. Evidence belongs to this attempt.
            if step is not candidate and "actions/" in step.get("uses", "") and "artifact@" in step["uses"]:
                selection = step["with"].get("name", step["with"].get("pattern"))
                assert "${{ github.run_attempt }}" in selection
            assert "continue-on-error" not in step
    assert all("pytest" not in script and "make validate" not in script for script in scripts)
    assert all(command in "\n".join(scripts) for command in ("hosted-plan", "hosted-run", "tools.release_qualification report"))
    finish_steps = workflow["jobs"]["finish"]["steps"]
    reporter = next(step for step in finish_steps if "tools.release_qualification report" in step.get("run", ""))
    assert reporter["if"] == "${{ always() }}" and "--plan" in reporter["run"] and "--jobs" in reporter["run"]
    report_upload = next(step for step in finish_steps if "actions/upload-artifact@" in step.get("uses", ""))
    assert report_upload["with"]["include-hidden-files"] is True
    assert "hosted-" not in (ROOT / ".github/workflows/validate-changes.yml").read_text()


def test_workflow_powershell_steps_parse_without_execution():
    pwsh = shutil.which("pwsh")
    if pwsh is None:
        pytest.skip("PowerShell is required to parse the Windows release steps.")
    workflow = load_yaml(ROOT / ".github/workflows/verify-python-release.yml")
    steps = [step for job in workflow["jobs"].values() for step in job["steps"]
             if "run" in step and step.get("shell", workflow["defaults"]["run"]["shell"]) == "pwsh"]
    assert steps
    parser = """
$tokens = $null
$errors = $null
[void][System.Management.Automation.Language.Parser]::ParseInput(
    [Console]::In.ReadToEnd(), [ref]$tokens, [ref]$errors)
foreach ($issue in $errors) { [Console]::Error.WriteLine($issue.ToString()) }
if ($errors.Count) { exit 1 }
"""
    for step in steps:
        parsed = subprocess.run([pwsh, "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", parser],
                                input=step["run"], text=True, capture_output=True, timeout=30)
        assert parsed.returncode == 0, f"{step['name']}: {parsed.stderr}"


def test_workflow_bash_syntax_and_failure_summary_fallback(tmp_path):
    workflow = load_yaml(ROOT / ".github/workflows/verify-python-release.yml")
    for job in workflow["jobs"].values():
        for step in job["steps"]:
            if "run" in step and step.get("shell", workflow["defaults"]["run"]["shell"]) == "bash":
                checked = subprocess.run(["bash", "-n"], input=step["run"], text=True, capture_output=True)
                assert checked.returncode == 0, checked.stderr
    steps = workflow["jobs"]["finish"]["steps"]
    fallback = next(step["run"] for step in steps if step.get("name", "").startswith("Publish the qualification summary"))
    save(tmp_path / "qualification-plan/execution.json", {"invalid": "fixture"})
    save(tmp_path / "qualification-jobs.json", {"plan": "failure", "qualify": "skipped"})
    summary = tmp_path / "summary.md"
    result = subprocess.run(["bash", "-euc", fallback], env={**os.environ, "RUNNER_TEMP": str(tmp_path),
        "GITHUB_STEP_SUMMARY": str(summary)}, text=True, capture_output=True)
    assert result.returncode == 0, result.stderr
    assert "**failed**" in summary.read_text() and "Re-run all jobs" in summary.read_text()
    retained = tmp_path / "qualification-report"
    assert (retained / "planning-inputs/execution.json").is_file() and (retained / "jobs.json").is_file()
    assert not (retained / "report.json").exists()


@pytest.mark.parametrize("count,qualify,outcome", [
    (0, "failure", "failed"), (0, "success", "incomplete"),
    (1, "failure", "failed"), (2, "failure", "failed"),
])
def test_workflow_reports_available_job_receipts_after_partial_downloads(tmp_path, count, qualify, outcome):
    workflow = load_yaml(ROOT / ".github/workflows/verify-python-release.yml")
    steps = workflow["jobs"]["finish"]["steps"]
    script = next(step["run"] for step in steps if "tools.release_qualification report" in step.get("run", ""))
    download = next(step["with"] for step in steps if "pattern" in step.get("with", {}))
    destination = tmp_path / download["path"].removeprefix("${{ runner.temp }}/")
    manifest = execution(index="pypi", version="1.2.3", targets=["Linux-x86_64"], python_versions=["3.11"])
    save(tmp_path / "qualification-plan/execution.json", manifest)
    save(tmp_path / "qualification-plan/plan.json", manifest["plan"])
    # download-artifact extracts a single match at the destination and multiple
    # matches into named directories. Failed jobs can leave either layout.
    retained = manifest["jobs"][:count]
    for job in retained:
        directory = destination if count == 1 else destination / f"qualification-job-{job['id']}-attempt-1"
        save(directory / "receipt.json", {
            "execution_id": manifest["execution_id"], "job_id": job["id"], "operation": job["operation"],
            "diagnostic": {"code": "release-qualification.hosted-execution", "message": "Interpreter setup failed."},
        })
    result = subprocess.run(["bash", "-euc", script], cwd=ROOT, text=True, capture_output=True, timeout=90,
        env={**os.environ, "RUNNER_TEMP": str(tmp_path), "PLAN_RESULT": "success", "QUALIFY_RESULT": qualify,
             "GITHUB_SHA": IDENTITY["revision"], "GITHUB_RUN_ID": IDENTITY["run_id"], "GITHUB_RUN_ATTEMPT": "1"})
    assert result.returncode == 1, result.stderr
    report = json.loads((tmp_path / "qualification-report/report.json").read_text())
    assert report["outcome"] == outcome and report["evidence_valid"] and not report["release_qualified"]
    assert report["diagnostics"] == []
    assert set(report["completion"]["failed"]) == {job["id"] for job in retained}
    assert set(report["completion"]["missing"]) == {job["id"] for job in manifest["jobs"][count:]}
    assert report["completion"]["job_failures"] == (["qualify"] if qualify == "failure" else [])


def test_container_mount_is_created_privately_by_root_before_docker_starts(tmp_path):
    steps = load_yaml(ROOT / ".github/workflows/verify-python-release.yml")["jobs"]["qualify"]["steps"]
    run = next(step["run"] for step in steps if "docker run" in step.get("run", ""))
    # Run the workflow shell without a container engine or elevated test privileges.
    # The sudo substitute records elevation and executes mkdir as the test user.
    substitutes = """
        umask 000
        uv() { :; }
        sudo() { echo "$@" >> "$RUNNER_TEMP/elevated"; "$@"; }
        docker() { test -d "$RUNNER_TEMP/qualification"; }
    """
    env = {**os.environ, "RUNNER_TEMP": str(tmp_path), "GITHUB_WORKSPACE": str(ROOT), "CONTAINER_IMAGE": "fixture"}
    script = ["bash", "-euc", substitutes + run]
    created = subprocess.run(script, env=env, capture_output=True, text=True)
    assert created.returncode == 0, created.stderr
    mount = tmp_path / "qualification"
    assert (tmp_path / "elevated").read_text().strip() == f"mkdir -m 0700 -- {mount}"
    assert mount.stat().st_mode & 0o777 == 0o700
    # A pre-existing path cannot be assumed to belong to the container user.
    assert subprocess.run(script, env=env, capture_output=True).returncode != 0


@pytest.mark.parametrize("state", ["missing", "private-records", "symlink"])
def test_container_evidence_ownership_is_restored_before_upload_without_following_links(tmp_path, state):
    workflow = load_yaml(ROOT / ".github/workflows/verify-python-release.yml")
    steps = workflow["jobs"]["qualify"]["steps"]
    repair = next(step for step in steps if step.get("name") == "Restore runner ownership of container evidence")
    upload = next(step for step in steps if "actions/upload-artifact@" in step.get("uses", ""))
    assert repair["if"] == "${{ always() && matrix.container != '' }}"
    assert steps.index(repair) < steps.index(upload)
    # Execute the workflow shell, substituting only sudo. The test needs no root
    # privileges; the command contract must preserve non-dereferencing traversal.
    commands = tmp_path / "commands"
    commands.mkdir()
    capture = tmp_path / "sudo-arguments.json"
    sudo = commands / "sudo"
    sudo.write_text(f'#!{sys.executable}\nimport json, sys\nfrom pathlib import Path\n'
                    f'Path({str(capture)!r}).write_text(json.dumps(sys.argv[1:]))\n')
    sudo.chmod(0o700)
    evidence = tmp_path / "qualification"
    outside = tmp_path / "outside"
    outside.mkdir()
    if state == "private-records":
        (evidence / "job/records/private").mkdir(parents=True, mode=0o700)
        (evidence / "link").symlink_to(outside, target_is_directory=True)
    elif state == "symlink":
        evidence.symlink_to(outside, target_is_directory=True)
    result = subprocess.run(["bash", "-euc", repair["run"]], text=True, capture_output=True,
                            env={**os.environ, "PATH": str(commands) + os.pathsep + os.environ["PATH"],
                                 "RUNNER_TEMP": str(tmp_path)})
    assert result.returncode == 0, result.stderr
    if state == "private-records":
        assert json.loads(capture.read_text()) == ["chown", "-hR", "-P", "--", f"{os.getuid()}:{os.getgid()}", str(evidence)]
    else:
        assert not capture.exists()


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


@pytest.mark.parametrize(("system", "arch", "checksum"), [
    ("Linux", "X64", "5acfd9177cfecf0bf87578f059728215ccc884388988f55f7a65041b57387d91"),
    ("Linux", "ARM64", "74f2f5c6024d397481db228db8fc25eed420db192243f88438c118e7e013e585"),
    ("macOS", "X64", "a04c2ffeac28b2003a2c13caf538ab425fcd7def3e4a41571f4a8fb370a66af3"),
    ("macOS", "ARM64", "6b71028a6b904f2ae3340ef52e595512de807d06c0a20eaef2f692581b246558"),
    ("Windows", "X64", "529e78a9cec6cd7e3e014f7ecd8bda0c113969d4ed0f2efeedb85c30943325b8"),
    ("Linux", "unknown", None),
])
def test_qualification_download_requires_the_reviewed_archive_hash(tmp_path, system, arch, checksum):
    job = load_yaml(ROOT / ".github/workflows/verify-python-release.yml")["jobs"]["qualify"]
    script = next(step["run"] for step in job["steps"] if step.get("id") == "uv")
    output = tmp_path / "output"
    result = subprocess.run(["bash", "-eu", "-c", script], env={**os.environ,
        "RUNNER_OS": system, "RUNNER_ARCH": arch, "GITHUB_OUTPUT": str(output)})
    if checksum is None:
        assert result.returncode != 0 and not output.exists()
    else:
        assert result.returncode == 0 and output.read_text().strip() == f"checksum={checksum}"
