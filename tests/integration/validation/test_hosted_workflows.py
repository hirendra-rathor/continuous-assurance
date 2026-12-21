"""Verify GitHub Actions triggers, test lanes, wheel and dependency checks, releases, and job results.

These integration tests inspect the checked-in workflows and execute their Bash routing,
plugin downloads, dependency audits and result checks with local substitutes for hosted services.
"""

import hashlib
import json
import os
from pathlib import Path
import subprocess

import pytest
import yaml


ROOT = Path(__file__).resolve().parents[3]
WORKFLOWS = ROOT / ".github/workflows"


def workflow(filename):
    return yaml.safe_load((WORKFLOWS / filename).read_text())


@pytest.mark.parametrize("filename,entry_jobs,instruction", [
    ("release-skills-plugin.yml", ["build", "publish"], "build or publish"),
    ("release-python-package.yml", ["select"], "Select the main branch"),
    ("verify-python-release.yml", ["plan"], "enable windows_smoke_only"),
])
def test_unsupported_release_dispatch_fails_when_all_entry_jobs_were_skipped(filename, entry_jobs, instruction):
    rejected = workflow(filename)["jobs"]["reject-dispatch"]
    assert rejected["needs"] == (entry_jobs[0] if len(entry_jobs) == 1 else entry_jobs)
    skipped = " && ".join(f"needs.{job}.result == 'skipped'" for job in entry_jobs)
    assert rejected["if"] == "${{ !cancelled() && " + skipped + " }}"
    assert rejected["permissions"] == {} and "environment" not in rejected
    step, = rejected["steps"]
    result = subprocess.run(["bash", "-eu", "-c", step["run"]], capture_output=True, text=True)
    assert result.returncode == 1 and "::error::" in result.stdout
    assert "main branch" in result.stdout and "hirendra-rathor/continuous-assurance" in result.stdout
    assert instruction in result.stdout


def test_plugin_publication_requires_a_separate_manual_run():
    release = workflow("release-skills-plugin.yml")
    assert list(release["on"]) == ["workflow_dispatch"]
    inputs = release["on"]["workflow_dispatch"]["inputs"]
    assert inputs["mode"]["default"] == "build" and inputs["mode"]["options"] == ["build", "publish"]
    assert release["permissions"] == {"contents": "read"}
    for mode in ("build", "publish"):
        job = release["jobs"][mode]
        assert "github.ref == 'refs/heads/main'" in job["if"] and f"inputs.mode == '{mode}'" in job["if"]
        assert "github.repository == 'hirendra-rathor/continuous-assurance'" in job["if"]
    build = release["jobs"]["build"]
    assert build["permissions"] == {"actions": "read", "contents": "read"}
    assert any("make plugin" in step.get("run", "") for step in build["steps"])
    publish = release["jobs"]["publish"]
    assert publish["permissions"] == {"actions": "read", "contents": "write"}
    assert publish["concurrency"]["cancel-in-progress"] is False
    checkout = publish["steps"][0]
    assert checkout["uses"].startswith("actions/checkout@")
    assert checkout["with"]["fetch-depth"] == 0 and checkout["with"]["persist-credentials"] is False
    assert publish["steps"][-1]["run"] == "python3 -m scripts.publish_plugin"


def test_plugin_build_retains_and_downloads_the_original_file():
    steps = workflow("release-skills-plugin.yml")["jobs"]["build"]["steps"]
    build = next(step for step in steps if step.get("id") == "build")
    assert 'archive="dist/continuous-assurance-plugin-$version.zip"' in build["run"]
    upload = next(step for step in steps if "actions/upload-artifact@" in step.get("uses", ""))
    assert upload["id"] == "upload"
    assert upload["with"] == {
        "path": "${{ steps.build.outputs.archive }}", "archive": False,
        "if-no-files-found": "error", "retention-days": 30,
    }
    verify = next(step for step in steps if step.get("id") == "verify")
    summary = next(step for step in steps if "ARTIFACT_URL" in step.get("env", {}))
    assert steps.index(build) < steps.index(upload) < steps.index(verify) < steps.index(summary)
    assert "if" not in summary and not verify.get("continue-on-error")
    assert verify["env"]["GH_TOKEN"] == "${{ github.token }}"
    assert verify["env"]["ARTIFACT_ID"] == "${{ steps.upload.outputs.artifact-id }}"
    assert verify["env"]["ARTIFACT_DIGEST"] == "${{ steps.upload.outputs.artifact-digest }}"
    assert summary["env"]["ARTIFACT_URL"] == "${{ steps.upload.outputs.artifact-url }}"


