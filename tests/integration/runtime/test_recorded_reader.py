"""Qualify current lifecycle admission, Git boundaries, and snapshot evidence.

Integration cases use real Git, capture, compilation, and snapshot qualification.
Prior validation uses real policies; reader execution forbids policy evaluation.
Producer lifecycle and runtime cache races remain in their owning suites.
"""

from copy import deepcopy
from hashlib import sha256
import json

import pytest
import yaml

from continuous_assurance.corpus_runtime import read_workspace
from continuous_assurance.corpus_runtime import reader
from continuous_assurance.corpus_runtime.workspace import WorkspaceSelection
from continuous_assurance.corpus_snapshots import CorpusBuildResult, validate_build_result
from continuous_assurance.corpus_snapshots import preparation
from continuous_assurance.corpus_sources import git as corpus_git
from continuous_assurance.model_workspace import source_revision
from continuous_assurance.graph_access import GraphAccess, GraphQuery
from continuous_assurance.repository_files import InputError
from tests.integration.runtime.reader_support import (
    repository, compilation_inputs, validation_inputs, recorded_workspace,
    git, commit, forbid_validation,
)


@pytest.mark.parametrize("recorded_workspace", ["local", "directory", "root"], indirect=True)
def test_loads_each_storage_form_once_without_validation(recorded_workspace, monkeypatch):
    workspace, health, report, external = recorded_workspace
    forbid_validation(monkeypatch)
    git_commands = []
    for module, attribute in ((corpus_git, "_run_git"), (source_revision, "run_git")):
        original_git = getattr(module, attribute)
        def observed_git(identity, root, *args, _original=original_git, **kwargs):
            git_commands.append(args[0])
            return _original(identity, root, *args, **kwargs)
        monkeypatch.setattr(module, attribute, observed_git)
    calls = {"load": 0, "compile": 0}
    for name, key in (("load_sources", "load"), ("compile_sources", "compile")):
        original = getattr(preparation, name)
        def counted(*args, _original=original, _key=key, **kwargs):
            calls[_key] += 1
            return _original(*args, **kwargs)
        monkeypatch.setattr(preparation, name, counted)
    before = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in workspace.model_root.rglob("*")
              if p.is_file() and ".git" not in p.parts}
    source_status = git(workspace.source_root, "status", "--porcelain")
    stages = []
    result = read_workspace(workspace, on_stage=stages.append)
    assert calls == {"load": 1, "compile": 1} and stages == ["loading", "compiling"]
    assert result.snapshot is not None and result.validation_result == report
    assert result.qualification["validation"] == health
    assert result.snapshot.qualification == result.qualification
    storage = result.qualification["preparation"]["model_storage"]
    if external is None:
        assert storage == {"kind": "local"}
    else:
        assert storage == {"kind": "external-git", "commit": git(external, "rev-parse", "HEAD"),
                           "path": workspace.model_root.relative_to(external).as_posix()}
        assert storage["commit"] != health["model_storage"]["base_commit"]
        assert storage["commit"] != health["source_revision"]["commit"]
    assert {"id": workspace.capture_id, "source": "local-files"} in result.snapshot.inputs["repositories"]
    assert not any("policies" in c.roles and c.source.repository == "repo:tooling"
                   for c in result.snapshot.content)
    assert before == {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in before}
    assert git(workspace.source_root, "status", "--porcelain") == source_status
    assert set(git_commands) <= {"rev-parse", "status", "ls-files", "check-attr", "ls-tree", "remote"}
    restored = CorpusBuildResult.from_payload(result.to_payload(), tooling_root=workspace.tooling_root)
    assert restored.to_payload() == result.to_payload()
    access = GraphAccess(restored.snapshot, tooling_root=workspace.tooling_root)
    assert access.query(GraphQuery(restored.snapshot.id, "select")).records
    detached = restored.qualification
    detached["validation"]["outcome"] = "fail"
    assert restored.qualification == result.qualification


