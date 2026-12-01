"""Qualify MCP status and graph inspection against current lifecycle evidence.

Integration cases use real Compact policies and disposable source/model fixtures.
Agent Tools owns workflow completion; these cases exercise its application consumers.
"""
import shutil

import pytest

from tools.schema_uris import schema_id
from tools.yaml_loader import load_yaml
from agent_tools.construction.context import TOOLING
from agent_tools.model_lifecycle.lifecycle import Lifecycle
from continuous_assurance.corpus_runtime import read_workspace
from continuous_assurance.corpus_runtime.workspace import WorkspaceSelection
from continuous_assurance.corpus_snapshots import validate_build_result
from continuous_assurance.repository_files import InputError
from continuous_assurance.model_workspace import associate_model
from continuous_assurance.model_lifecycle.workspace import GROUPS
from tests.lifecycle_test_support import write, git, finish_group
from tests.lifecycle_test_support import ready_model as ready_model


@pytest.mark.parametrize("scope", [".", {"areas": [{"responsibility": "Receive parcels", "paths": ["desk.py"]}]}])
def test_current_compact_evidence_admits_real_snapshot_without_retained_reports(ready_model, monkeypatch, scope):
    from continuous_assurance.model_workspace.checkout import observe_checkout
    from corpus_mcp.workspace import WorkspaceService

    model = ready_model
    git(model.source, "checkout", "--detach")
    path = model.root / "model/source.yaml"
    source = load_yaml(path)
    source["binding"]["scope"] = scope
    source["binding"].pop("branch")
    source["binding"].pop("target_commit")
    source["binding"]["construction_source"] = observe_checkout(model.source)
    write(path, source)
    tool = finish_group(model, "state-and-subsystem")
    git(model.source, "checkout", "main")
    # The latest completed group's qualification concerns conformance of the whole
    # supplied candidate, not a claim that other construction workflows have run.
    import continuous_assurance.integrity_engine.engine as engine
    monkeypatch.setattr(engine, "evaluate_source", lambda *a, **k: pytest.fail("Reader must not run OPA"))
    workspace = WorkspaceSelection.load(model.source, tooling_root=TOOLING)
    result = read_workspace(workspace)
    assert result.snapshot is not None
    assert result.qualification["method"] == "recorded-model-lifecycle"
    assert result.validation_result["execution"]["basis"] == "compact-model-lifecycle"
    for name in ("state", "validation"):
        assert load_yaml(model.root / f"{name}.yaml")["schema"] == schema_id(f"model-lifecycle-{name}")
    service = WorkspaceService(workspace)
    response = service.status()
    assert service.query({"snapshot_id": response["snapshot_id"], "operation": "select", "limit": 1})["records"]
    status = response["model_status"]
    assert status["relationship"] == "equal" and status["qualification"] == "locally-verified"
    assert "detached HEAD" in status["message"] and "branch main" in status["message"]
    assert validate_build_result(result.to_payload(), tooling_root=TOOLING) == []
    assert not (model.root / "validation").exists()
    before = result.to_payload()
    (model.root / "model/source-references.yaml").write_text((model.root / "model/source-references.yaml").read_text() + "\n# Changed\n")
    with pytest.raises(InputError):
        read_workspace(workspace)
    assert result.to_payload() == before


def test_open_attempt_and_live_currency_are_reported_with_readable_graph(ready_model):
    from corpus_mcp.workspace import WorkspaceService
    from agent_tools.model_lifecycle.lifecycle import Lifecycle
    model = ready_model
    finish_group(model, "state-and-subsystem")
    workspace = WorkspaceSelection.load(model.source, tooling_root=TOOLING)
    lifecycle = Lifecycle(model.source, exclusive=True)
    lifecycle.begin("architecture", producer={"id": "author"}, method={"id": "compact/architecture"})
    service = WorkspaceService(workspace)
    status = service.status()
    assert status["state"] == "ready", status
    info = status["model_status"]
    assert info["state"] == "incomplete" and info["phase"] == "architecture"
    assert info["completed_groups"] == ["state-and-subsystem"] and info["maintenance"] == "unavailable"
    assert info["qualification"] == "inspection-only" and "qualification" not in status
    assert service.query({"snapshot_id": status["snapshot_id"], "operation": "select", "limit": 1})["records"]
    git(model.source, "checkout", "-qb", "next")
    for index in range(4):
        git(model.source, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
            "commit", "--allow-empty", "-qm", f"Change {index}")
    source = service.describe()["model_status"]
    assert source["relationship"] == "ahead" and source["ahead"] == 4
    assert "4 additional commits" in source["message"] and "branch main" in source["message"] and "branch next" in source["message"]
    assert service.status()["snapshot_id"] == status["snapshot_id"]