@pytest.mark.parametrize("fault,delays,diagnostic", [
    ("none", [0], None),
    ("delayed", [0, 5, 10], None),
    ("unavailable", [0, 5, 10, 20, 40], "Artifact 456 is still unavailable for download"),
    ("filename", [0], "artifact name or SHA-256 differs"),
    ("digest", [0], "artifact name or SHA-256 differs"),
    ("bytes", [0], "downloaded plugin differs"),
])
def test_plugin_verification_retries_unavailable_reads_by_upload_id(tmp_path, fault, delays, diagnostic):
    steps = workflow("release-skills-plugin.yml")["jobs"]["build"]["steps"]
    verify = next(step for step in steps if step.get("id") == "verify")
    filename = "continuous-assurance-plugin-1.2.3.zip"
    archive = tmp_path / "dist" / filename
    archive.parent.mkdir()
    archive.write_bytes(b"original plugin bytes")
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    (tmp_path / "plugin.sha256").write_text(f"{digest}  dist/{filename}\n")
    (tmp_path / "download").write_bytes(b"wrapped" if fault == "bytes" else archive.read_bytes())
    # Simulate a missing metadata response followed by a failed, partial ZIP download.
    stand_in = """
        sleep() { echo "$1" >> delays; }
        gh() {
          case "$*" in
            "api repos/owner/repo/actions/artifacts/456 --jq .name")
              if [[ "$FAULT" == delayed && ! -e metadata ]]; then touch metadata; return 1; fi
              echo "$FILENAME" ;;
            "api repos/owner/repo/actions/artifacts/456/zip")
              if [[ "$FAULT" == unavailable || ( "$FAULT" == delayed && ! -e partial ) ]]; then
                touch partial
                echo incomplete
                return 1
              fi
              cat download ;;
            *) echo "unexpected request $*" >&2; return 1 ;;
          esac
        }
    """
    env = {**os.environ, "RUNNER_TEMP": str(tmp_path), "GITHUB_REPOSITORY": "owner/repo",
           "ARTIFACT_ID": "456", "ARTIFACT_DIGEST": "0" * 64 if fault == "digest" else digest,
           "FAULT": fault, "FILENAME": filename + ".zip" if fault == "filename" else filename}
    result = subprocess.run(["bash", "-eu", "-c", stand_in + verify["run"]], cwd=tmp_path,
                            env=env, capture_output=True, text=True)
    assert [int(delay) for delay in (tmp_path / "delays").read_text().splitlines()] == delays
    if diagnostic:
        assert result.returncode == 1 and diagnostic in result.stdout
    else:
        assert result.returncode == 0, result.stderr


def test_plugin_summary_links_the_verified_download(tmp_path):
    steps = workflow("release-skills-plugin.yml")["jobs"]["build"]["steps"]
    show = next(step for step in steps if "ARTIFACT_URL" in step.get("env", {}))
    filename = "continuous-assurance-plugin-1.2.3.zip"
    digest = "b" * 64
    (tmp_path / "plugin.sha256").write_text(f"{digest}  dist/{filename}\n")
    url = "https://github.com/owner/repo/actions/runs/123/artifacts/456"
    summary = tmp_path / "summary.md"
    env = {**os.environ, "RUNNER_TEMP": str(tmp_path), "GITHUB_STEP_SUMMARY": str(summary),
           "GITHUB_RUN_ID": "123", "GITHUB_RUN_ATTEMPT": "2", "GITHUB_SHA": "a" * 40,
           "ARTIFACT_URL": url}
    subprocess.run(["bash", "-eu", "-c", show["run"]], cwd=tmp_path, env=env, check=True)
    text = summary.read_text()
    assert f"[Download `{filename}`]({url})" in text
    assert "upload it directly to the OpenAI plugin directory" in text
    for key, value in (("candidate_run_id", "123"), ("candidate_attempt", "2"), ("zip_sha256", digest)):
        assert f"| `{key}` | `{value}` |" in text