@pytest.mark.parametrize("change,code", [
    ("unstaged", "corpus.source-dirty"), ("staged", "corpus.source-dirty"),
    ("untracked", "corpus.source-dirty"), ("deleted", "corpus.source-dirty"),
    ("commit", "corpus.source-revision-invalid"), ("tracked-model", "corpus.source-dirty"),
])
def test_rejects_source_changes(recorded_workspace, monkeypatch, change, code):
    workspace, _, _, _ = recorded_workspace
    source = workspace.source_root
    if change == "untracked":
        (source / "new.py").write_text("new\n")
    elif change == "deleted":
        (source / "source.py").unlink()
    elif change == "tracked-model":
        (source / ".assurance").mkdir()
        (source / ".assurance/unrelated").write_text("source checkout content")
        git(source, "add", "-f", ".assurance/unrelated")
    else:
        (source / "source.py").write_text("changed\n")
        if change == "staged":
            git(source, "add", "source.py")
        if change == "commit":
            commit(source)
    with pytest.raises(InputError) as error:
        read_workspace(workspace)
    assert error.value.code == code


@pytest.mark.parametrize("flag", ["assume-unchanged", "skip-worktree"])
def test_recorded_reader_rejects_hidden_source_edits(recorded_workspace, flag):
    workspace, _, _, _ = recorded_workspace
    git(workspace.source_root, "update-index", "--" + flag, "source.py")
    (workspace.source_root / "source.py").write_text("hidden edit\n")
    with pytest.raises(InputError) as refused:
        read_workspace(workspace)
    assert refused.value.code == "corpus.source-index-flags"


def test_recorded_reader_disables_configured_fsmonitor(recorded_workspace):
    workspace, _, _, _ = recorded_workspace
    root = workspace.source_root
    marker, hook = root / ".git/hook-called", root / ".git/stale-monitor"
    hook.write_text(f"#!/bin/sh\ntouch '{marker}'\nprintf 'stale-token\\0'\n")
    hook.chmod(0o755)
    git(root, "config", "core.fsmonitor", str(hook))
    git(root, "config", "core.untrackedCache", "true")
    assert read_workspace(workspace).snapshot
    assert not marker.exists()


@pytest.mark.parametrize("recorded_workspace", ["local", "root"], indirect=True)
def test_recorded_reader_never_executes_source_or_external_filters(recorded_workspace, tmp_path):
    import os

    workspace, _, _, external = recorded_workspace
    root = external or workspace.source_root
    target = "diagram.mmd" if external else "source.py"
    marker = tmp_path / "FILTER_RAN"
    (root / ".git/info/attributes").write_text(f"{target} filter=marker\n")
    git(root, "config", "filter.marker.clean", f"touch '{marker}'; cat")
    os.utime(root / target, (1, 1))
    with pytest.raises(InputError, match="filter transformations"):
        read_workspace(workspace)
    assert not marker.exists()


def test_preobserved_checkout_cannot_hide_a_later_deletion(recorded_workspace):
    from continuous_assurance.model_workspace.checkout import observe_checkout

    workspace, health, _, _ = recorded_workspace
    checkout = observe_checkout(workspace.source_root)
    (workspace.source_root / "source.py").unlink()
    with pytest.raises(InputError) as refused:
        source_revision.bind_source_revision(workspace.source_root, workspace.model_root,
                                             health["source_revision"], verify_fidelity=True, checkout=checkout)
    assert refused.value.code == "corpus.source-dirty"


@pytest.mark.parametrize("recorded_workspace", ["directory", "root"], indirect=True)
@pytest.mark.parametrize("change", ["unstaged", "staged", "untracked", "deleted", "ignored-model"])
def test_external_storage_requires_clean_committed_files(recorded_workspace, change):
    workspace, _, _, external = recorded_workspace
    path = workspace.model_root / "diagram.mmd"
    if change == "untracked":
        (external / "untracked.txt").write_text("change outside selected directory\n")
    elif change == "deleted":
        path.unlink()
    elif change == "ignored-model":
        (external / ".gitignore").write_text("ignored.md\n")
        commit(external)
        (workspace.model_root / "ignored.md").write_text("# Must be committed\n")
    else:
        path.write_text("graph LR; B --> C\n")
        if change == "staged":
            git(external, "add", "-A")
    with pytest.raises(InputError) as error:
        read_workspace(workspace)
    assert error.value.code == ("corpus.source-unavailable" if change == "ignored-model" else "corpus.source-changed")


