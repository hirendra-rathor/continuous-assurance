"""Component tests for registered MCP opens and connection-owned captures.

The tests use the real private registry and filesystem. Only model compilation
and its retained graph service are substituted. The stdio suite covers both.
"""

import asyncio
import json
import os
import threading
from types import SimpleNamespace
from uuid import uuid4

import pytest

from continuous_assurance.graph_access import GraphAccessError
from continuous_assurance.model_workspace.registry import ca_home
from corpus_mcp import sessions
from tests.lifecycle_test_support import git, register_fixture


def context():
    return SimpleNamespace(request_context=SimpleNamespace(lifespan_context=object()))


def remove_binding(source):
    registry = ca_home() / "config.json"
    entries = json.loads(registry.read_text())
    del entries["clones"][str(source / ".git")]
    registry.write_text(json.dumps(entries))


@pytest.fixture
def manager(tmp_path, monkeypatch):
    captured = []
    def capture(source, model, **options):
        captured.append((source, model, options))
        return SimpleNamespace(source=source, model=model)
    def service(capture):
        identity = str(uuid4())
        return SimpleNamespace(_handle=SimpleNamespace(graph=SimpleNamespace(snapshot_id=identity)),
                               status=lambda: {"snapshot_id": identity})
    monkeypatch.setattr(sessions, "capture_selected", capture)
    monkeypatch.setattr(sessions.WorkspaceService, "from_capture", service)
    return sessions.WorkspaceSessions(tmp_path), captured


def test_registered_models_are_selectable_across_projects_and_handles_belong_to_the_connection(manager, tmp_path):
    manager, captures = manager
    first, second = tmp_path / "first", tmp_path / "second"
    personal = register_fixture(first)
    external = register_fixture(second, tmp_path / "external")
    ctx = context()

    async def exercise():
        one = await manager.open(ctx, str(first))
        two = await manager.open(ctx, str(second))
        snapshot = two["status"]["snapshot_id"]
        assert [item[:2] for item in captures] == [(first, personal), (second, external)]
        assert await manager.select(ctx, snapshot_id=snapshot)
        with pytest.raises(GraphAccessError) as other:
            await manager.select(context(), snapshot_id=snapshot)
        assert other.value.code == "snapshot-mismatch"
        assert await manager.close(ctx, two["workspace_id"]) == {"workspace_id": two["workspace_id"], "closed": True}
        with pytest.raises(GraphAccessError) as closed:
            await manager.select(ctx, snapshot_id=snapshot)
        assert closed.value.code == "snapshot-mismatch"
        assert await manager.select(ctx, workspace_id=one["workspace_id"])

    asyncio.run(exercise())


@pytest.mark.parametrize("change", ["remove", "reassociate", "replace-model", "replace-source"])
def test_changed_binding_retires_only_its_capture(manager, tmp_path, change):
    manager, _ = manager
    first, second = tmp_path / "first", tmp_path / "second"
    model = register_fixture(first)
    register_fixture(second)
    ctx = context()

    async def exercise():
        old = await manager.open(ctx, str(first))
        other = await manager.open(ctx, str(second))
        if change == "remove":
            remove_binding(first)
        elif change == "reassociate":
            register_fixture(first, tmp_path / "new-model")
        else:
            directory = model if change == "replace-model" else first
            directory.rename(directory.with_name("original-directory"))
            directory.mkdir()
        with pytest.raises(GraphAccessError) as stale:
            await manager.select(ctx, snapshot_id=old["status"]["snapshot_id"])
        assert stale.value.code == "snapshot-mismatch"
        assert old["workspace_id"] not in manager.connection(ctx).captures
        assert await manager.select(ctx, workspace_id=other["workspace_id"])

    asyncio.run(exercise())


def test_unassociated_sources_return_one_actionable_error(manager, tmp_path):
    manager, captured = manager
    existing, other = tmp_path / "directory", tmp_path / "unregistered"
    existing.mkdir()
    other.mkdir()
    git(other, "init", "-q")
    register_fixture(tmp_path / "registered")
    errors = []
    for source in (existing, other, tmp_path / "registered" / ".git", tmp_path / "absent"):
        with pytest.raises(GraphAccessError) as denied:
            asyncio.run(manager.open(context(), str(source)))
        assert denied.value.code == "scope-unavailable"
        errors.append(str(denied.value))
    assert len(set(errors)) == 1
    assert "corpus.workspace-unassociated" in errors[0] and "ca associate-model" in errors[0]
    assert str(tmp_path) not in errors[0] and not captured



@pytest.mark.parametrize("failure, code, recovery", [
    ("layout", "corpus.workspace-layout-unsupported", "core.worktree"),
    ("ambiguous", "corpus.workspace-ambiguous", "duplicate association"),
])
def test_registration_rejections_preserve_specific_recovery(manager, tmp_path, failure, code, recovery):
    manager, captures = manager
    source = tmp_path / "source"
    if failure == "layout":
        git(tmp_path, "init", "-q", "--separate-git-dir", str(tmp_path / "metadata"), str(source))
        git(source, "config", "--local", "core.worktree", str(source))
    register_fixture(source)
    if failure == "layout":
        git(source, "config", "--local", "--unset", "core.worktree")
    if failure == "ambiguous":
        path = ca_home() / "config.json"
        data = json.loads(path.read_text())
        key = str(source / ".git")
        data["clones"][key + "/"] = {**data["clones"][key], "clone_id": "duplicate"}
        path.write_text(json.dumps(data))
    with pytest.raises(GraphAccessError) as error:
        asyncio.run(manager.open(context(), str(source)))
    assert error.value.code == "scope-unavailable"
    assert code in str(error.value) and recovery in str(error.value)
    assert not captures

