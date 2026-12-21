"""Exercise report evidence validation and portable output at component scope.

Real contracts evaluate synthetic retained attempts; fixture wheels and process
records never establish live release qualification. The materializer is also
used by the reporting CLI integration tests.
"""

from copy import deepcopy
import hashlib
import json
import re
import shutil

import pytest

from tools.release_qualification.contracts import QualificationError, write_document
from tools.release_qualification.hosted import RUNNERS, make_execution
from tools.release_qualification.report_cli import generate_report
from tools.release_qualification.report_rendering import exit_status
from tools.release_qualification.reporting import assemble_report
from tests.component.release_qualification.test_hosted import IDENTITY, SUCCESS, execution, receipts_for


def materialize(root, manifest):
    """Create the producer's retained layout, with hashes of explicit substitute bytes."""
    wheel = b"synthetic-wheel-for-report-contract-tests"
    digest = hashlib.sha256(wheel).hexdigest()
    receipts = receipts_for(manifest)
    # Fixtures share artifact objects with identity observations. Replacing every
    # digest preserves those producer-owned relationships without package builds.
    receipts = json.loads(json.dumps(receipts).replace('a' * 64, digest))
    for index, receipt in enumerate(receipts):
        job = root / str(index)
        result = receipt["result"]
        attempt = job / "records" / result["run_id"]
        if "checks" in result:
            commands(attempt)
            artifact = attempt / "artifacts" / result["artifact"]["filename"]
            artifact.parent.mkdir(parents=True)
            artifact.write_bytes(wheel)
            write_document(attempt / "pip-install.json", {"fixture": True})
        else:
            for route in result["routes"]:
                if route["outcome"] != "passed":
                    continue
                route["evidence_directory"] = "/former/host/" + route["id"] + "/ca-qualification-fixture"
                location = attempt / route["id"] / "ca-qualification-fixture"
                commands(location)
                acquire = next(s for s in route["stages"] if s["id"] == "acquire")
                artifact = location / "artifacts" / "candidate" / acquire["observed"]["candidate"]["filename"]
                artifact.parent.mkdir(parents=True)
                artifact.write_bytes(wheel)
        write_document(attempt / "plan.json", manifest["plan"])
        write_document(attempt / "result.json", result)
        write_document(job / "receipt.json", receipt)
    return receipts


def commands(directory):
    directory.mkdir(parents=True, exist_ok=True)
    write_document(directory / "commands.json", [{"argv": ["fixture", "--version"], "stage": "fixture",
        "cwd": "/former/workspace", "started_at": "2026-01-01T00:00:00Z", "returncode": 0,
        "timed_out": False, "duration_seconds": 0.1, "stdout": "stdout.log", "stderr": "stderr.log"}])
    (directory / "stdout.log").write_text("fixture output\n")
    (directory / "stderr.log").write_text("")


@pytest.fixture
def retained(tmp_path):
    manifest = execution(index="pypi", version="1.2.3", targets=["Linux-x86_64"], python_versions=["3.11"])
    root = tmp_path / "evidence"
    materialize(root, manifest)
    return manifest, root


def report(manifest, root, **changes):
    return assemble_report(manifest["plan"], manifest, root, jobs=SUCCESS, **IDENTITY, **changes)[0]


def test_complete_bundle_is_portable_bounded_and_checksummed(retained, tmp_path):
    manifest, root = retained
    workspace = next(root.rglob("commands.json")).parent / "workspace"
    workspace.mkdir()
    (workspace / "private-profile").write_text("excluded")
    output = tmp_path / "bundle"
    result = generate_report(manifest["plan"], manifest, root, output, jobs=SUCCESS, **IDENTITY)
    assert result["outcome"] == "complete" and result["release_qualified"]
    assert exit_status(result) == 0
    assert result["completion"]["exclusions"] and result["limitations"]
    assert all(not item["publisher_verified"] for item in result["artifacts"])
    assert all(item["observations"] for item in result["artifacts"])
    moved = tmp_path / "archive"
    shutil.move(output, moved)
    checksums = json.loads((moved / "checksums.json").read_text())
    assert "checksums.json" not in checksums
    assert not any("workspace" in key for key in checksums)
    for key, digest in checksums.items():
        assert hashlib.sha256((moved / key).read_bytes()).hexdigest() == digest
    for case in result["cases"]:
        assert all((moved / path).is_file() for path in case["evidence"])
    text = (moved / "report.md").read_text()
    assert "first-release" in text and "not-applicable" in text
    assert "Matched supplied hash" not in text
    assert "stdout.log" in text and "Re-run all jobs" in text
    assert (moved / "operator-procedure.md").is_file()
    assert "Selected scope qualified: **yes**" in (moved / "summary.md").read_text()