def test_local_output_edits_remain_a_review_obligation_and_remote_tips_do_not_select(recorded_workspace, monkeypatch):
    workspace, health, report, _ = recorded_workspace
    # A remote-tracking ref may disagree with HEAD; readers never resolve it.
    git(workspace.source_root, "update-ref", "refs/remotes/origin/main", "HEAD~1")
    (workspace.source_root / "ignored.py").write_text("not committed evidence\n")
    (workspace.model_root / "diagram.mmd").write_text("graph LR; Edited --> Locally\n")
    forbid_validation(monkeypatch)
    result = read_workspace(workspace)
    assert result.snapshot and result.validation_result == report
    assert any(c.content == b"graph LR; Edited --> Locally\n" for c in result.snapshot.content)


@pytest.mark.parametrize("recorded_workspace", ["local", "root"], indirect=True)
def test_boundary_change_rejects_new_result_without_mutating_retained_snapshot(recorded_workspace, monkeypatch):
    workspace, _, _, external = recorded_workspace
    first = read_workspace(workspace)
    before = first.to_payload()
    from continuous_assurance.corpus_runtime import lifecycle
    original = lifecycle.qualify_recorded_graph
    def changed(*args, **kwargs):
        result = original(*args, **kwargs)
        if external is None:
            (workspace.source_root / "source.py").write_text("changed during preparation\n")
        else:
            commit(external)
        return result
    monkeypatch.setattr(lifecycle, "qualify_recorded_graph", changed)
    with pytest.raises(InputError):
        read_workspace(workspace)
    assert first.to_payload() == before
    assert GraphAccess(first.snapshot, tooling_root=workspace.tooling_root).query(GraphQuery(first.snapshot.id, "select")).records


@pytest.mark.parametrize("fault", ["dangling-link", "unreadable-directory"])
def test_payload_traversal_failures_are_coded_in_both_read_modes(recorded_workspace, monkeypatch, fault):
    from pathlib import Path
    import os

    workspace, _, _, _ = recorded_workspace
    if fault == "dangling-link":
        (workspace.model_root / "notes.md").symlink_to("removed-notes.md")
    else:
        blocked = workspace.model_root / "notes"
        blocked.mkdir()
        scan = os.scandir
        def denied(path):
            if (os.path.samestat(os.fstat(path), blocked.stat()) if isinstance(path, int) else Path(path) == blocked):
                raise PermissionError("unreadable notes directory")
            return scan(path)
        monkeypatch.setattr(os, "scandir", denied)
    with pytest.raises(InputError) as refused:
        read_workspace(workspace)
    assert refused.value.code == "corpus.source-unavailable"
    inspected = read_workspace(workspace, inspection=True)
    assert inspected.snapshot is None
    assert "corpus.source-unavailable" in {d["code"] for d in inspected.loading_diagnostics}


def test_exchange_qualifies_current_recorded_association(recorded_workspace):
    workspace, _, _, _ = recorded_workspace
    result = read_workspace(workspace)
    for hazard in ("source", "report", "metadata", "partial", "scope"):
        payload = result.to_payload()
        if hazard == "source":
            payload["qualification"]["validation"]["source_revision"]["commit"] = "f" * 40
            payload["snapshot"]["qualification"] = deepcopy(payload["qualification"])
        elif hazard == "report":
            payload["validation_result"]["execution"]["software_release"] = "other"
        elif hazard == "metadata":
            del payload["snapshot"]["qualification"]
        elif hazard == "partial":
            payload["compilation"] = "partial"
        else:
            payload["snapshot"]["availability"].pop()
        assert validate_build_result(payload, tooling_root=workspace.tooling_root), hazard
    payload = result.to_payload()
    payload["snapshot"]["build_id"] = payload["snapshot"]["id"]
    payload["validation_result"]["execution"]["software_release"] = "other"
    assert len(validate_build_result(payload, tooling_root=workspace.tooling_root)) >= 2
    assert validate_build_result({}, tooling_root=workspace.tooling_root)


