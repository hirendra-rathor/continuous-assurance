"""Qualify recorded Design Explorer admission and retained reading evidence.

Real Git and compiler inputs exercise the adapter without policy execution on
reads. Current-model cases prepare recorded evidence through Agent Tools
lifecycle fixtures. Shared runtime tests own individual admission rules and
cache races.
"""
import json
import pytest
import yaml
from continuous_assurance.corpus_runtime import reader as shared_reader
from continuous_assurance_design_explorer.runtime import DesignExplorerRuntime, DesignExplorerRuntimeError
from test_corpus_reading import reading_inputs, system, get_link
from test_snapshot_store import repository, compilation_inputs, validation_inputs, workspace_inputs
from tests.integration.runtime.reader_support import recorded_workspace, git, commit, forbid_validation
from design_explorer_test_support import record_model_validation


def test_local_output_is_captured_without_changing_git(reading_inputs, monkeypatch):
    inputs = reading_inputs
    path = inputs.model_root / "local-note.md"
    path.write_text("# Current note\nStaged content\n")
    path.write_text("# Current note\nCurrent bytes including local edits\n")
    before = inputs.git("status", "--porcelain")
    forbid_validation(monkeypatch)
    runtime = DesignExplorerRuntime(inputs.tooling, source_root=inputs.corpus)
    result = system(runtime)
    assert result.status == 200, result.payload
    assert result.payload["validation"]["outcome"] == "pass"
    snapshot = runtime.snapshots.snapshot(result.payload["snapshot_id"])
    assert next(f.content for f in snapshot.content if f.source.path == "local-note.md") == path.read_bytes()
    assert {"id": "repo:corpus", "source": "local-files"} in snapshot.inputs["repositories"]
    assert inputs.git("status", "--porcelain") == before
    perspective = get_link(runtime, result.payload["reading"][0]["href"]).payload
    assert perspective["workspace"]["source_root"] == str(inputs.corpus)


@pytest.mark.parametrize("recorded_workspace", ["local", "directory", "root"], indirect=True)
def test_load_and_reload_use_shared_reader_once_and_never_run_opa(recorded_workspace, monkeypatch):
    from continuous_assurance_design_explorer import snapshots
    workspace, health, report, external = recorded_workspace
    forbid_validation(monkeypatch)
    original = snapshots.read_workspace
    calls = []
    def counted(selection, **kwargs):
        calls.append(selection)
        return original(selection, **kwargs)
    monkeypatch.setattr(snapshots, "read_workspace", counted)
    before = git(workspace.source_root, "status", "--porcelain")
    runtime = DesignExplorerRuntime(workspace.tooling_root, source_root=workspace.source_root, model_directory=workspace.model_root)
    first = system(runtime).payload
    assert first["qualification"]["validation"] == health
    assert first["validation"]["execution"] == report["execution"]
    assert len(calls) == 1
    assert system(runtime).payload["build_id"] == first["build_id"]
    for item in first["reading"]:
        assert get_link(runtime, item["href"]).status == 200
    runtime.reload_model()
    current = system(runtime).payload
    assert current["snapshot_id"] != first["snapshot_id"] and len(calls) == 2
    assert current["qualification"]["validation"] == health
    storage = current["qualification"]["preparation"]["model_storage"]
    if external is not None:
        assert storage["commit"] == git(external, "rev-parse", "HEAD")
        assert storage["commit"] != health["source_revision"]["commit"]
        assert storage["path"] == workspace.model_root.relative_to(external).as_posix()
        assert git(external, "status", "--porcelain") == ""
    assert git(workspace.source_root, "status", "--porcelain") == before


@pytest.mark.parametrize("fault,code", [
    ("missing", "corpus.source-unavailable"),
    ("unreadable", "lifecycle.invalid-record"),
    ("nonpassing", "lifecycle.not-qualified"),
])
def test_rejected_admission_preserves_capture_and_reports_shared_diagnostic(recorded_workspace, monkeypatch, fault, code):
    workspace, health, _, _ = recorded_workspace
    forbid_validation(monkeypatch)
    runtime = DesignExplorerRuntime(workspace.tooling_root, source_root=workspace.source_root, model_directory=workspace.model_root)
    first = system(runtime).payload
    path = workspace.model_root / "state.yaml"
    if fault == "missing":
        path.unlink()
    elif fault == "unreadable":
        path.write_text("{broken")
    elif fault == "nonpassing":
        state = yaml.safe_load(path.read_text())
        state["attempt"].pop("completion")
        state["attempt"]["outcome"] = "in-progress"
        path.write_text(json.dumps(state))
    with pytest.raises(DesignExplorerRuntimeError, match=code):
        runtime.reload_model()
    current = system(runtime).payload
    for key in ("build_id", "snapshot_id", "source_status", "validation", "qualification", "reading"):
        assert current[key] == first[key], key
    assert current["reload"]["state"] == "failed" and code in current["reload"]["error"]
    assert "replacement_attempt" not in current  # No preparation result was produced.
    assert get_link(runtime, first["reading"][0]["href"]).status == 200
    fresh = DesignExplorerRuntime(workspace.tooling_root, source_root=workspace.source_root, model_directory=workspace.model_root)
    response = system(fresh)
    assert response.status == 503 and code in response.payload["error"]["message"]