@pytest.mark.parametrize("fault,code", [
    ("missing-log", "report-file-missing"), ("malformed-command", "report-command"),
    ("missing-command", "report-command-reference"), ("failed-command", "report-command-result"),
    ("forced-command", "report-command-result"),
    ("tampered-wheel", "report-hash"), ("different-result", "report-record-mismatch"),
    ("bad-json", "report-document"), ("symlink", "report-path"),
    ("traversal", "report-path"), ("duplicate", "duplicate-receipt"),
    ("old-receipt", "receipt-attempt"), ("missing-route-directory", "report-route-evidence"),
    ("unlinked-passed-route", "report-route-evidence"),
])
def test_invalid_evidence_cannot_support_a_pass(retained, fault, code):
    manifest, root = retained
    command_file = next(root.rglob("commands.json"))
    records = json.loads(command_file.read_text())
    if fault == "missing-log": (command_file.parent / "stdout.log").unlink()
    elif fault == "malformed-command": write_document(command_file, [None])
    elif fault == "missing-command": write_document(command_file, [])
    elif fault == "failed-command":
        records[0]["returncode"] = 3
        write_document(command_file, records)
    elif fault == "forced-command":
        records[0]["forced_termination"] = True
        write_document(command_file, records)
    elif fault == "tampered-wheel": next(root.rglob("*.whl")).write_bytes(b"wrong")
    elif fault == "different-result": write_document(next(root.rglob("result.json")), {})
    elif fault == "bad-json": command_file.write_text("{")
    elif fault == "symlink": (root / "outside").symlink_to(root.parent, target_is_directory=True)
    elif fault == "traversal":
        records[0]["stdout"] = "../outside.log"
        write_document(command_file, records)
    elif fault == "duplicate": shutil.copytree(root / "0", root / "duplicate")
    else:
        path = root / ("0" if fault == "old-receipt" else "3") / "receipt.json"
        receipt = json.loads(path.read_text())
        if fault == "old-receipt": receipt["execution_id"] = "0" * 64
        else:
            route = receipt["result"]["routes"][0]
            route.pop("evidence_directory")
            if fault == "unlinked-passed-route":
                for stage in route["stages"]:
                    stage["commands"] = []
        write_document(path, receipt)
        if fault == "unlinked-passed-route":
            write_document(next((root / "3").rglob("result.json")), receipt["result"])
    result = report(manifest, root)
    assert result["outcome"] == "invalid" and not result["release_qualified"]
    assert exit_status(result) == 2
    assert "release-qualification." + code in {d["code"] for d in result["diagnostics"]}


def test_independent_faults_accumulate_but_invalid_manifest_stops_capture(retained):
    manifest, root = retained
    next(root.rglob("*.whl")).write_bytes(b"wrong")
    next(root.rglob("stdout.log")).unlink()
    codes = {d["code"] for d in report(manifest, root)["diagnostics"]}
    assert {"release-qualification.report-hash", "release-qualification.report-file-missing"} <= codes
    manifest["execution_id"] = "0" * 64
    with pytest.raises(QualificationError, match="execution-mismatch"):
        report(manifest, root)


@pytest.mark.parametrize("jobs", [[], {}, {"plan": "success", "qualify": "cancelled"}])
def test_actions_conclusions_are_preserved_and_cannot_create_success(retained, jobs):
    manifest, root = retained
    result, _ = assemble_report(manifest["plan"], manifest, root, jobs=jobs, **IDENTITY)
    assert not result["release_qualified"] and result["job_conclusions"] == jobs
    assert result["outcome"] == ("failed" if jobs else "invalid")


