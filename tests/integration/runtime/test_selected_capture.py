"""Shared workspace capture validates explicit selections with real compiler inputs.

Recorded lifecycle evidence is produced by the integration fixture. Capture must
reuse local provenance only at its verified location, without running Git or
policy evaluation, and must enforce operator roots.
"""

import shutil
import pytest
import yaml

from continuous_assurance.corpus_runtime.selected import capture_selected
from continuous_assurance.corpus_snapshots import CorpusBuildResult, validate_build_result, validate_snapshot
from continuous_assurance.repository_files import InputError
from tests.integration.runtime.reader_support import (
    repository, compilation_inputs, validation_inputs, recorded_workspace, forbid_validation, commit,
)


@pytest.mark.parametrize("recorded_workspace", ["directory"], indirect=True)
@pytest.mark.parametrize("source_state", ["recorded", "advanced"])
@pytest.mark.parametrize("relocated", [False, True])
def test_selected_model_without_assurance_binding_retains_capture(recorded_workspace, tmp_path, monkeypatch, source_state, relocated):
    workspace, health, report, _ = recorded_workspace
    if source_state == "advanced":
        (workspace.source_root / "source.py").write_text("print('new source revision')\n")
        assert commit(workspace.source_root) != health["source_revision"]["commit"]
    model = workspace.model_root
    if relocated:
        model = tmp_path / "selected-model"
        workspace.model_root.rename(model)
    from tests.lifecycle_test_support import register_fixture
    register_fixture(workspace.source_root, model)
    model_bytes = {p.relative_to(model): p.read_bytes() for p in model.rglob("*") if p.is_file()}
    from continuous_assurance import repository_git
    def forbidden(*args, **kwargs):
        pytest.fail("Bounded capture must not launch Git")
    monkeypatch.setattr(repository_git, "run_git", forbidden)
    forbid_validation(monkeypatch)
    captured = capture_selected(workspace.source_root, model,
        authorized_roots=[workspace.source_root, model], tooling_root=workspace.tooling_root)
    assert captured.result.snapshot is not None
    if relocated:
        assert captured.result.qualification is None
        assert captured.result.reported_validation == health
        assert captured.result.validation_result["outcome"] == "incomplete"
        warning, = captured.result.loading_diagnostics
        assert warning["code"] == "lifecycle.local-validation-unverified"
        assert captured.result.snapshot.qualification is None
        assert validate_snapshot(captured.result.snapshot.to_payload(), tooling_root=workspace.tooling_root) == []
    else:
        assert captured.result.qualification is not None, captured.result.loading_diagnostics
        assert captured.result.qualification["method"] == "recorded-model-lifecycle"
        assert captured.result.qualification["validation"] == health
        assert captured.result.validation_result == report
        warning, = captured.result.qualification["preparation"]["diagnostics"]
        assert warning["code"] == "corpus.checkout-unverified"
        assert captured.result.snapshot.qualification == captured.result.qualification
        assert not captured.result.loading_diagnostics
        payload = captured.result.to_payload()
        assert validate_build_result(payload, tooling_root=workspace.tooling_root) == []
        assert validate_snapshot(payload["snapshot"], tooling_root=workspace.tooling_root) == []
        assert CorpusBuildResult.from_payload(payload, tooling_root=workspace.tooling_root).to_payload() == payload
    assert warning["severity"] == "warning" and warning["owner"] == "corpus"
    assert warning["pointer"] == ""
    assert {p.relative_to(model): p.read_bytes() for p in model.rglob("*") if p.is_file()} == model_bytes
    assert captured.describe()["checkout_verified"] is False
    assert captured.workspace.model_root == model
    before = captured.result.snapshot.to_payload()
    shutil.rmtree(model)
    assert captured.result.snapshot.to_payload() == before


def test_model_permission_and_repository_association_are_tool_checks(recorded_workspace, tmp_path):
    workspace = recorded_workspace[0]
    model = tmp_path / "selected-model"
    workspace.model_root.rename(model)
    from tests.lifecycle_test_support import register_fixture
    register_fixture(workspace.source_root, model)
    with pytest.raises(InputError):
        capture_selected(workspace.source_root, model, authorized_roots=[workspace.source_root], tooling_root=workspace.tooling_root)
    path = model / "model/source.yaml"
    context = yaml.safe_load(path.read_text())
    context["repository"][0]["url"] = "https://example.com/expected.git"
    path.write_text(yaml.safe_dump(context))
    with (workspace.source_root / ".git/config").open("a") as stream:
        stream.write('\n[remote "origin"]\nurl = https://example.com/different.git\n')
    with pytest.raises(InputError) as error:
        capture_selected(workspace.source_root, model, authorized_roots=[workspace.source_root, model], tooling_root=workspace.tooling_root)
    assert error.value.code == "corpus.workspace-repository-mismatch"


def test_repository_identity_change_during_capture_is_rejected(recorded_workspace, monkeypatch):
    from continuous_assurance.corpus_runtime import selected
    workspace = recorded_workspace[0]
    original = selected.read_workspace
    def changed(*args, **kwargs):
        result = original(*args, **kwargs)
        with (workspace.source_root / ".git/config").open("a") as stream:
            stream.write("\n# changed during capture\n")
        return result
    monkeypatch.setattr(selected, "read_workspace", changed)
    with pytest.raises(InputError) as error:
        capture_selected(workspace.source_root, workspace.model_root,
                         authorized_roots=[workspace.source_root, workspace.model_root], tooling_root=workspace.tooling_root)
    assert error.value.code == "corpus.workspace-source-changed"


