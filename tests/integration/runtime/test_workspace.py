"""Qualify direct workspace capture through the shared snapshot lifecycle.

Real filesystem, compiler, and policies cover edits, links, identity pinning,
reload preservation, and read-only operation. Generation races are covered by the shared store suite.
"""

import pytest
import yaml

from continuous_assurance.corpus_runtime import SnapshotLoadError, SnapshotStore
from continuous_assurance.corpus_runtime.workspace import WorkspaceSelection
from continuous_assurance.model_workspace import associate_model
from continuous_assurance.repository_files import InputError
from tests.integration.runtime.workspace_support import repository, compilation_inputs, validation_inputs, workspace_inputs


def store_for(inputs, *, model_directory=None):
    workspace = WorkspaceSelection.load(inputs.corpus, tooling_root=inputs.tooling, model_directory=model_directory)
    return SnapshotStore(tooling_root=inputs.tooling, workspace=workspace, prepare_access=True)


@pytest.mark.parametrize("linked", [False, True])
def test_current_files_and_linked_payload_share_capture_and_reload(workspace_inputs, tmp_path, linked):
    inputs = workspace_inputs
    if linked:
        payload = tmp_path / "external-payload"
        (inputs.model_root).rename(payload)
        associate_model(inputs.corpus, payload, tooling_root=inputs.tooling)
        inputs.model_root = payload
    model_directory = payload if linked else None
    state = inputs.git("status", "--porcelain")
    store = store_for(inputs, model_directory=model_directory)
    first = store.load()
    assert first.validation_result["outcome"] == "pass", first.validation_result
    assert {"id": "repo:corpus", "source": "local-files"} in first.snapshot.inputs["repositories"]
    assert store.access(first.snapshot.id).selection_context == WorkspaceSelection.load(inputs.corpus, tooling_root=inputs.tooling, model_directory=model_directory).context
    assert inputs.git("status", "--porcelain") == state
    diagram = inputs.model_root / "diagram.mmd"
    diagram.write_text("graph LR; B --> C\n")
    assert store.load() is first
    store.reload()
    replacement = store.load()
    assert replacement.id != first.id
    assert store.snapshot(first.snapshot.id) is None
    assert any(item.content == diagram.read_bytes() for item in replacement.snapshot.content)


def test_failed_reload_keeps_usable_snapshot_and_separate_attempt(workspace_inputs):
    store = store_for(workspace_inputs)
    first = store.load()
    path = workspace_inputs.model_root / "model/architecture/decision/queue-capacity.md"
    path.write_text(path.read_text().replace("\nadopted\n", "\ninvalid\n"))
    with pytest.raises(SnapshotLoadError, match="previous snapshot remains active"):
        store.reload()
    assert store.load() is first
    assert store.snapshot(first.snapshot.id) is first.snapshot
    assert store.status()["reload"]["state"] == "failed" and store.status()["reload"]["error"]
    [(key, revision, attempt)] = store.status()["failed_attempts"]
    assert key == () and revision is None and attempt.id != first.id
    assert attempt.validation_result["outcome"] == "fail"
    assert attempt.validation_result["diagnostics"]
    attempt.validation_result["diagnostics"].clear()
    assert store.status()["failed_attempts"][0][2].validation_result["diagnostics"]


@pytest.mark.parametrize("change", ["binding", "identity", "modeler"])
def test_changed_binding_or_identity_requires_restart(workspace_inputs, tmp_path, change):
    inputs = workspace_inputs
    store = store_for(inputs)
    first = store.load()
    if change == "binding":
        (inputs.model_root).rename(tmp_path / "replacement")
        import shutil
        shutil.copytree(tmp_path / "replacement", inputs.model_root)
    elif change == "identity":
        path = inputs.model_root / "model/corpus-context.yaml"
        context = yaml.safe_load(path.read_text())
        context["corpus"] = "corpus:other"
        path.write_text(yaml.safe_dump(context))
    else:
        path = inputs.tooling / "modelers/compact/modeler.yaml"
        manifest = yaml.safe_load(path.read_text())
        manifest["revision"] = 2
        path.write_text(yaml.safe_dump(manifest))
    with pytest.raises(SnapshotLoadError) as rejected:
        store.reload()
    assert isinstance(rejected.value.__cause__, InputError)
    if change != "modeler":
        assert rejected.value.__cause__.code == "corpus.input-selection-invalid"
        assert "Reopen the workspace" in str(rejected.value)
    assert store.load() is first