def test_default_scope_qualifies_only_with_both_mac_minimum_receipts(tmp_path):
    manifest = execution(index="pypi", version="1.2.3")
    root = tmp_path / "evidence"
    receipts = materialize(root, manifest)
    bundle = tmp_path / "report"
    result = generate_report(manifest["plan"], manifest, root, bundle, jobs=SUCCESS, **IDENTITY)
    assert result["outcome"] == "complete" and result["evidence_valid"] and result["release_qualified"]
    assert not result["completion"]["exclusions"]
    rows = [line for line in (bundle / "report.md").read_text().splitlines() if "macOS 15.x" in line]
    assert len(rows) == 2 and all("OS release 15.8.3" in row for row in rows)
    for index, receipt in enumerate(receipts):
        if receipt["result"]["case"]["environment"] != "macos":
            continue
        evidence = root / str(index)
        withheld = evidence.rename(tmp_path / "withheld")
        result = report(manifest, root)
        assert result["outcome"] == "incomplete" and not result["release_qualified"]
        assert result["completion"]["missing"] == [receipt["job_id"]]
        withheld.rename(evidence)


def test_missing_jobs_and_hosts_remain_incomplete(retained, tmp_path, monkeypatch):
    manifest, root = retained
    shutil.rmtree(root / "3")
    result = report(manifest, root)
    assert result["outcome"] == "incomplete" and exit_status(result) == 1
    assert result["cases"][-1]["outcome"] == "missing"
    monkeypatch.delitem(RUNNERS, "Darwin-arm64")
    broad = execution(index="pypi", version="1.2.3")
    materialize(tmp_path / "broad", broad)
    result = report(broad, tmp_path / "broad")
    assert result["outcome"] == "incomplete"
    assert any(row["outcome"] == "blocked" for row in result["cases"])


def test_local_identity_requires_no_fabricated_actions_conclusions(retained, tmp_path):
    hosted, _ = retained
    identity = {**IDENTITY, "run_id": "local-" + "1" * 32}
    manifest = make_execution(hosted["plan"], origin="local", **identity)
    root = tmp_path / "local"
    materialize(root, manifest)
    result, _ = assemble_report(manifest["plan"], manifest, root, **identity)
    assert result["release_qualified"] and "job_conclusions" not in result
    invalid, _ = assemble_report(manifest["plan"], manifest, root, jobs=SUCCESS, **identity)
    assert invalid["outcome"] == "invalid"
    assert any(d["code"].endswith("local-job-status") for d in invalid["diagnostics"])


def test_plan_mismatch_missing_root_and_nested_output_are_explicit(retained):
    manifest, root = retained
    plan = deepcopy(manifest["plan"])
    plan["cases"].pop()
    with pytest.raises(QualificationError, match="report-plan"):
        assemble_report(plan, manifest, root, jobs=SUCCESS, **IDENTITY)
    result = report(manifest, root / "absent")
    assert result["diagnostics"][0]["code"].endswith("report-evidence-missing")
    with pytest.raises(QualificationError, match="report-output"):
        generate_report(manifest["plan"], manifest, root, root / "report", jobs=SUCCESS, **IDENTITY)


def test_markdown_treats_process_output_as_text(retained, tmp_path):
    manifest, root = retained
    command_file = next(root.rglob("commands.json"))
    records = json.loads(command_file.read_text())
    records[0]["argv"] = ["<script>bad</script>|\n[x](https://wrong.example)", "long-probe" * 500]
    write_document(command_file, records)
    output = tmp_path / "report"
    generate_report(manifest["plan"], manifest, root, output, jobs=SUCCESS, **IDENTITY)
    text = (output / "report.md").read_text()
    assert "<script>" not in text and "\\[x\\]" in text and "&lt;script&gt;" in text
    assert "full argv in linked inventory" in text and "long-probe" * 500 not in text
    assert json.loads((output / "evidence" / command_file.relative_to(root)).read_text()) == records
    assert "long-probe" not in (output / "summary.md").read_text()