def test_linux_ci_events_and_pr_selection():
    ci = workflow("validate-changes.yml")
    events = ci["on"]
    assert set(events) == {"pull_request", "push", "workflow_dispatch"}
    assert events["pull_request"] is None
    assert events["push"] == {"branches": ["main"]}
    checkpoint = events["workflow_dispatch"]["inputs"]["checkpoint"]
    assert checkpoint["options"] == ["main", "coverage"] and checkpoint["default"] == "main"
    assert ci["permissions"] == {"contents": "read"}
    assert ci["concurrency"]["cancel-in-progress"] == "${{ github.event_name == 'pull_request' }}"
    jobs = ci["jobs"]
    assert {job["runs-on"] for job in jobs.values() if "runs-on" in job} == {"ubuntu-24.04"}
    plan = jobs["plan"]
    assert plan["if"] == "${{ github.event_name == 'pull_request' }}"
    assert plan["env"]["PR_BASE"] == "${{ github.event.pull_request.base.sha }}"
    assert plan["steps"][0]["with"]["fetch-depth"] == 0
    assert not any("setup-node@" in step.get("uses", "") or ".codex/setup.sh" in step.get("run", "")
                   for step in plan["steps"])
    validate = jobs["validate"]
    assert validate["needs"] == "plan"
    assert "!cancelled()" in validate["if"] and "github.event_name != 'pull_request'" in validate["if"]
    assert "needs.plan.result == 'success' && needs.plan.outputs.pr_mode == 'software'" in validate["if"]
    assert jobs["wheels"]["needs"] == "plan"
    assert jobs["wheels"]["if"] == "${{ github.event_name == 'pull_request' && needs.plan.outputs.pr_wheels == 'linux' }}"
    assert jobs["wheels"]["uses"] == "./.github/workflows/build-and-test-wheels.yml"
    assert jobs["wheels"]["with"] == {"linux_only": True}


def test_hosted_lanes_cover_one_checkpoint_and_preserve_attempt_evidence():
    jobs = workflow("validate-changes.yml")["jobs"]
    validate = jobs["validate"]
    assert validate["strategy"]["fail-fast"] is False
    lanes = validate["strategy"]["matrix"]["include"]
    assert [(job["lane"], job["shard"]) for job in lanes] == [
        *(("parallel", f"{n}/6") for n in range(6)), ("serial", ""), ("journey", ""),
    ]
    assert len({job["name"] for job in lanes}) == len(lanes)
    assert validate["env"]["TEST_SHARD"] == "${{ matrix.shard }}"
    assert validate["env"]["TEST_LANE"] == "${{ matrix.lane }}"
    upload = validate["steps"][-1]
    assert upload["if"] == "${{ always() }}"
    assert upload["with"]["include-hidden-files"] is True
    assert upload["with"]["name"] == "validation-${{ matrix.name }}-attempt-${{ github.run_attempt }}"
    coverage = jobs["coverage"]
    assert coverage["needs"] == "validate"
    assert "needs.validate.result == 'success' && inputs.checkpoint == 'coverage'" in coverage["if"]
    download = next(step["with"] for step in coverage["steps"] if "actions/download-artifact@" in step.get("uses", ""))
    assert download["pattern"] == "validation-*"
    assert download.get("merge-multiple", False) is False
    assert any("tools.testing.coverage_report .validation-reports --shards 6" in step.get("run", "")
               for step in coverage["steps"])