def test_registry_failure_does_not_expose_other_clone_paths(manager, tmp_path, monkeypatch):
    manager, captured = manager
    profile = tmp_path / "private-profile"
    profile.mkdir()
    for name in ("HOME", "USERPROFILE"):
        monkeypatch.setenv(name, str(profile))
    source = tmp_path / "source"
    register_fixture(source)
    registry = ca_home() / "config.json"
    secret = "/private/unrelated-client-repository/.git"
    registry.write_text(json.dumps({"clones": {secret: {}}}))
    with pytest.raises(GraphAccessError) as error:
        asyncio.run(manager.open(context(), str(source)))
    assert error.value.code == "scope-unavailable"
    assert "corpus.workspace-registry-invalid" in str(error.value)
    assert "~/.continuous-assurance/config.json" in str(error.value)
    assert secret not in str(error.value) and str(ca_home()) not in str(error.value)
    assert "CA CLI" in str(error.value) and not captured


@pytest.mark.parametrize("change", ["revoke", "close-connection"])
def test_pending_capture_allows_reads_and_rechecks_before_registration(manager, tmp_path, monkeypatch, change):
    manager, _ = manager
    first, second = tmp_path / "first", tmp_path / "second"
    for source in (first, second):
        register_fixture(source)
    ctx = context()
    release = threading.Event()
    async def exercise():
        one = await manager.open(ctx, str(first))
        entered = asyncio.Event()
        capture = sessions.capture_selected
        def pending(*args, **kwargs):
            sessions.anyio.from_thread.run_sync(entered.set)
            assert release.wait(10), "test did not release capture"
            return capture(*args, **kwargs)
        monkeypatch.setattr(sessions, "capture_selected", pending)
        opening = asyncio.create_task(manager.open(ctx, str(second)))
        try:
            await asyncio.wait_for(entered.wait(), 3)
            assert await asyncio.wait_for(manager.select(ctx, workspace_id=one["workspace_id"]), 3)
            if change == "revoke":
                remove_binding(second)
            else:
                manager.disconnect(ctx.request_context.lifespan_context)
        finally:
            release.set()
        with pytest.raises(GraphAccessError, match="workspace-access-revoked"):
            await opening
        assert not manager.connection(ctx).opening
    asyncio.run(exercise())


@pytest.mark.parametrize("cancel", [False, True])
def test_sixteenth_capture_reserves_capacity_until_its_worker_finishes(manager, tmp_path, monkeypatch, cancel):
    manager, captured = manager
    register_fixture(tmp_path)
    ctx = context()
    release = threading.Event()

    async def exercise():
        for _ in range(15):
            await manager.open(ctx, str(tmp_path))
        entered = asyncio.Event()
        real_capture = sessions.capture_selected

        def pending(*args, **kwargs):
            sessions.anyio.from_thread.run_sync(entered.set)
            assert release.wait(10)
            return real_capture(*args, **kwargs)

        monkeypatch.setattr(sessions, "capture_selected", pending)
        opening = asyncio.create_task(manager.open(ctx, str(tmp_path)))
        try:
            await asyncio.wait_for(entered.wait(), 3)
            if cancel:
                opening.cancel()
                await asyncio.sleep(0)
            with pytest.raises(GraphAccessError, match="workspace-limit"):
                await manager.open(ctx, str(tmp_path))
            assert len(captured) == 15
        finally:
            release.set()
        if cancel:
            with pytest.raises(asyncio.CancelledError):
                await opening
        else:
            await manager.close(ctx, (await opening)["workspace_id"])
        assert not manager.connection(ctx).opening
        await manager.open(ctx, str(tmp_path))

    asyncio.run(exercise())


def test_capture_error_hides_os_path_and_releases_capacity(manager, tmp_path, monkeypatch):
    manager, _ = manager
    register_fixture(tmp_path)
    ctx = context()

    def unavailable(*args, **kwargs):
        raise PermissionError("private-path-from-storage")

    monkeypatch.setattr(sessions, "capture_selected", unavailable)
    with pytest.raises(GraphAccessError, match="workspace-invalid") as error:
        asyncio.run(manager.open(ctx, str(tmp_path)))
    assert "private-path-from-storage" not in str(error.value)
    assert not manager.connection(ctx).opening


@pytest.mark.parametrize("failure", [TypeError("capture fixture"), GraphAccessError("invalid-argument", "capture fixture")])
def test_capture_failures_preserve_type_or_mapping_without_exception_groups(manager, tmp_path, monkeypatch, failure):
    manager, _ = manager
    register_fixture(tmp_path)
    ctx = context()

    def unavailable(*args, **kwargs):
        raise failure

    monkeypatch.setattr(sessions, "capture_selected", unavailable)
    with pytest.raises(type(failure)) as caught:
        asyncio.run(manager.open(ctx, str(tmp_path)))
    if isinstance(failure, GraphAccessError):
        assert caught.value.code == "scope-unavailable"
        assert "invalid-argument" in str(caught.value)
        assert "capture fixture" not in str(caught.value)
    else:
        assert caught.value is failure
    assert not manager.connection(ctx).opening
    assert not manager.connection(ctx).captures


def test_source_argument_requires_an_absolute_path(manager):
    manager, captured = manager
    with pytest.raises(GraphAccessError, match="workspace-path-invalid"):
        asyncio.run(manager.open(context(), "relative"))
    assert not captured


@pytest.mark.skipif(os.name != "nt", reason="Exercises the Windows MCP path syntax")
@pytest.mark.parametrize("path", [r"\\server\share", r"\\?\C:\project", "C:relative"])
def test_windows_workspace_arguments_require_a_local_absolute_drive(manager, path):
    manager, captured = manager
    with pytest.raises(GraphAccessError, match="workspace-path-invalid"):
        asyncio.run(manager.open(context(), path))
    assert not captured