def test_conflicting_acquired_bytes_cannot_qualify_even_with_matching_sidecars(retained):
    manifest, root = retained
    path = root / "0/receipt.json"
    receipt = json.loads(path.read_text())
    wheel = next((root / "0").rglob("*.whl"))
    wheel.write_bytes(b"different-valid-observation")
    receipt["result"]["artifact"]["sha256"] = hashlib.sha256(wheel.read_bytes()).hexdigest()
    write_document(path, receipt)
    write_document(next((root / "0").rglob("result.json")), receipt["result"])
    result = report(manifest, root)
    assert result["outcome"] == "invalid"
    assert any(d["code"].endswith("report-artifact-conflict") for d in result["diagnostics"])


def test_bundle_write_failure_never_publishes_a_success_record(retained, tmp_path, monkeypatch):
    from tools.release_qualification import report_rendering
    manifest, root = retained
    output = tmp_path / "report"
    original = report_rendering.write_document
    def fail_checksums(path, value):
        if path.name == "checksums.json":
            raise OSError("fixture disk full")
        original(path, value)
    monkeypatch.setattr(report_rendering, "write_document", fail_checksums)
    with pytest.raises(OSError, match="disk full"):
        generate_report(manifest["plan"], manifest, root, output, jobs=SUCCESS, **IDENTITY)
    assert not output.exists() and not list(tmp_path.glob(".qualification-report-*"))
    assert (root / "0/receipt.json").exists()
    output.mkdir()
    with pytest.raises(FileExistsError):
        generate_report(manifest["plan"], manifest, root, output, jobs=SUCCESS, **IDENTITY)
    assert output.is_dir() and not list(output.iterdir())


@pytest.mark.parametrize("fault,directory,assigned,code", [
    ("stale", "opaque", True, "receipt-attempt"),
    ("case", "opaque", True, "receipt-result"),
    ("schema", "opaque", True, "invalid-receipt"),
    ("unknown", "opaque", False, "unknown-job"),
    ("json", "local", True, "report-document"),
    ("json", "hosted", True, "report-document"),
    ("json", "opaque", False, "report-document"),
    ("null", "opaque", False, "invalid-receipt"),
])
def test_rejected_receipts_keep_links_without_guessing_unknown_jobs(retained, tmp_path, fault, directory, assigned, code):
    manifest, root = retained
    job_id = manifest["jobs"][0]["id"]
    folder = job_id if directory == "local" else f"qualification-job-{job_id}-attempt-1" if directory == "hosted" else "0"
    if folder != "0":
        (root / "0").rename(root / folder)
    path = root / folder / "receipt.json"
    receipt = json.loads(path.read_text())
    if fault == "json": path.write_text("{")
    elif fault == "null": path.write_text("null")
    else:
        if fault == "stale": receipt["execution_id"] = "0" * 64
        elif fault == "case": receipt["result"]["case"]["id"] = "another-case"
        elif fault == "schema": receipt.pop("operation")
        elif fault == "unknown": receipt["job_id"] = "unknown-job"
        write_document(path, receipt)
    output = tmp_path / "bundle"
    result = generate_report(manifest["plan"], manifest, root, output, jobs=SUCCESS, **IDENTITY)
    assert result["outcome"] == "invalid" and exit_status(result) == 2
    assert "release-qualification." + code in {item["code"] for item in result["diagnostics"]}
    row = result["cases"][0]
    linked = f"evidence/{folder}/receipt.json"
    assert row["outcome"] == ("invalid" if assigned else "missing")
    assert row["evidence"] == ([linked] if assigned else [])
    assert (output / linked).read_bytes() == path.read_bytes()
    text = (output / "report.md").read_text()
    assert f"]({linked})" in text
    if not assigned:
        assert "cannot be assigned to a planned job" in text


@pytest.mark.parametrize("origin,jobs,code", [
    ("github", None, "hosted-job-status"), ("github", {}, "hosted-job-status"),
    ("local", SUCCESS, "local-job-status"),
])
def test_bad_conclusions_do_not_hide_independent_file_faults(retained, tmp_path, origin, jobs, code):
    manifest, root = retained
    identity = IDENTITY
    if origin == "local":
        identity = {**IDENTITY, "run_id": "local-" + "2" * 32}
        manifest = make_execution(manifest["plan"], origin=origin, **identity)
        root = tmp_path / "local"
        materialize(root, manifest)
    next(root.rglob("*.whl")).write_bytes(b"changed")
    next(root.rglob("stdout.log")).unlink()
    result, _ = assemble_report(manifest["plan"], manifest, root, jobs=jobs, **identity)
    codes = [item["code"] for item in result["diagnostics"]]
    assert codes.count("release-qualification." + code) == 1
    assert {"release-qualification.report-hash", "release-qualification.report-file-missing"} <= set(codes)
    assert result["outcome"] == "invalid" and result["artifacts"]
    assert all(row["outcome"] == "complete" and row["evidence"] for row in result["cases"])
    assert "completion" not in result


