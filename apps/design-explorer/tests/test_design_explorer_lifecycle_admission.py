"""Qualify Design Explorer admission and browsing of stale or relocated model evidence.

Integration cases use real Compact policies and disposable source/model fixtures.
Agent Tools owns workflow completion; these cases exercise its application consumers.
"""
import shutil

import pytest

from tools.yaml_loader import load_yaml
from agent_tools.construction.context import TOOLING
from continuous_assurance.corpus_runtime import read_workspace
from continuous_assurance.corpus_runtime.workspace import WorkspaceSelection
from continuous_assurance.repository_files import InputError
from continuous_assurance.model_workspace import associate_model
from tests.lifecycle_test_support import write, git, finish_group
from tests.lifecycle_test_support import ready_model as ready_model


def test_named_source_scope_admits_qualified_browsing(ready_model):
    from continuous_assurance_design_explorer.runtime import DesignExplorerRuntime

    model = ready_model
    path = model.root / "model/source.yaml"
    source = load_yaml(path)
    source["binding"]["scope"] = {"areas": [{"responsibility": "Receive parcels", "paths": ["desk.py"]}]}
    write(path, source)
    finish_group(model, "state-and-subsystem")
    runtime = DesignExplorerRuntime(TOOLING, source_root=model.source, model_directory=model.root)
    response = runtime.continuous_assurance_get("/api/design-explorer/continuous-assurance/system", "")
    assert response.status == 200
    payload = response.payload
    assert payload["qualification"]["preparation"]["diagnostics"] == []
    reader = runtime.snapshots.reader(payload["snapshot_id"])
    assert all(reader.get("perspective", perspective["id"])["groups"] for perspective in payload["reading"])