def test_nightly_schedule_and_manual_dispatch_run_native_wheels_and_windows_source():
    nightly = workflow("test-platforms-nightly.yml")
    assert nightly["on"] == {
        "schedule": [{"cron": "17 3 * * *", "timezone": "America/New_York"}],
        "workflow_dispatch": None,
    }
    assert nightly["permissions"] == {"contents": "read"}
    wheels = nightly["jobs"]["wheels"]
    assert wheels["uses"] == "./.github/workflows/build-and-test-wheels.yml"
    assert wheels["with"] == {"linux_only": False}
    windows = nightly["jobs"]["windows-source"]
    assert windows["runs-on"] == "windows-2025"
    assert any("tools.testing.windows_source" in step.get("run", "") for step in windows["steps"])
    assert windows["steps"][-1]["if"] == "${{ always() }}"
    assert windows["steps"][-1]["with"]["if-no-files-found"] == "error"

    reusable = workflow("build-and-test-wheels.yml")
    assert set(reusable["on"]) == {"workflow_call"}
    scope = reusable["on"]["workflow_call"]["inputs"]["linux_only"]
    assert scope["type"] == "boolean" and scope["required"] is True
    jobs = reusable["jobs"]
    smoke = jobs["linux-smoke"]
    assert smoke["if"] == "${{ inputs.linux_only }}" and smoke["runs-on"] == "ubuntu-24.04"
    assert "check_installed_wheel.sh Linux-x86_64 dist" in smoke["steps"][-1]["run"]
    build = jobs["build"]
    assert build["if"] == "${{ !inputs.linux_only }}"
    targets = json.loads((ROOT / "distribution/opa/release.json").read_text())["targets"]
    assert set(build["outputs"]) == {row["target"] for row in build["strategy"]["matrix"]["include"]} == set(targets)
    assert jobs["originals"]["needs"] == "build"
    for job in ("metadata", "wheel", "windows-wheel"):
        verifier = jobs[job]
        assert verifier["needs"] == "originals"
        download = next(step for step in verifier["steps"] if "actions/download-artifact@" in step.get("uses", ""))
        assert "artifact-ids" in download["with"]
        assert any("wheel_artifacts.py verify" in step.get("run", "") for step in verifier["steps"])
    assert {row["target"] for row in jobs["wheel"]["strategy"]["matrix"]["include"]} == set(targets) - {"Windows-x86_64"}
    assert jobs["windows-wheel"]["runs-on"] == "windows-2025"
    assert jobs["windows-wheel"]["strategy"]["matrix"]["python"] == ["3.11", "3.15"]
    steps = jobs["windows-wheel"]["steps"]
    selection = next(step for step in steps if step.get("id") == "fixtures")
    helper = "tools/windows_workflow/ntfs_fixtures.ps1"
    assert selection["run"] == f"./{helper}"
    source_selection = next(step for step in windows["steps"] if step.get("id") == "fixtures")
    assert source_selection["run"] == f"./{helper} -SourceCheckout"
    source_steps = [step for step in windows["steps"] if "run" in step and step != source_selection]
    assert all(step["working-directory"] == "${{ steps.fixtures.outputs.source }}" for step in source_steps)
    script = (ROOT / helper).read_text()
    assert "$drive.DriveType -eq 'Fixed' -and $drive.DriveFormat -eq 'NTFS'" in script
    assert "[Environment]::GetFolderPath('LocalApplicationData')" in script
    assert all(f'"{key}=$root"' in script for key in ("path", "TEMP", "TMP"))
    assert "if (!(Test-LocalNtfs $source))" in script and "$head -ne $env:GITHUB_SHA" in script
    workdirs = {step["working-directory"] for step in steps if "working-directory" in step}
    assert workdirs == {"${{ steps.fixtures.outputs.path }}"}
    install = next(step["run"] for step in steps if "verify_windows_wheel.py" in step.get("run", ""))
    assert all(f"echo {key}=%CD%" in install for key in ("CODEX_HOME", "CLAUDE_CONFIG_DIR", "LOCALAPPDATA"))