@pytest.mark.parametrize("change,code,message", [
    ("binding", "corpus.input-selection-invalid", "Reopen the workspace"),
    ("identity", "corpus.input-selection-invalid", "Reopen the workspace"),
    ("missing-layout", "corpus.input-selection-invalid", "requires a supported layout"),
    ("unsupported-layout", "corpus.input-selection-invalid", "requires a supported layout"),
    ("invalid-yaml", "corpus.input-selection-invalid", "while parsing"),
    ("missing-context", "corpus.source-unavailable", "corpus-context.yaml"),
])
def test_current_model_reload_preserves_selection_guidance(tmp_path, monkeypatch, caplog, change, code, message):
    from design_explorer_test_support import REPO_ROOT

    monkeypatch.syspath_prepend(str(REPO_ROOT / "apps/agent-tools/tests"))
    from tests.lifecycle_test_support import prepare_model, write
    from tests.lifecycle_test_support import finish_group

    model = prepare_model(tmp_path)
    finish_group(model, "state-and-subsystem")
    runtime = DesignExplorerRuntime(REPO_ROOT, source_root=model.source)
    first = system(runtime).payload
    assert first["source_status"]["state"] == "equal"
    if change == "binding":
        model.root.rename(tmp_path / "replacement")
        model.root.symlink_to(tmp_path / "replacement", target_is_directory=True)
    elif change == "identity":
        path = model.root / "model/source.yaml"
        context = yaml.safe_load(path.read_text())
        context["repository"][0]["id"] = context["binding"]["repository"] = "repo:other"
        write(path, context)
    else:
        path = model.root / "model/corpus-context.yaml"
        if change == "missing-context":
            path.unlink()
        else:
            path.write_text({"missing-layout": "invalid: context\n",
                             "unsupported-layout": "layout_version: unsupported\n",
                             "invalid-yaml": "layout_version: [\n"}[change])
    with pytest.raises(DesignExplorerRuntimeError) as rejected:
        runtime.reload_model()
    assert str(rejected.value).startswith(code + ":")
    assert message in str(rejected.value)
    if change == "binding":
        assert "ca associate-model" in str(rejected.value)
    retained = system(runtime).payload
    assert retained["build_id"] == first["build_id"]
    assert retained["reload"]["error"] == str(rejected.value)
    assert not any(record.exc_info for record in caplog.records)


def test_overview_keeps_reload_state_and_attempt_from_one_observation(reading_inputs, monkeypatch):
    from continuous_assurance_design_explorer.snapshots import SnapshotLoadError

    inputs = reading_inputs
    runtime = DesignExplorerRuntime(inputs.tooling, source_root=inputs.corpus)
    first = system(runtime).payload
    # The candidate and recorded pass stay intact. A changed supplied release
    # can pass preserved-model admission while preparation produces no snapshot.
    path = runtime.modeler_root / "semantic-areas/architecture/manifest.yaml"
    manifest = yaml.safe_load(path.read_text())
    manifest["version"] = "99.0.0"
    path.write_text(yaml.safe_dump(manifest))
    forbid_validation(monkeypatch)
    original_capture = runtime.snapshots.load_capture
    completed = False

    def overlapping_capture(*args, **kwargs):
        nonlocal completed
        observed = original_capture(*args, **kwargs)
        if not completed:
            completed = True
            with pytest.raises(SnapshotLoadError):
                runtime.snapshots.reload()
        return observed

    monkeypatch.setattr(runtime.snapshots, "load_capture", overlapping_capture)
    concurrent = system(runtime).payload
    assert concurrent["build_id"] == first["build_id"]
    assert concurrent["reload"]["state"] == "idle"
    assert "replacement_attempt" not in concurrent
    after = system(runtime).payload
    assert after["reload"]["state"] == "failed" and after["reload"]["error"]
    assert after["snapshot_id"] == first["snapshot_id"]
    assert after["qualification"]["validation"] == first["qualification"]["validation"]
    attempt = after["replacement_attempt"]
    assert attempt["build_id"] != first["build_id"] and attempt["snapshot_id"] is None
    assert attempt["qualification"]["validation"] == first["qualification"]["validation"]
    assert any(d["code"] == "corpus.context-invalid"
               for d in attempt["qualification"]["preparation"]["diagnostics"])
    assert get_link(runtime, first["reading"][0]["href"]).status == 200


def test_imported_claim_is_visible_without_trusted_qualification(recorded_workspace, monkeypatch, tmp_path):
    workspace, health, _, _ = recorded_workspace
    from tests.lifecycle_test_support import private_receipts
    private_receipts(monkeypatch, tmp_path / "fresh-operator")
    forbid_validation(monkeypatch)
    runtime = DesignExplorerRuntime(workspace.tooling_root, source_root=workspace.source_root)
    result = system(runtime)
    assert result.status == 200, result.payload
    assert result.payload["qualification"] is None
    assert result.payload["reported_validation"] == health
    assert result.payload["validation"]["outcome"] == "incomplete"
    assert result.payload["reading"]
    assert not (tmp_path / "fresh-operator").exists()


def test_reload_without_local_provenance_retains_qualified_snapshot(recorded_workspace, monkeypatch, tmp_path):
    workspace, health, _, _ = recorded_workspace
    forbid_validation(monkeypatch)
    runtime = DesignExplorerRuntime(workspace.tooling_root, source_root=workspace.source_root)
    first = system(runtime).payload
    from tests.lifecycle_test_support import private_receipts
    private_receipts(monkeypatch, tmp_path / "fresh-operator")
    with pytest.raises(DesignExplorerRuntimeError, match="lacks locally verified qualification"):
        runtime.reload_model()
    current = system(runtime).payload
    assert current["snapshot_id"] == first["snapshot_id"]
    assert current["qualification"] == first["qualification"]
    assert current["reload"]["state"] == "failed"
    replacement = current["replacement_attempt"]
    assert replacement["qualification"] is None
    assert replacement["reported_validation"] == health
    assert replacement["validation"]["outcome"] == "incomplete"
    assert get_link(runtime, first["reading"][0]["href"]).status == 200
    assert not (tmp_path / "fresh-operator").exists()
