"""Exercise runtime resource reuse, atomic publication, and handle retirement.

Controlled workspace/build inputs avoid compiler work. Store integration tests
own real validation and load races; these tests exercise query construction.
"""
from concurrent.futures import ThreadPoolExecutor
from threading import Event
import pytest
from continuous_assurance.corpus_runtime import SnapshotStore, SnapshotLoadError
from continuous_assurance.corpus_runtime import store as module
from tests.component.runtime.context_support import KEY, ControlledWorkspace, ControlledGraph, build_result


def configured(tmp_path, monkeypatch, *, prepare=False):
    monkeypatch.setattr(module, "GraphAccess", ControlledGraph)
    workspace = ControlledWorkspace()
    store = SnapshotStore(workspace=workspace, tooling_root=tmp_path,
        builder=lambda selection, **kwargs: build_result(selection.identity), prepare_access=prepare)
    store.load()
    workspace.replacement = ControlledWorkspace("second")
    return store


def test_access_is_retained_detached_and_retired_with_snapshot(tmp_path, monkeypatch):
    store = configured(tmp_path, monkeypatch)
    original = store.access("first")
    assert store.access("first") is original and store.has_snapshot()
    original.selection_context["modeler"]["revision"] = 99
    assert original.selection_context["modeler"]["revision"] == 1
    store.reload()
    assert store.access("first") is None
    assert store.access("second") is store.status()["selections"][KEY]["access"]
    assert original.graph.snapshot_id == "first"


def test_prepared_access_failure_preserves_active_handle_and_failed_evidence(tmp_path, monkeypatch):
    store = configured(tmp_path, monkeypatch, prepare=True)
    original = store.access("first")
    def fail(snapshot, **kwargs):
        raise ValueError("Index preparation failed")
    monkeypatch.setattr(module, "GraphAccess", fail)
    with pytest.raises(SnapshotLoadError, match="Index preparation failed"):
        store.reload()
    assert store.access("first") is original and store.access("second") is None
    assert store.status()["selections"][KEY]["access"] is original
    [(key, revision, result)] = store.status()["failed_attempts"]
    assert key == KEY and revision is None and result.id == "build-second"


@pytest.mark.parametrize("fails", [False, True])
def test_access_finishing_after_replacement_cannot_publish_or_fail_new_generation(tmp_path, monkeypatch, fails):
    store = configured(tmp_path, monkeypatch)
    entered, release = Event(), Event()
    def graph(snapshot, **kwargs):
        if snapshot.id == "first":
            entered.set()
            assert release.wait(5)
            if fails:
                raise ValueError("Retired index failed")
        return ControlledGraph(snapshot)
    monkeypatch.setattr(module, "GraphAccess", graph)
    with ThreadPoolExecutor(max_workers=1) as pool:
        pending = pool.submit(store.access, "first")
        assert entered.wait(2)
        try:
            assert store.status()["selections"][KEY]["access"] is None
            store.reload()
        finally:
            release.set()
        assert pending.result(2) is None
    assert store.access("second").graph.snapshot_id == "second"


@pytest.mark.parametrize("failed", [False, True])
def test_load_retries_once_after_generation_replacement(tmp_path, monkeypatch, failed):
    store = configured(tmp_path, monkeypatch)
    original_load = store._load
    calls = []
    def superseded(generation, key):
        result = original_load(generation, key)
        calls.append(result)
        # Replace after the load finishes, before its caller accepts the result.
        store.reload()
        if failed:
            raise SnapshotLoadError("Retired load failed")
        return result
    monkeypatch.setattr(store, "_load", superseded)
    # Reload uses _load too; its candidate preparation must remain unmodified.
    original_reload = store.reload
    def reload():
        monkeypatch.setattr(store, "_load", original_load)
        try:
            return original_reload()
        finally:
            monkeypatch.setattr(store, "_load", superseded)
    monkeypatch.setattr(store, "reload", reload)
    with pytest.raises(SnapshotLoadError, match="changed repeatedly"):
        store.load()
    assert len(calls) == 2


def test_capture_acquires_resource_metadata_and_status_from_one_generation(tmp_path, monkeypatch):
    store = configured(tmp_path, monkeypatch)
    store._current.metadata[KEY] = {"source": ["first"]}
    capture = store.load_capture(acquire=store.access)
    assert capture["result"].id == "build-first"
    assert capture["resource"].graph.snapshot_id == "first"
    assert capture["status"]["selections"][KEY]["result"] is capture["result"]
    capture["metadata"]["source"].append("caller edit")
    assert store.load_capture()["metadata"] == {"source": ["first"]}
    store.reload()
    assert capture["resource"].graph.snapshot_id == "first"
    assert capture["status"]["reload"] == {"state": "idle", "error": None}


@pytest.mark.parametrize("window", ["load", "resource", "same-snapshot-id"])
def test_capture_rejects_replacement_during_acquisition(tmp_path, monkeypatch, window):
    store = configured(tmp_path, monkeypatch)
    if window == "same-snapshot-id":
        store._current.source.replacement = ControlledWorkspace("first")
    if window == "load":
        original = store.load
        def load(*args):
            result = original(*args)
            store.reload()
            return result
        monkeypatch.setattr(store, "load", load)
        acquire = store.access
    else:
        def acquire(identity):
            resource = store.access(identity)
            store.reload()
            return resource
    assert store.load_capture(acquire=acquire) is None


@pytest.mark.parametrize("fails", [False, True])
def test_capture_acquisition_keeps_status_and_reload_responsive(tmp_path, monkeypatch, fails):
    store = configured(tmp_path, monkeypatch)
    entered, release = Event(), Event()
    def acquire(identity):
        entered.set()
        assert release.wait(5)
        if fails:
            raise RuntimeError("Retired resource failed")
        return object()
    with ThreadPoolExecutor(max_workers=2) as pool:
        pending = pool.submit(store.load_capture, acquire=acquire)
        assert entered.wait(2)
        try:
            assert pool.submit(store.status).result(2)["reload"]["state"] == "idle"
            pool.submit(store.reload).result(2)
        finally:
            release.set()
        assert pending.result(2) is None
    assert store.load_capture(acquire=store.access)["resource"].graph.snapshot_id == "second"


def test_active_capture_resource_failure_propagates_without_blocking_retry(tmp_path, monkeypatch):
    store = configured(tmp_path, monkeypatch)
    def fail(identity):
        raise ValueError("Active resource failed")
    with pytest.raises(ValueError, match="Active resource failed"):
        store.load_capture(acquire=fail)
    assert store.load_capture(acquire=store.access)["result"].id == "build-first"