def test_forged_passing_records_remain_author_reported(recorded_workspace, monkeypatch):
    from continuous_assurance.corpus_snapshots import build_corpus
    from continuous_assurance.model_lifecycle import LifecycleWorkspace
    from continuous_assurance.model_lifecycle.receipts import candidate_receipt

    workspace, _, _, _ = recorded_workspace
    target = next((workspace.model_root / "model").rglob("queue-capacity.md"))
    original = target.read_text()
    assert "### Disposition\n\nadopted\n" in original
    target.write_text(original.replace("### Disposition\n\nadopted\n", "### Disposition\n\nsuperseded\n"))
    fresh = build_corpus(workspace.capture(()), tooling_root=workspace.tooling_root)
    assert fresh.validation_result["outcome"] == "fail"
    assert "architecture.replacement-count-invalid" in {d["code"] for d in fresh.validation_result["diagnostics"]}
    model = LifecycleWorkspace.load(workspace.source_root, tooling=workspace.tooling_root,
                                   modeler_root=workspace.modeler_root, model_directory=workspace.model_root)
    digest = candidate_receipt(model)
    validation_path, state_path = model.root / "validation.yaml", model.root / "state.yaml"
    validation = json.loads(validation_path.read_text())
    for basis in (validation["basis"], validation["current_qualification"]["basis"]):
        basis["candidate"] = digest
    raw = json.dumps(validation).encode()
    validation_path.write_bytes(raw)
    state = json.loads(state_path.read_text())
    attempt = state["attempt"]
    for receipt in (attempt["completion"], state["phases"]["architecture"]["receipt"]):
        receipt["basis"]["candidate"] = digest
        receipt["validation_digest"] = sha256(raw).hexdigest()
    attempt["checkpoint"]["candidate"] = digest
    state_path.write_text(json.dumps(state))
    before = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in model.root.rglob("*") if p.is_file()}
    forbid_validation(monkeypatch)
    with pytest.raises(InputError) as refused:
        read_workspace(workspace)
    assert refused.value.code == "lifecycle.local-validation-unverified"
    result = read_workspace(workspace, author_reported=True)
    assert result.snapshot is not None and result.qualification is None
    assert result.reported_validation["outcome"] == "pass"
    assert result.validation_result["outcome"] == "incomplete"
    assert result.snapshot.qualification is None
    assert before == {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in before}


@pytest.mark.parametrize("fault", ["directory-mode", "missing-store-through-link"])
def test_unavailable_authority_preserves_author_reported_inspection(recorded_workspace, tmp_path, monkeypatch, request, fault):
    from continuous_assurance.model_lifecycle import LifecycleWorkspace, local_validation
    workspace, qualification, _, _ = recorded_workspace
    model = LifecycleWorkspace.load(workspace.source_root, tooling=workspace.tooling_root,
                                    modeler_root=workspace.modeler_root, model_directory=workspace.model_root)
    if fault == "directory-mode":
        directory = local_validation._path(model, "qualification", create=False).parent
        request.addfinalizer(lambda: directory.chmod(0o700))
        directory.chmod(0o755)
    else:
        target = tmp_path / "state-target"
        target.mkdir()
        link = tmp_path / "linked-state"
        link.symlink_to(target, target_is_directory=True)
        from tests.lifecycle_test_support import private_receipts
        private_receipts(monkeypatch, link)
    before = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in model.root.rglob("*") if p.is_file()}
    forbid_validation(monkeypatch)
    with pytest.raises(InputError) as refused:
        read_workspace(workspace)
    assert refused.value.code == "lifecycle.local-authority-unavailable"
    for options in ({"author_reported": True}, {"inspection": True}):
        result = read_workspace(workspace, **options)
        assert result.snapshot and result.qualification is None
        assert result.reported_validation == qualification
        assert result.validation_result["outcome"] == "incomplete"
        assert "lifecycle.local-authority-unavailable" in {d["code"] for d in result.validation_result["diagnostics"]}
    assert before == {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in before}
    if fault == "missing-store-through-link":
        assert list(target.iterdir()) == []