def test_external_storage_commits_metadata_and_current_evidence_before_admission(ready_model, tmp_path):
    model = ready_model
    external = tmp_path / "external"
    external.mkdir()
    selected = external / "selected"
    shutil.move(model.root, selected)
    associate_model(model.source, selected, tooling_root=TOOLING)
    model.root = selected
    git(external, "init", "-qb", "main")
    git(external, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-qm", "Model storage", "--allow-empty")
    finish_group(model, "state-and-subsystem")
    workspace = WorkspaceSelection.load(model.source, tooling_root=TOOLING, model_directory=model.root)
    with pytest.raises(InputError):
        read_workspace(workspace)
    from continuous_assurance_design_explorer.runtime import DesignExplorerRuntime
    preview = DesignExplorerRuntime(TOOLING, source_root=model.source, model_directory=model.root).continuous_assurance_get("/api/design-explorer/continuous-assurance/system", "")
    assert preview.status == 200 and preview.payload["snapshot_id"]
    assert preview.payload["qualification"]["preparation"]["diagnostics"][0]["code"] == "design-explorer.qualification-stale"
    git(external, "add", ".")
    git(external, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-qm", "Qualified model")
    result = read_workspace(workspace)
    assert result.snapshot is not None
    assert result.qualification["preparation"]["model_storage"]["commit"] == git(external, "rev-parse", "HEAD")
    git(external, "rm", "--cached", "selected/model/source.yaml")
    (external / ".gitignore").write_text("selected/model/source.yaml\n")
    git(external, "add", ".gitignore")
    git(external, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-qm", "Untrack required metadata")
    with pytest.raises(InputError):
        read_workspace(workspace)


@pytest.mark.parametrize("drift,code", [
    ("source", "corpus.source-revision-invalid"),
    ("dirty", "corpus.source-dirty"),
    ("resources", "lifecycle.qualification-stale"),
    ("relocated", "lifecycle.local-validation-unverified"),
])
def test_design_explorer_browses_preserved_model_with_stale_or_unverified_evidence(ready_model, monkeypatch, tmp_path, drift, code):
    from continuous_assurance_design_explorer.runtime import DesignExplorerRuntime
    from continuous_assurance.model_lifecycle import authority
    from tests.integration.runtime.reader_support import forbid_validation
    model = ready_model
    finish_group(model, "state-and-subsystem")
    runtime = DesignExplorerRuntime(TOOLING, source_root=model.source, model_directory=model.root)
    first = runtime.continuous_assurance_get("/api/design-explorer/continuous-assurance/system", "").payload
    assert first["qualification"]["preparation"]["diagnostics"] == []
    before = {p.relative_to(model.root): p.read_bytes() for p in model.root.rglob("*") if p.is_file()}
    if drift == "source":
        git(model.source, "rm", "desk.py")  # The preserved model still cites this now-missing source.
        git(model.source, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-qm", "Remove source")
    elif drift == "dirty":
        (model.source / "desk.py").write_text("Uncommitted source changes\n")
    elif drift == "resources":
        def changed(*args, **kwargs):
            return "f" * 64
        monkeypatch.setattr(authority, "resources_receipt", changed)
    else:
        selected = tmp_path / "uncommitted-model"
        shutil.move(model.root, selected)
        associate_model(model.source, selected, tooling_root=TOOLING)
        model.root = selected
        runtime = DesignExplorerRuntime(TOOLING, source_root=model.source, model_directory=model.root)
    workspace = WorkspaceSelection.load(model.source, tooling_root=TOOLING, model_directory=model.root)
    source_status = git(model.source, "status", "--porcelain")
    forbid_validation(monkeypatch)
    with pytest.raises(InputError, match=".") as refused:
        read_workspace(workspace)
    assert refused.value.code == code  # The default shared reader still requires current qualification.
    from continuous_assurance.corpus_snapshots import preparation
    from unittest.mock import patch
    with patch.object(preparation, "load_sources", wraps=preparation.load_sources) as capture, \
         patch.object(preparation, "compile_sources", wraps=preparation.compile_sources) as compile_graph:
        runtime.reload_model()
        response = runtime.continuous_assurance_get("/api/design-explorer/continuous-assurance/system", "")
    assert capture.call_count == compile_graph.call_count == 1
    assert response.status == 200, response.payload
    current = response.payload
    assert current["snapshot_id"] and len(current["reading"]) == 6
    if drift == "relocated":
        assert current["qualification"] is None
        assert current["reported_validation"] == first["qualification"]["validation"]
        assert current["validation"]["outcome"] == "incomplete"
        assert any(d["code"] == code for d in current["validation"]["diagnostics"])
    else:
        assert current["qualification"]["validation"] == first["qualification"]["validation"]
        preparation = current["qualification"]["preparation"]
        assert preparation["model_storage"] == {"kind": "local-files", "root": str(model.root)}
        assert [(d["code"], d["severity"]) for d in preparation["diagnostics"]] == [("design-explorer.qualification-stale", "warning")]
    reader = runtime.snapshots.reader(current["snapshot_id"])
    for perspective in current["reading"]:
        page = reader.get("perspective", perspective["id"])
        for group in page["groups"]:
            for facet in group["facets"]:
                assert reader.get("facet", facet["id"])["article"]
    assert {p.relative_to(model.root): p.read_bytes() for p in model.root.rglob("*") if p.is_file()} == before
    assert git(model.source, "status", "--porcelain") == source_status


@pytest.mark.parametrize("revision_delta", [-1, 1])
def test_design_explorer_reads_matching_areas_from_another_modeler_revision(ready_model, monkeypatch, tmp_path, revision_delta):
    from continuous_assurance_design_explorer.config import DesignExplorerConfig
    from continuous_assurance_design_explorer.runtime import DesignExplorerRuntime, DesignExplorerRuntimeError
    from continuous_assurance.repository_sources.modelers import resolve_modeler
    from tests.integration.runtime.reader_support import forbid_validation

    model = ready_model
    path = model.root / "model/corpus-context.yaml"
    context = load_yaml(path)
    finish_group(model, "state-and-subsystem")
    before = {p: p.read_bytes() for p in model.root.rglob("*") if p.is_file()}
    package = tmp_path / "updated-modeler"
    shutil.copytree(TOOLING / "modelers/compact", package)
    manifest = load_yaml(package / "modeler.yaml")
    manifest["revision"] += revision_delta
    write(package / "modeler.yaml", manifest)
    forbid_validation(monkeypatch)

    with pytest.raises(InputError) as rejected:
        resolve_modeler(package, tooling_root=TOOLING, reference=context["modeler"])
    assert rejected.value.code == "corpus.modeler-mismatch"
    runtime = DesignExplorerRuntime(TOOLING, source_root=model.source, modeler_root=package)
    response = runtime.continuous_assurance_get("/api/design-explorer/continuous-assurance/system", "")
    assert response.status == 200, response.payload
    assert response.payload["snapshot_id"] and len(response.payload["reading"]) == 6
    assert response.payload["workspace"]["modeler"] == context["modeler"]
    result = runtime.snapshots.load()
    assert result.snapshot.inputs["modeler"]["revision"] == manifest["revision"]
    assert result.snapshot.inputs["contexts"][0]["modeler"] == context["modeler"]
    assert result.snapshot.graph["claims"]
    config = DesignExplorerConfig.load(TOOLING, modeler_root=package)
    assert len(config.definition_catalog.sources.areas) == 6
    assert config.definition_catalog.definition_data("area:architecture")[0]["predicates"]
    assert [(d["code"], d["severity"]) for d in result.qualification["preparation"]["diagnostics"]] == [
        ("design-explorer.qualification-stale", "warning")]
    runtime.reload_model()
    assert runtime.snapshots.load().snapshot is not None
    assert {p: p.read_bytes() for p in before} == before
    manifest["revision"] += 1
    write(package / "modeler.yaml", manifest)
    with pytest.raises(DesignExplorerRuntimeError, match="modeler changed"):
        runtime.reload_model()
    assert runtime.snapshots.load().snapshot is not None


@pytest.mark.parametrize("fault", ["area-release", "area-layout", "corpus-layout"])
def test_design_explorer_revision_independence_preserves_contract_checks(ready_model, tmp_path, fault):
    from continuous_assurance_design_explorer.runtime import DesignExplorerRuntime

    model = ready_model
    finish_group(model, "state-and-subsystem")
    package = tmp_path / "updated-modeler"
    shutil.copytree(TOOLING / "modelers/compact", package)
    manifest = load_yaml(package / "modeler.yaml")
    manifest["revision"] += 1
    write(package / "modeler.yaml", manifest)
    # Verification has no dependents, so a release mismatch reaches the
    # Perspective binding check without an unrelated dependency-range failure.
    path = (model.root / "model/corpus-context.yaml" if fault == "corpus-layout" else
            package / "semantic-areas/verification/manifest.yaml")
    value = load_yaml(path)
    value["version" if fault == "area-release" else "layout_version"] = "99.0.0"
    write(path, value)
    runtime = DesignExplorerRuntime(TOOLING, source_root=model.source, modeler_root=package)
    response = runtime.continuous_assurance_get("/api/design-explorer/continuous-assurance/system", "")
    if fault == "corpus-layout":
        assert response.status == 503
        assert "supported layout" in response.payload["error"]["message"]
    else:
        result = runtime.snapshots.load()
        assert result.snapshot is None
        if fault == "area-release":
            assert result.loading_diagnostics == ()
            diagnostics = result.qualification["preparation"]["diagnostics"]
            assert any(d["code"] == "corpus.context-invalid" and "selected release" in d["message"]
                       and d.get("location", {}).get("path") == "model/corpus-context.yaml"
                       for d in diagnostics), diagnostics
        else:
            diagnostics = [*result.loading_diagnostics, *result.qualification["preparation"]["diagnostics"]]
            assert "corpus.area-selection-invalid" in {d["code"] for d in diagnostics}


@pytest.mark.parametrize("fault,code", [
    ("remote", "corpus.workspace-repository-mismatch"),
    ("unverified", "lifecycle.local-validation-unverified"),
])
def test_modeler_revision_difference_preserves_source_and_qualification_checks(ready_model, tmp_path, monkeypatch, fault, code):
    from continuous_assurance_design_explorer.runtime import DesignExplorerRuntime
    from tests.integration.runtime.reader_support import forbid_validation

    model = ready_model
    source_path = model.root / "model/source.yaml"
    source = load_yaml(source_path)
    declared = next(r for r in source["repository"] if r["id"] == source["binding"]["repository"])
    declared["url"] = "https://example.invalid/expected/source.git"
    write(source_path, source)
    finish_group(model, "state-and-subsystem")
    package = tmp_path / "updated-modeler"
    shutil.copytree(TOOLING / "modelers/compact", package)
    manifest = load_yaml(package / "modeler.yaml")
    manifest["revision"] += 1
    write(package / "modeler.yaml", manifest)
    if fault == "remote":
        git(model.source, "remote", "add", "origin", "https://example.invalid/another/source.git")
    else:
        (model.source / ".git").rename(tmp_path / "source-git")
    forbid_validation(monkeypatch)
    runtime = DesignExplorerRuntime(TOOLING, source_root=model.source, modeler_root=package, model_directory=model.root)
    response = runtime.continuous_assurance_get("/api/design-explorer/continuous-assurance/system", "")
    if fault == "remote":
        assert response.status == 503, response.payload
        assert code in response.payload["error"]["message"]
    else:
        assert response.status == 200, response.payload
        assert response.payload["qualification"] is None
        assert response.payload["reported_validation"]["outcome"] == "pass"
        assert response.payload["validation"]["outcome"] == "incomplete"
        assert code in {item["code"] for item in response.payload["validation"]["diagnostics"]}


@pytest.mark.parametrize("fault", ["candidate", "records", "invalid-record", "record-association", "unfinished"])
def test_design_explorer_stale_browsing_does_not_accept_damaged_models(ready_model, monkeypatch, fault):
    from continuous_assurance_design_explorer.runtime import DesignExplorerRuntime, DesignExplorerRuntimeError
    from tests.integration.runtime.reader_support import forbid_validation
    model = ready_model
    finish_group(model, "state-and-subsystem")
    git(model.source, "checkout", "-qb", "inspect")
    runtime = DesignExplorerRuntime(TOOLING, source_root=model.source, model_directory=model.root)
    first = runtime.continuous_assurance_get("/api/design-explorer/continuous-assurance/system", "").payload
    assert first["snapshot_id"]
    if fault in {"candidate", "records"}:
        path = next((model.root / "model").rglob("*.md")) if fault == "candidate" else model.root / "construction/state-and-subsystem/handoff.md"
        path.write_text(path.read_text() + "\nChanged content.\n")
    elif fault == "invalid-record":
        (model.root / "validation.yaml").write_text("broken: receipt\n")
    else:
        state = load_yaml(model.root / "state.yaml")
        if fault == "record-association":
            state["attempt"]["checkpoint"]["resources"] = "f" * 64
        else:
            state["attempt"]["outcome"] = "running"
        write(model.root / "state.yaml", state)
    forbid_validation(monkeypatch)
    with pytest.raises(DesignExplorerRuntimeError):
        runtime.reload_model()
    active = runtime.continuous_assurance_get("/api/design-explorer/continuous-assurance/system", "").payload
    for key in ("snapshot_id", "qualification", "validation", "reading"):
        assert active[key] == first[key]
    assert active["reload"]["state"] == "failed"
    fresh = DesignExplorerRuntime(TOOLING, source_root=model.source, model_directory=model.root)
    assert fresh.continuous_assurance_get("/api/design-explorer/continuous-assurance/system", "").status == 503


def test_design_explorer_preserved_capture_rejects_changes_during_read(ready_model, monkeypatch):
    from continuous_assurance.corpus_runtime import lifecycle as reader
    from continuous_assurance_design_explorer.preserved import stale_warning
    from tests.integration.runtime.reader_support import forbid_validation
    model = ready_model
    finish_group(model, "state-and-subsystem")
    (model.source / "desk.py").write_text("Uncommitted source change\n")
    original = reader.qualify_recorded_graph
    def moving(*args, **kwargs):
        result = original(*args, **kwargs)
        path = model.root / "construction/state-and-subsystem/handoff.md"
        path.write_text(path.read_text() + "\nConcurrent record edit.\n")
        return result
    monkeypatch.setattr(reader, "qualify_recorded_graph", moving)
    forbid_validation(monkeypatch)
    with pytest.raises(InputError) as refused:
        read_workspace(WorkspaceSelection.load(model.source, tooling_root=TOOLING, model_directory=model.root), stale_warning=stale_warning)
    assert refused.value.code == "lifecycle.read-drift"



def test_replaced_model_link_requires_reassociation_before_model_reads(ready_model, tmp_path, monkeypatch):
    from continuous_assurance.repository_files import LocalFiles
    from continuous_assurance_design_explorer.runtime import DesignExplorerRuntime

    model = ready_model
    external = tmp_path / "external-model"
    model.root.rename(external)
    model.root.symlink_to(external, target_is_directory=True)
    def forbidden(*args, **kwargs):
        pytest.fail("A replaced model path must fail before reading model contents")
    with monkeypatch.context() as patch:
        patch.setattr(LocalFiles, "read", forbidden)
        runtime = DesignExplorerRuntime(TOOLING, source_root=model.source)
        assert runtime.workspace is None
        assert "Associate the intended directory explicitly" in runtime.workspace_payload()["configuration_error"]
    associate_model(model.source, external, tooling_root=TOOLING)
    assert DesignExplorerRuntime(TOOLING, source_root=model.source).workspace.model_root == external


def test_design_explorer_can_browse_when_private_authority_is_unavailable(ready_model, monkeypatch, request):
    from continuous_assurance.model_lifecycle import local_validation
    from continuous_assurance_design_explorer.runtime import DesignExplorerRuntime
    from tests.integration.runtime.reader_support import forbid_validation

    model = ready_model
    tool = finish_group(model, "state-and-subsystem")
    before = {p: p.read_bytes() for p in model.root.rglob("*") if p.is_file()}
    directory = local_validation._path(tool.workspace, "qualification", create=False).parent
    request.addfinalizer(lambda: directory.chmod(0o700))
    directory.chmod(0o755)
    forbid_validation(monkeypatch)
    runtime = DesignExplorerRuntime(TOOLING, source_root=model.source, model_directory=model.root)
    response = runtime.continuous_assurance_get("/api/design-explorer/continuous-assurance/system", "")
    assert response.status == 200, response.payload
    assert response.payload["snapshot_id"] and response.payload["reading"]
    assert response.payload["qualification"] is None and response.payload["reported_validation"]
    assert response.payload["validation"]["outcome"] == "incomplete"
    assert before == {p: p.read_bytes() for p in before}