def test_trusted_tooling_directory_does_not_grant_workspace_access(recorded_workspace):
    workspace = recorded_workspace[0]
    with pytest.raises(InputError) as error:
        capture_selected(workspace.tooling_root, workspace.model_root,
                         authorized_roots=[workspace.model_root], tooling_root=workspace.tooling_root)
    assert error.value.code == "corpus.workspace-access-denied"


@pytest.mark.parametrize("metadata", ["bare-boolean", "malformed", "stale-worktree", "outside-root"])
def test_optional_git_metadata_preserves_model_readability(recorded_workspace, tmp_path, metadata):
    workspace = recorded_workspace[0]
    context_path = workspace.model_root / "model/source.yaml"
    context = yaml.safe_load(context_path.read_text())
    context["repository"][0]["url"] = "https://example.com/project.git"
    context_path.write_text(yaml.safe_dump(context))
    git = workspace.source_root / ".git"
    if metadata == "bare-boolean":
        with (git / "config").open("a") as stream:
            stream.write('\n[http]\nsslVerify\n[remote "origin"]\nurl = https://example.com/project.git\n')
    elif metadata == "malformed":
        (git / "config").write_text("[unterminated")
    else:
        outside = tmp_path / "external-git"
        git.rename(outside)
        target = tmp_path / "missing-git" if metadata == "stale-worktree" else outside
        git.write_text("gitdir: " + str(target))
    if metadata in {"stale-worktree", "outside-root"}:
        with pytest.raises(InputError) as denied:
            capture_selected(workspace.source_root, workspace.model_root,
                             authorized_roots=[workspace.source_root, workspace.model_root], tooling_root=workspace.tooling_root)
        assert denied.value.code == "corpus.workspace-access-denied"
        return
    captured = capture_selected(workspace.source_root, workspace.model_root,
                                authorized_roots=[workspace.source_root, workspace.model_root], tooling_root=workspace.tooling_root)
    assert captured.result.snapshot is not None
    assert captured.association == ("repository-identity" if metadata == "bare-boolean" else "unverified")
    assert captured.describe()["checkout_verified"] is False


@pytest.mark.parametrize("consumer", ["runtime", "validation", "lifecycle"])
def test_ordinary_consumers_require_explicit_external_model_selection(recorded_workspace, tmp_path, monkeypatch, consumer):
    from continuous_assurance.corpus_runtime.workspace import WorkspaceSelection, validation_binding
    from continuous_assurance.model_lifecycle.workspace import LifecycleWorkspace
    from continuous_assurance.repository_files import LocalFiles

    workspace = recorded_workspace[0]
    external = tmp_path / "untrusted-selection"
    workspace.model_root.rename(external)
    workspace.model_root.symlink_to(external, target_is_directory=True)
    def forbidden(*args, **kwargs):
        pytest.fail("A repository link must not authorize reading model contents")
    with monkeypatch.context() as patch:
        patch.setattr(LocalFiles, "read", forbidden)
        operations = {
            "runtime": lambda: WorkspaceSelection.load(workspace.source_root, tooling_root=workspace.tooling_root),
            "validation": lambda: validation_binding(workspace.source_root),
            "lifecycle": lambda: LifecycleWorkspace.load(workspace.source_root, tooling=workspace.tooling_root),
        }
        with pytest.raises(InputError) as error:
            operations[consumer]()
        assert error.value.code == "corpus.workspace-access-denied"
    from tests.lifecycle_test_support import register_fixture
    register_fixture(workspace.source_root, external)
    selected = WorkspaceSelection.load(workspace.source_root, tooling_root=workspace.tooling_root, model_directory=external)
    assert selected.model_root == external
    assert validation_binding(workspace.source_root, model_directory=external)[0] == external


@pytest.mark.parametrize("recorded_workspace", ["directory"], indirect=True)
def test_bounded_capture_reuses_provenance_across_directory_spelling_aliases(recorded_workspace, monkeypatch):
    workspace, qualification, _, _ = recorded_workspace
    source = workspace.source_root.with_name(workspace.source_root.name.upper())
    model = workspace.model_root.with_name(workspace.model_root.name.upper())
    if not all(alias.exists() and alias.samefile(original) for alias, original in (
            (source, workspace.source_root), (model, workspace.model_root))):
        pytest.skip("Filesystem does not alias case spellings")
    from continuous_assurance import repository_git
    def forbidden(*args, **kwargs):
        pytest.fail("Bounded capture must not launch Git")
    monkeypatch.setattr(repository_git, "run_git", forbidden)
    forbid_validation(monkeypatch)
    capture = capture_selected(source, model, authorized_roots=[source, model], tooling_root=workspace.tooling_root)
    assert capture.result.snapshot is not None
    assert capture.result.qualification is not None, capture.result.loading_diagnostics
    assert capture.result.qualification["validation"] == qualification