@pytest.mark.parametrize("field,value", [("sha256", "short"), ("index", []), ("publisher_verified", "false"), (None, None)])
def test_malformed_acquisition_still_publishes_invalid_diagnostic_bundle(retained, tmp_path, field, value):
    manifest, root = retained
    receipt_path = root / "3/receipt.json"
    receipt = json.loads(receipt_path.read_text())
    result = receipt["result"]
    result["outcome"] = "failed"
    route = result["routes"][0]
    route["outcome"] = "failed"
    for stage in route["stages"][2:]:
        stage.update(outcome="blocked", commands=[])
        stage.pop("observed", None)
    route["stages"][2].update(outcome="failed", diagnostic={"code": "release-qualification.fixture", "message": "Install failed."})
    acquired = route["stages"][1]["observed"]
    if field is None: acquired["candidate"] = value
    else: acquired["candidate"][field] = value
    write_document(receipt_path, receipt)
    write_document(next((root / "3").rglob("result.json")), result)
    output = tmp_path / "bundle"
    report = generate_report(manifest["plan"], manifest, root, output, jobs=SUCCESS, **IDENTITY)
    assert report["outcome"] == "invalid" and exit_status(report) == 2
    assert any(item["code"].endswith("report-reference") for item in report["diagnostics"])
    assert not any(observation["case_id"].endswith("/" + route["id"]) for item in report["artifacts"] for observation in item["observations"])
    assert (output / "evidence/3/receipt.json").read_bytes() == receipt_path.read_bytes()
    assert (output / "report.md").is_file() and (output / "checksums.json").is_file()


@pytest.mark.parametrize("inventory", [True, False])
def test_failed_smoke_with_observed_environment_requires_inventory(retained, inventory):
    manifest, root = retained
    path = root / "0/receipt.json"
    receipt = json.loads(path.read_text())
    result = receipt["result"]
    result.update(outcome="failed", stage="download", diagnostic={"code": "release-qualification.fixture", "message": "Download failed."})
    result.pop("artifact")
    result.pop("installed")
    for check in result["checks"]:
        check.update(outcome="blocked", commands=[], diagnostic={"code": "release-qualification.smoke-prerequisite", "message": "Installation failed."})
        check.pop("observed", None)
    write_document(path, receipt)
    write_document(next((root / "0").rglob("result.json")), result)
    if not inventory: next((root / "0").rglob("commands.json")).unlink()
    reported = report(manifest, root)
    assert reported["outcome"] == ("failed" if inventory else "invalid")
    assert reported["evidence_valid"] is inventory
    if not inventory:
        assert any(item["code"].endswith("report-file-missing") for item in reported["diagnostics"])


@pytest.mark.parametrize("payload", ["{}", "{"])
def test_invalid_inventory_does_not_absorb_the_next_evidence_link(retained, tmp_path, payload):
    from markdown_it import MarkdownIt
    manifest, root = retained
    inventories = sorted(root.rglob("commands.json"))
    inventories[0].write_text(payload)
    output = tmp_path / "bundle"
    result = generate_report(manifest["plan"], manifest, root, output, jobs=SUCCESS, **IDENTITY)
    assert result["outcome"] == "invalid" and exit_status(result) == 2
    rendered = MarkdownIt("commonmark").enable("table").render((output / "report.md").read_text())
    # Every inventory remains a paragraph link, rather than becoming a data
    # cell in the previous malformed inventory's table.
    links = re.findall(r'<p><a href="([^"]+/commands\.json)">', rendered)
    assert links == ["evidence/" + path.relative_to(root).as_posix() for path in inventories]