def test_nightly_uses_verified_wheels_and_freezes_runtime_before_installing_test_tools():
    job = workflow("test-platforms-nightly.yml")["jobs"]["dependencies"]
    assert job["needs"] == "wheels" and job["strategy"]["fail-fast"] is False
    assert "environment" not in job and "permissions" not in job
    assert {row["target"] for row in job["strategy"]["matrix"]["include"]} == {"Linux-x86_64", "Windows-x86_64"}
    steps = job["steps"]
    assert steps[0]["with"]["persist-credentials"] is False
    download = next(step for step in steps if "actions/download-artifact@" in step.get("uses", ""))
    assert "fromJSON(needs.wheels.outputs.originals).wheels[matrix.target].artifact_id" in download["with"]["artifact-ids"]
    install, smoke, audit, compatibility = [step for step in steps if "run" in step]
    assert all(step["working-directory"] == "${{ runner.temp }}" for step in (install, smoke, audit, compatibility))
    assert install["env"]["BUILDER_ORIGINALS"] == "${{ needs.wheels.outputs.originals }}"
    script = install["run"]
    assert script.index("wheel_artifacts.py") < script.index("verify --target") < script.index("pip --python runtime install")
    assert "uv venv" in script and "install --report install.json dist/*.whl" in script
    assert all(flag not in script for flag in ("--no-deps", "--constraint", "--locked"))
    assert "pip --python runtime freeze --all --exclude continuous-assurance | tee runtime.txt" in script
    assert "pip --python runtime check" in smoke["run"] and "/ca --version" in smoke["run"]
    assert audit["if"] == "${{ !cancelled() && steps.install.outcome == 'success' }}"
    assert compatibility["if"] == "${{ !cancelled() && runner.os == 'Linux' && steps.smoke.outcome == 'success' }}"
    assert "install --constraint runtime.txt pytest" in compatibility["run"]
    assert "runtime/bin/python -I -m pytest" in compatibility["run"]
    for path in ("tests/component/markdown", "tests/component/layouts", "apps/corpus-mcp/tests/stdio_process_smoke.py"):
        assert path in compatibility["run"] and (ROOT / path).exists()
    upload = next(step for step in steps if "actions/upload-artifact@" in step.get("uses", ""))
    assert steps.index(install) < steps.index(upload) < steps.index(smoke)
    assert upload["if"] == smoke["if"] == audit["if"]
    assert not upload.get("continue-on-error")
    assert all(name in upload["with"]["path"] for name in ("runtime.txt", "install.json"))


@pytest.mark.parametrize("status", [0, 1, 2])
def test_nightly_audit_checks_only_resolved_versions_and_propagates_failures(tmp_path, status):
    job = workflow("test-platforms-nightly.yml")["jobs"]["dependencies"]
    audit = next(step for step in job["steps"] if "pip-audit" in step.get("run", ""))
    assert not job.get("continue-on-error") and not audit.get("continue-on-error")
    stand_in = 'uvx() { printf "%s\\n" "$@"; return "$STATUS"; }\n'
    result = subprocess.run(["bash", "-eo", "pipefail", "-c", stand_in + audit["run"]], cwd=tmp_path,
                            env={**os.environ, "STATUS": str(status)}, capture_output=True, text=True)
    tool, *options = result.stdout.splitlines()
    assert tool.startswith("pip-audit==")
    assert options == ["--strict", "--aliases", "--disable-pip", "--no-deps", "-r", "runtime.txt"]
    assert result.returncode == status


@pytest.mark.parametrize("event,checkpoint,expected", [
    ("pull_request", "", ["validate-pr", "BASE=base-sha"]),
    ("push", "", ["validate-main"]),
    ("workflow_dispatch", "main", ["validate-main"]),
    ("workflow_dispatch", "coverage", ["validate-ci"]),
])
def test_event_invokes_its_make_checkpoint(event, checkpoint, expected, tmp_path):
    steps = workflow("validate-changes.yml")["jobs"]["validate"]["steps"]
    step = next(step for step in steps if step.get("id") == "validation")
    runtime = tmp_path / "continuous-assurance-tools"
    runtime.mkdir()
    (runtime / "environment.sh").touch()
    env = {**os.environ, "RUNNER_TEMP": str(tmp_path), "EVENT_NAME": event,
           "PR_BASE": "base-sha", "REQUESTED_CHECKPOINT": checkpoint}
    script = 'make() { printf "%s\\n" "$@"; }\n' + step["run"]
    assert subprocess.check_output(["bash", "-e", "-c", script], env=env, text=True).splitlines() == expected


