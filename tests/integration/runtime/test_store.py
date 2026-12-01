"""Qualify workspace loads and atomic reload with real compiler and policies.

Events control generation races and interrupted owners. This suite also checks
capture failures before a build exists; workspace tests own fixed bindings and
policy-failure preservation. Design Explorer tests own its HTTP adapter.
"""

from concurrent.futures import Future, ThreadPoolExecutor
from threading import Event

import pytest

from continuous_assurance.corpus_snapshots import build_corpus
from continuous_assurance.corpus_runtime.workspace import WorkspaceSelection
from continuous_assurance.corpus_runtime import SnapshotLoadError, SnapshotStore
from continuous_assurance.corpus_runtime import store as snapshot_module


from tests.integration.runtime.workspace_support import repository, compilation_inputs, validation_inputs, workspace_inputs

KEY = ()


def store_for(inputs, builder=build_corpus):
    return SnapshotStore(workspace=WorkspaceSelection.load(inputs.corpus, tooling_root=inputs.tooling), tooling_root=inputs.tooling, builder=builder)


def edit_diagram(inputs, value):
    (inputs.model_root / "diagram.mmd").write_text(value)


def test_candidate_preparation_specialization_preserves_shared_lifecycle(workspace_inputs):
    class SpecializedStore(SnapshotStore):
        attempts = 0

        def _build_candidate(self, source, key, on_stage):
            self.attempts += 1
            if self.attempts == 3:
                raise ValueError("Candidate admission failed")
            return super()._build_candidate(source, key, on_stage)

    inputs = workspace_inputs
    store = SpecializedStore(workspace=WorkspaceSelection.load(inputs.corpus, tooling_root=inputs.tooling),
                             tooling_root=inputs.tooling)
    first = store.load(*KEY)
    assert store.load(*KEY) is first and store.attempts == 1
    store.reload()
    second = store.load(*KEY)
    assert second.id != first.id and store.attempts == 2
    with pytest.raises(SnapshotLoadError, match="Candidate admission failed"):
        store.reload()
    assert store.load(*KEY) is second
    assert store.status()["reload"]["state"] == "failed"
    assert store.status()["failed_attempts"] == ()


def test_concurrent_requests_share_one_build_and_visible_stages(workspace_inputs):
    started, release = Event(), Event()
    calls = []

    def build(selection, **kwargs):
        calls.append(selection)
        kwargs["on_stage"]("validating")
        started.set()
        assert release.wait(10)
        return build_corpus(selection, **kwargs)

    store = store_for(workspace_inputs, build)
    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(store.load, *KEY)
        assert started.wait(10)
        second = executor.submit(store.load, *KEY)
        assert store.status()["selections"][KEY]["state"] == "validating"
        release.set()
        assert first.result(20) is second.result(20)
    assert len(calls) == 1
    assert store.status()["selections"][KEY]["state"] == "ready"


@pytest.mark.parametrize("failure", ["invalid-context", "missing-context"])
def test_failed_capture_retains_usable_workspace_and_snapshot(workspace_inputs, failure):
    inputs = workspace_inputs
    store = store_for(inputs)
    first = store.load(*KEY)
    original = store._current.source
    context = inputs.model_root / "model/corpus-context.yaml"
    if failure == "invalid-context":
        context.write_text("invalid: context\n")
    else:
        context.unlink()
    with pytest.raises(SnapshotLoadError):
        store.reload()
    assert store._current.source is original
    assert store.load(*KEY) is first
    assert store.snapshot(first.snapshot.id) is first.snapshot
    assert store.status()["reload"]["state"] == "failed"
    assert store.status()["reload"]["error"]
    assert store.status()["failed_attempts"] == ()


def test_later_reload_wins_and_older_failure_cannot_replace_its_status(workspace_inputs, monkeypatch):
    inputs = workspace_inputs
    store = store_for(inputs)
    store.load(*KEY)
    started, release = Event(), Event()
    original = WorkspaceSelection.refresh
    calls = []

    def discover(workspace):
        selected = original(workspace)
        calls.append(selected)
        if len(calls) == 1:
            started.set()
            assert release.wait(15)
        return selected

    monkeypatch.setattr(WorkspaceSelection, "refresh", discover)
    edit_diagram(inputs, "graph LR; B --> C\n")
    with ThreadPoolExecutor(max_workers=1) as executor:
        older = executor.submit(store.reload)
        assert started.wait(10)
        edit_diagram(inputs, "graph LR; C --> D\n")
        current = store.reload()
        release.set()
        with pytest.raises(SnapshotLoadError, match="superseded"):
            older.result(15)
    assert store._current.source is current
    assert store.load(*KEY).snapshot is not None
    assert store.status()["reload"] == {"state": "idle", "error": None}