@pytest.mark.parametrize("directory", ["non-git", "dirty", "local"])
def test_file_based_model_exposes_source_limits_to_graph_clients(ready_model, directory):
    from corpus_mcp.workspace import WorkspaceService
    from continuous_assurance.model_workspace.checkout import admit_source, observe_checkout

    model = ready_model
    if directory == "non-git":
        shutil.rmtree(model.source / ".git")
    elif directory == "dirty":
        (model.source / "desk.py").write_text("# Uncommitted changes\n")
    path = model.root / "model/source.yaml"
    source = load_yaml(path)
    source["binding"].pop("target_commit")
    source["binding"].pop("branch")
    source["binding"]["construction_source"] = admit_source(observe_checkout(model.source), accept_dirty=True)
    write(path, source)
    tool = Lifecycle(model.source, exclusive=True, model_directory=model.root)
    tool.begin(GROUPS[0], producer={"id": "author"}, method={"id": "compact/" + GROUPS[0]},
               local=directory == "local")
    service = WorkspaceService.open(model.source, tooling_root=TOOLING, model_directory=model.root)
    status = service.status()
    assert status["state"] == "ready"
    assert service.describe()["provenance"]["analyzed_source_revision"] is None
    info = status["model_status"]
    assert info["recorded_source"] == source["binding"]["construction_source"]
    assert info["maintenance"] == "unavailable" and info["qualification"] == "inspection-only"
    if directory == "non-git":
        assert "outside Git" in info["message"]
    else:
        assert info["recorded_source"]["commit"] == model.commit
    if directory == "local":
        assert "no verified source commit" in info["message"]
    if directory == "dirty":
        assert "uncommitted" in info["message"]
        git(model.source, "checkout", "--", "desk.py")
        later = service.status()["model_status"]
        assert not later["checkout"]["dirty"] and later["recorded_source"]["dirty_consent"]
        assert later["maintenance"] == "unavailable" and "uncommitted" in later["message"]
    assert service.query({"snapshot_id": status["snapshot_id"], "operation": "select", "limit": 1})["records"]


def test_missing_source_subdirectory_still_allows_model_inspection(ready_model):
    from corpus_mcp.workspace import WorkspaceService

    model = ready_model
    path = model.root / "model/source.yaml"
    source = load_yaml(path)
    source["binding"]["scope"] = "retired"
    write(path, source)
    path = model.root / "model/source-references.yaml"
    anchors = load_yaml(path)
    for anchor in anchors["source_reference"]:
        anchor["path"] = "retired/" + anchor["path"]
    write(path, anchors)
    with pytest.raises(InputError):
        Lifecycle(model.source)
    status = WorkspaceService.open(model.source, tooling_root=TOOLING).status()
    assert status["state"] == "ready" and status["model_status"]["qualification"] == "inspection-only"
    assert status["model_status"]["state"] == "unknown"
    assert not (model.source / "retired").exists()



def test_replaced_model_link_requires_reassociation_before_model_reads(ready_model, tmp_path, monkeypatch):
    from continuous_assurance.repository_files import LocalFiles
    from corpus_mcp.workspace import WorkspaceService

    model = ready_model
    external = tmp_path / "external-model"
    model.root.rename(external)
    model.root.symlink_to(external, target_is_directory=True)
    def forbidden(*args, **kwargs):
        pytest.fail("A replaced model path must fail before reading model contents")
    with monkeypatch.context() as patch:
        patch.setattr(LocalFiles, "read", forbidden)
        with pytest.raises(InputError) as refused:
            WorkspaceService.open(model.source, tooling_root=TOOLING)
        assert refused.value.code == "corpus.workspace-access-denied"
    associate_model(model.source, external, tooling_root=TOOLING)
    assert WorkspaceService.open(model.source, tooling_root=TOOLING).config.model_root == external