def test_no_git_and_no_workspace_creation(workspace_inputs, tmp_path):
    import shutil
    inputs = workspace_inputs
    shutil.rmtree(inputs.corpus / ".git")
    assert store_for(inputs, model_directory=inputs.model_root).load().snapshot is not None
    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(ValueError, match="explicit model directory"):
        WorkspaceSelection.load(empty, tooling_root=inputs.tooling)
    assert list(empty.iterdir()) == []


@pytest.mark.parametrize("repositories", [[], ["repo:alpha", "repo:beta"]])
def test_capture_rejects_an_unbound_or_ambiguous_source(workspace_inputs, repositories):
    path = workspace_inputs.model_root / "model/corpus-context.yaml"
    context = yaml.safe_load(path.read_text())
    selected = next(item for item in context["modeled_system"] if item["id"] == context["system"])
    selected["repositories"] = repositories
    path.write_text(yaml.safe_dump(context))
    from continuous_assurance.repository_files import InputError
    with pytest.raises(InputError) as refused:
        store_for(workspace_inputs)
    assert refused.value.code == "lifecycle.invalid-metadata"


def test_lifecycle_binding_selects_one_of_several_repositories(workspace_inputs):
    inputs = workspace_inputs
    root = inputs.model_root
    path = root / "model/corpus-context.yaml"
    context = yaml.safe_load(path.read_text())
    source_path = root / "model/source.yaml"
    source = yaml.safe_load(source_path.read_text())
    source["repository"].append({"id": "repo:external", "name": "external", "title": "External evidence"})
    context["modeled_system"][0]["repositories"].append("repo:external")
    source_path.write_text(yaml.safe_dump(source))
    path.write_text(yaml.safe_dump(context))
    for name in ("reconciliation.md", "review.md", "maintenance.md"):
        (root / name).write_text("# Current workflow account\n")
    selected = WorkspaceSelection.load(inputs.corpus, tooling_root=inputs.tooling)
    assert selected.repository_ids == ("repo:corpus", "repo:external")
    assert selected.capture_id == "repo:corpus"
    assert [item.path for item in selected.capture(()).supporting] == ["diagram.mmd"]


@pytest.mark.parametrize("name", ["Construction", "Review", "Validation", "Review.md", "Maintenance.md", "Reconciliation.md"])
def test_case_insensitive_record_names_do_not_become_supporting_content(workspace_inputs, name):
    selected = WorkspaceSelection.load(workspace_inputs.corpus, tooling_root=workspace_inputs.tooling)
    root = selected.model_root
    if not (root / "MODEL").exists():
        pytest.skip("Requires a case-insensitive filesystem")
    member = root / name
    if member.exists():
        member.rename(root / "temporary-name")
        (root / "temporary-name").rename(member)
    if name.endswith(".md"):
        member.write_text("# Workflow record\n")
    else:
        member.mkdir(exist_ok=True)
        (member / "notes.md").write_text("# Workflow record\n")
    assert [item.path for item in selected.capture(()).supporting] == ["diagram.mmd"]


def test_case_insensitive_model_name_cannot_be_captured_as_support(workspace_inputs):
    from continuous_assurance.repository_files import InputError

    root = workspace_inputs.model_root
    if not (root / "MODEL").exists():
        pytest.skip("Requires a case-insensitive filesystem")
    (root / "model").rename(root / "temporary-name")
    (root / "temporary-name").rename(root / "Model")
    with pytest.raises(InputError) as refused:
        WorkspaceSelection.load(workspace_inputs.corpus, tooling_root=workspace_inputs.tooling)
    assert refused.value.code == "corpus.input-path-invalid"