@pytest.mark.parametrize("event,checkpoint,plan,mode,scope,linux,wheel,coverage,accepted", [
    ("pull_request", "", "success", "documentation", "none", "skipped", "skipped", "skipped", True),
    ("pull_request", "", "success", "lint", "none", "skipped", "skipped", "skipped", True),
    ("pull_request", "", "success", "software", "none", "success", "skipped", "skipped", True),
    ("pull_request", "", "success", "software", "linux", "success", "success", "skipped", True),
    ("pull_request", "", "failure", "documentation", "none", "skipped", "skipped", "skipped", False),
    ("pull_request", "", "success", "software", "full", "success", "success", "skipped", False),
    ("pull_request", "", "success", "software", "linux", "success", "skipped", "skipped", False),
    ("pull_request", "", "success", "software", "linux", "success", "failure", "skipped", False),
    ("pull_request", "", "success", "software", "none", "cancelled", "skipped", "skipped", False),
    ("push", "", "skipped", "", "", "success", "skipped", "skipped", True),
    ("push", "", "skipped", "", "", "failure", "skipped", "skipped", False),
    ("push", "", "skipped", "", "", "skipped", "skipped", "skipped", False),
    ("push", "", "skipped", "", "", "success", "success", "skipped", False),
    ("workflow_dispatch", "main", "skipped", "", "", "success", "skipped", "skipped", True),
    ("workflow_dispatch", "coverage", "skipped", "", "", "success", "skipped", "success", True),
    ("workflow_dispatch", "coverage", "skipped", "", "", "success", "skipped", "skipped", False),
    ("workflow_dispatch", "unknown", "skipped", "", "", "success", "skipped", "skipped", False),
])
def test_required_validation_only_accepts_complete_selected_jobs(
    event, checkpoint, plan, mode, scope, linux, wheel, coverage, accepted,
):
    gate = workflow("validate-changes.yml")["jobs"]["required"]
    assert gate["name"] == "Required validation" and gate["if"] == "${{ always() }}"
    assert set(gate["needs"]) == {"plan", "validate", "wheels", "coverage"}
    env = {**os.environ, "EVENT_NAME": event, "REQUESTED_CHECKPOINT": checkpoint,
           "PLANNING_RESULT": plan, "PR_MODE": mode, "PR_WHEELS": scope,
           "VALIDATION_RESULT": linux, "WHEELS_RESULT": wheel, "COVERAGE_RESULT": coverage}
    result = subprocess.run(["bash", "-e", "-c", gate["steps"][0]["run"]], env=env, capture_output=True, text=True)
    assert (result.returncode == 0) is accepted, result.stdout


@pytest.mark.parametrize("changes,failed_reads,polls,expected", [
    ({}, 0, 1, True), ({}, 1, 2, True), ({}, 20, 20, False),
    ({"conclusion": "failure"}, 0, 1, False), ({"head_sha": "b" * 40}, 0, 1, False),
    ({"head_branch": "feature"}, 0, 1, False), ({"event": "pull_request"}, 0, 1, False),
    ({"status": "queued"}, 0, 20, False),
])
def test_production_requires_main_push_validation_of_candidate_commit(tmp_path, changes, failed_reads, polls, expected):
    jobs = workflow("release-python-package.yml")["jobs"]
    steps = jobs["prepare"]["steps"]
    ci = next(step for step in steps if "validate-changes.yml" in step.get("run", ""))
    assert ci["if"] == "env.PACKAGE_INDEX == 'pypi' && steps.prepare.outputs.has-files == 'true'"
    assert steps.index(ci) < next(i for i, step in enumerate(steps) if step.get("id") == "upload")
    revision = "a" * 40
    (tmp_path / "candidate").mkdir()
    (tmp_path / "candidate/candidate.json").write_text(json.dumps({"source": {"revision": revision}}))
    run = {"head_sha": revision, "head_branch": "main", "event": "push",
           "status": "completed", "conclusion": "success", **changes}
    # A failed API call must never authorize an upload, even if it also wrote JSON.
    (tmp_path / "gh").write_text("""#!/bin/sh
echo "$@" >> calls
echo "$RUNS"
test "$(wc -l < calls)" -gt "$FAILED_READS"
""")
    (tmp_path / "sleep").write_text("#!/bin/sh\nexit 0\n")
    for command in ("gh", "sleep"):
        (tmp_path / command).chmod(0o755)
    summary = tmp_path / "summary"
    result = subprocess.run(["bash", "-e", "-c", ci["run"]], cwd=tmp_path, capture_output=True, text=True, env={
        **os.environ, "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"], "GITHUB_REPOSITORY": "owner/repo",
        "FAILED_READS": str(failed_reads), "RUNS": json.dumps({"workflow_runs": [run]}),
        "GITHUB_STEP_SUMMARY": str(summary),
    })
    assert (tmp_path / "calls").read_text().splitlines() == [
        f"api repos/owner/repo/actions/workflows/validate-changes.yml/runs?branch=main&event=push&head_sha={revision}&per_page=1"
    ] * polls
    if expected:
        assert result.returncode == 0 and revision in summary.read_text()
    else:
        assert result.returncode != 0 and "::error::No successful main push validation" in result.stdout