def test_load_failure_is_visible_and_explicit_reload_allows_retry(workspace_inputs):
    calls = []

    def build(selection, **kwargs):
        calls.append(selection)
        if len(calls) == 1:
            raise RuntimeError("Evaluator unavailable")
        return build_corpus(selection, **kwargs)

    store = store_for(workspace_inputs, build)
    with pytest.raises(SnapshotLoadError, match="Evaluator unavailable"):
        store.load(*KEY)
    state = store.status()["selections"][KEY]
    assert state["state"] == "failed" and state["error"] == "Evaluator unavailable"
    with pytest.raises(SnapshotLoadError):
        store.load(*KEY)
    assert len(calls) == 1
    store.reload()
    assert store.load(*KEY).validation_result["outcome"] == "pass"


def observe_pending_wait(monkeypatch):
    waiting = Event()

    class ObservedFuture(Future):
        def result(self, timeout=None):
            waiting.set()
            return super().result(timeout)

    monkeypatch.setattr(snapshot_module, "Future", ObservedFuture)
    return waiting


def test_reload_waits_for_an_inflight_selection_before_checking_preservation(workspace_inputs, monkeypatch):
    inputs = workspace_inputs
    waiting = observe_pending_wait(monkeypatch)
    started, release = Event(), Event()
    calls = []

    def build(selection, **kwargs):
        result = build_corpus(selection, **kwargs)
        calls.append(result)
        if len(calls) == 1:
            started.set()
            assert release.wait(15)
        return result

    store = store_for(inputs, build)
    original = store._current.source
    with ThreadPoolExecutor(max_workers=2) as executor:
        loading = executor.submit(store.load, *KEY)
        assert started.wait(10)
        decision = inputs.model_root / "model/architecture/decision/queue-capacity.md"
        decision.write_text(decision.read_text().replace("\nadopted\n", "\ninvalid\n"))
        reloading = executor.submit(store.reload)
        try:
            assert waiting.wait(10)
            assert not reloading.done()
            assert store._current.source is original
        finally:
            release.set()
        first = loading.result(20)
        with pytest.raises(SnapshotLoadError, match="previously available Perspectives"):
            reloading.result(20)
    assert store.load(*KEY) is first
    assert store._current.source is original


@pytest.mark.parametrize("fault", [ValueError("bad workspace context"), KeyboardInterrupt(), MemoryError()])
def test_every_reload_exit_restores_status_and_preserves_the_active_generation(workspace_inputs, monkeypatch, fault):
    store = store_for(workspace_inputs)
    previous = store._current.source

    def discover(workspace):
        raise fault

    monkeypatch.setattr(WorkspaceSelection, "refresh", discover)
    expected = SnapshotLoadError if isinstance(fault, Exception) else type(fault)
    with pytest.raises(expected):
        store.reload()
    assert store._current.source is previous
    assert store.status()["reload"]["state"] == "failed"
    assert store.status()["reload"]["error"]


@pytest.mark.parametrize("interrupt", [KeyboardInterrupt, SystemExit])
def test_interrupted_owner_releases_waiters_without_caching_its_interrupt(workspace_inputs, monkeypatch, interrupt):
    waiting = observe_pending_wait(monkeypatch)
    started, release = Event(), Event()
    calls = []

    def build(selection, **kwargs):
        calls.append(selection)
        if len(calls) == 1:
            started.set()
            assert release.wait(10)
            raise interrupt()
        return build_corpus(selection, **kwargs)

    store = store_for(workspace_inputs, build)
    with ThreadPoolExecutor(max_workers=2) as executor:
        owner = executor.submit(store.load, *KEY)
        assert started.wait(10)
        waiter = executor.submit(store.load, *KEY)
        try:
            assert waiting.wait(10)
        finally:
            release.set()
        with pytest.raises(interrupt):
            owner.result(10)
        with pytest.raises(SnapshotLoadError, match=interrupt.__name__):
            waiter.result(10)
    assert KEY not in store.status()["selections"]
    assert store.load(*KEY).validation_result["outcome"] == "pass"
    assert len(calls) == 2
