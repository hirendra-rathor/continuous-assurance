"""Verify Design Explorer source observations from current bindings using real local Git.

Integration cases cover ancestry, offline schemas, dirty files and unavailable
history. Capture-retention cases substitute the observer and use the real reader.
"""

import json
from pathlib import Path
import shutil
import subprocess
from types import SimpleNamespace
from urllib import request

import pytest

from continuous_assurance_design_explorer.source_status import observe_source
from tools.schema_uris import schema_id
from test_snapshot_store import repository, compilation_inputs, validation_inputs, workspace_inputs


REPO_ROOT = Path(__file__).resolve().parents[3]


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()


def commit(root, text):
    (root / "source.txt").write_text(text)
    git(root, "add", "source.txt")
    git(root, "commit", "-m", text)
    return git(root, "rev-parse", "HEAD")


def basis(workspace, revision):
    path = workspace.model_root / "model/source.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    source = {"schema": schema_id("model-source"),
              "binding": {"repository": "repo:source", "scope": ".", "branch": "main", "target_commit": revision},
              "repository": [{"id": "repo:source", "name": "Source", "title": "Source"}]}
    path.write_text(json.dumps(source))
    return path


@pytest.fixture
def workspace(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    subprocess.run(["git", "init", "-b", "main", str(source)], check=True, capture_output=True)
    git(source, "config", "user.name", "Design Explorer Test")
    git(source, "config", "user.email", "test@example.invalid")
    workspace = SimpleNamespace(source_root=source, model_root=tmp_path / "payload", tooling_root=REPO_ROOT,
                                bound_repository="repo:source")
    basis(workspace, commit(source, "basis"))
    return workspace


def test_ten_commits_ahead_with_dirty_files_is_read_only(workspace, monkeypatch):
    monkeypatch.setattr(request, "urlopen", lambda *a, **k: pytest.fail("Schemas must resolve locally"))
    for index in range(10):
        commit(workspace.source_root, f"advance {index}")
    (workspace.source_root / "source.txt").write_text("local edit")
    before = git(workspace.source_root, "status", "--porcelain")
    result = observe_source(workspace)
    assert (result["state"], result["ahead"], result["behind"]) == ("ahead", 10, 0)
    assert result["working_tree"] == "modified" and result["branch"] == "main"
    assert result["basis_records"] == ["model/source.yaml"]
    assert git(workspace.source_root, "status", "--porcelain") == before


@pytest.mark.parametrize("fault", ["missing", "wrong-repository", "no-commit", "invalid-yaml", "invalid-schema", "linked-binding", "unknown-commit", "no-git"])
def test_unusable_binding_or_history_never_claims_a_distance(workspace, fault):
    path = workspace.model_root / "model/source.yaml"
    source = json.loads(path.read_text())
    if fault == "missing": path.unlink()
    elif fault == "invalid-yaml": path.write_text("[")
    elif fault == "linked-binding":
        target = path.rename(path.with_name("other.yaml"))
        path.symlink_to(target.name)
    elif fault == "no-git": shutil.rmtree(workspace.source_root / ".git")
    else:
        if fault == "wrong-repository": source["binding"]["repository"] = "repo:other"
        elif fault == "no-commit": del source["binding"]["target_commit"]
        elif fault == "invalid-schema": del source["binding"]["scope"]
        else: source["binding"]["target_commit"] = "f" * 40
        path.write_text(json.dumps(source))
    # Obsolete construction records cannot supply or override a source binding.
    legacy = workspace.model_root / "construction/architecture/basis-facts.json"
    legacy.parent.mkdir(parents=True)
    legacy.write_text('{"source_checks": {"source": "network schema regression"}}')
    result = observe_source(workspace)
    assert result["state"] == "unknown" and result["reason"]
    assert "ahead" not in result and "behind" not in result


@pytest.mark.parametrize("state", ["equal", "behind", "diverged"])
def test_ancestry_and_detached_head(workspace, state):
    source = workspace.source_root
    original = git(source, "rev-parse", "HEAD")
    if state != "equal": basis(workspace, commit(source, "later basis"))
    git(source, "checkout", "--detach", original)
    if state == "diverged": commit(source, "separate history")
    result = observe_source(workspace)
    assert result["state"] == state and result["working_tree"] == "clean"
    assert result["branch"] == "detached HEAD"


@pytest.mark.parametrize("equal", [True, False])
def test_shallow_history_can_establish_only_equality(workspace, tmp_path, equal):
    if not equal: commit(workspace.source_root, "later")
    clone = tmp_path / "shallow"
    subprocess.run(["git", "clone", "--depth", "1", workspace.source_root.as_uri(), str(clone)], check=True, capture_output=True)
    workspace.source_root = clone
    result = observe_source(workspace)
    if equal:
        assert (result["state"], result["ahead"], result["behind"]) == ("equal", 0, 0)
    else:
        assert result["state"] == "unknown" and "shallow" in result["reason"]


def test_inherited_git_configuration_cannot_hide_changes(workspace, tmp_path, monkeypatch):
    (workspace.source_root / "untracked.txt").write_text("changed")
    ignored = tmp_path / "ignore-all"
    ignored.write_text("*\n")
    monkeypatch.setenv("GIT_CONFIG_COUNT", "1")
    monkeypatch.setenv("GIT_CONFIG_KEY_0", "core.excludesFile")
    monkeypatch.setenv("GIT_CONFIG_VALUE_0", str(ignored))
    assert observe_source(workspace)["working_tree"] == "modified"


def test_source_status_refuses_a_configured_process_filter(workspace, tmp_path):
    import os

    root = workspace.source_root
    marker = tmp_path / "FILTER_RAN"
    (root / ".git/info/attributes").write_text("source.txt filter=marker\n")
    git(root, "config", "filter.marker.process", f"touch '{marker}'; cat")
    os.utime(root / "source.txt", (1, 1))
    result = observe_source(workspace)
    assert result["state"] == "unknown" and result["working_tree"] == "unknown"
    assert not marker.exists()


def test_model_output_is_counted_separately_from_source_cleanliness(workspace):
    from continuous_assurance.model_workspace.checkout import observe_checkout
    model = workspace.model_root
    (model / "note").write_text("model output")
    assert observe_checkout(workspace.source_root)["dirty"] is False
    assert observe_source(workspace)["working_tree"] == "clean"


def test_ignored_submodule_changes_are_visible(workspace, tmp_path):
    child = tmp_path / "child"
    child.mkdir()
    git(child, "init", "-b", "main")
    git(child, "config", "user.name", "Design Explorer Test")
    git(child, "config", "user.email", "test@example.invalid")
    commit(child, "child source")
    git(workspace.source_root, "-c", "protocol.file.allow=always", "submodule", "add", str(child), "vendor")
    git(workspace.source_root, "config", "-f", ".gitmodules", "submodule.vendor.ignore", "all")
    git(workspace.source_root, "add", ".")
    git(workspace.source_root, "commit", "-m", "vendor")
    (workspace.source_root / "vendor/source.txt").write_text("changed")
    assert observe_source(workspace)["working_tree"] == "modified"


def test_observation_failure_is_sanitized_and_logged(workspace, monkeypatch, caplog):
    from continuous_assurance_design_explorer import source_status
    def fail(*args): raise RuntimeError("observation root cause")
    monkeypatch.setattr(source_status, "validate_payload", fail)
    result = observe_source(workspace)
    assert result["state"] == "unknown" and "root cause" not in result["reason"]
    assert "observation root cause" in caplog.text
    assert caplog.records[-1].exc_info


@pytest.mark.parametrize("replacement", ["valid", "invalid"])
def test_observation_tracks_retained_capture_and_only_changes_on_reload(workspace_inputs, monkeypatch, replacement):
    from continuous_assurance_design_explorer import snapshots
    from continuous_assurance_design_explorer.runtime import DesignExplorerRuntime, DesignExplorerRuntimeError
    from continuous_assurance_design_explorer.features.continuous_assurance.api import SYSTEM_ROUTE

    observations = []

    def observe(workspace):
        observations.append(workspace.source_root)
        return {"observed_at": "2026-10-26T12:00:00Z", "state": "unknown", "working_tree": "clean",
                "basis_records": [], "reason": f"Observation {len(observations)}"}

    monkeypatch.setattr(snapshots, "observe_source", observe)
    inputs = workspace_inputs
    runtime = DesignExplorerRuntime(inputs.tooling, source_root=inputs.corpus)
    first = runtime.continuous_assurance_get(SYSTEM_ROUTE, "")
    assert first.status == 200
    assert first.payload["source_status"]["reason"] == "Observation 1"
    first.payload["source_status"]["reason"] = "caller mutation"
    assert runtime.continuous_assurance_get(SYSTEM_ROUTE, "").payload["source_status"]["reason"] == "Observation 1"
    assert len(observations) == 1
    if replacement == "invalid":
        document = inputs.model_root / "model/architecture/decision/queue-capacity.md"
        document.write_text("# Incomplete Facet\n")
        with pytest.raises(DesignExplorerRuntimeError, match="lifecycle.qualification-stale"):
            runtime.reload_model()
    else:
        runtime.reload_model()
    current = runtime.continuous_assurance_get(SYSTEM_ROUTE, "").payload
    assert len(observations) == 2
    assert current["source_status"]["reason"] == ("Observation 1" if replacement == "invalid" else "Observation 2")
    assert (current["build_id"] == first.payload["build_id"]) == (replacement == "invalid")
