"""Exercise private lifecycle provenance through real files at component scope.

These cases check receipt integrity, workspace binding, and protected storage;
producer and policy behavior belong to the lifecycle integration suites.
"""
import json
from types import SimpleNamespace
import os

import pytest

from continuous_assurance.model_lifecycle.local_validation import (
    locally_validated, remember_validation, require_local_validation,
)
from continuous_assurance.repository_files import InputError


@pytest.fixture
def private_workspace(tmp_path, monkeypatch):
    source, model, state = (tmp_path / name for name in ("source", "model", "state"))
    source.mkdir()
    model.mkdir()
    for name in ("HOME", "USERPROFILE"):
        monkeypatch.setenv(name, str(state))
    return SimpleNamespace(source=source, root=model), state


def test_missing_receipt_reads_do_not_create_state(private_workspace):
    workspace, state = private_workspace
    assert not locally_validated(workspace, "qualification", {"pass": True})
    with pytest.raises(InputError) as refused:
        require_local_validation(workspace, "qualification", {"pass": True})
    assert refused.value.code == "lifecycle.local-validation-unverified"
    assert not state.exists()


def test_receipts_bind_values_purpose_and_directory_identity(private_workspace):
    workspace, state = private_workspace
    value = {"candidate": "checked", "resources": "checked"}
    remember_validation(workspace, "qualification", value)
    assert locally_validated(workspace, "qualification", value)
    assert not locally_validated(workspace, "baseline", value)
    assert not locally_validated(workspace, "qualification", {**value, "candidate": "forged"})
    path = next(state.rglob("*.receipt"))
    if os.name != "nt":
        assert path.stat().st_mode & 0o777 == 0o600
        assert path.parent.stat().st_mode & 0o777 == 0o700
    before = path.stat().st_mtime_ns
    assert locally_validated(workspace, "qualification", value)
    assert path.stat().st_mtime_ns == before
    workspace.root.rename(workspace.root.with_name("original"))
    workspace.root.mkdir()
    assert not locally_validated(workspace, "qualification", value)


def test_clone_receipts_identify_the_authorized_worktree_and_model(private_workspace, tmp_path):
    from continuous_assurance.model_workspace.registry import selected
    from tests.lifecycle_test_support import git, register_fixture

    workspace, profile = private_workspace
    register_fixture(workspace.source, workspace.root)
    git(workspace.source, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.org",
        "commit", "--allow-empty", "-qm", "Source")
    feature = tmp_path / "feature"
    git(workspace.source, "worktree", "add", "--detach", "-q", str(feature))
    workspace.selected = selected(workspace.source)
    other = SimpleNamespace(source=feature, root=workspace.root, selected=selected(feature))
    assert other.selected.clone_id == workspace.selected.clone_id
    remember_validation(workspace, "model-check", "checked")
    location = profile / ".continuous-assurance/state/validation" / workspace.selected.clone_id
    record = json.loads(next(location.glob("model-check-*.receipt")).read_bytes())
    assert (record["source_worktree"], record["model_directory"]) == (str(workspace.source), str(workspace.root))
    assert not locally_validated(other, "model-check", "checked")
    remember_validation(other, "model-check", "checked")
    assert len(list(location.glob("model-check-*.receipt"))) == 2


@pytest.mark.parametrize("fault", ["directory-mode", "receipt-mode", "symlink", "foreign-owner", "inside-model"])
def test_unsafe_store_cannot_supply_or_receive_authority(private_workspace, monkeypatch, fault):
    workspace, state = private_workspace
    if os.name == "nt" and fault in {"directory-mode", "receipt-mode", "foreign-owner"}:
        pytest.skip("POSIX ownership and permissions")
    value = {"candidate": "checked"}
    remember_validation(workspace, "qualification", value)
    path = next(state.rglob("*.receipt"))
    if fault == "directory-mode":
        path.parent.chmod(0o777)
    elif fault == "receipt-mode":
        path.chmod(0o644)
    elif fault == "symlink":
        target = path.with_suffix(".original")
        path.rename(target)
        path.symlink_to(target)
    elif fault == "foreign-owner":
        monkeypatch.setattr(os, "getuid", lambda: path.stat().st_uid + 1)
    else:
        monkeypatch.setenv("USERPROFILE" if os.name == "nt" else "HOME", str(workspace.root / "state"))
    for operation in (locally_validated, remember_validation):
        with pytest.raises(InputError) as refused:
            operation(workspace, "qualification", value)
        assert refused.value.code == "lifecycle.local-authority-unavailable"


@pytest.mark.parametrize("name,alias", [("Model", "MODEL"), ("Café", "Cafe\u0301")])
def test_receipts_accept_existing_spelling_aliases_without_directory_listing(private_workspace, monkeypatch, name, alias):
    workspace, _ = private_workspace
    original = workspace.root.with_name(name)
    workspace.root.rename(original)
    workspace.root = original
    alternate = original.with_name(alias)
    if not alternate.exists() or not alternate.samefile(original):
        pytest.skip("Filesystem does not alias these case or Unicode spellings")
    value = {"checked": True}
    remember_validation(workspace, "qualification", value)
    workspace.root = alternate
    def forbidden(*args, **kwargs):
        pytest.fail("Receipt identity must not enumerate ancestor directories")
    monkeypatch.setattr(os, "scandir", forbidden)
    assert locally_validated(workspace, "qualification", value)
    moved = original.with_name("moved-model")
    original.rename(moved)
    workspace.root = moved
    assert not locally_validated(workspace, "qualification", value)


@pytest.mark.skipif(os.name != "nt", reason="Requires a native Windows operator store")
def test_windows_default_store_and_explicit_override(private_workspace, monkeypatch):
    import _winapi
    workspace, override = private_workspace
    local = override.with_name("LocalAppData")
    monkeypatch.setenv("USERPROFILE", str(local))
    monkeypatch.setenv("LOCALAPPDATA", str(local))
    assert not locally_validated(workspace, "qualification", "checked")
    assert not local.exists()
    for purpose in ("model-check", "qualification", "baseline"):
        assert not locally_validated(workspace, purpose, "checked")
        remember_validation(workspace, purpose, "checked")
        assert locally_validated(workspace, purpose, "checked")
        assert not locally_validated(workspace, purpose, "other")
    receipts = (local / ".continuous-assurance/state/validation").glob("*.receipt")
    assert len(list(receipts)) == 3
    assert not list(workspace.root.iterdir())
    monkeypatch.setenv("USERPROFILE", str(override))
    assert not locally_validated(workspace, "qualification", "checked")
    assert not override.exists()
    _winapi.CreateJunction(str(workspace.source), str(override))
    with pytest.raises(InputError) as denied:
        remember_validation(workspace, "qualification", "checked")
    assert denied.value.code == "lifecycle.local-authority-unavailable"
    assert not list(workspace.source.iterdir())
