"""Qualify reader coordination with controlled constructors and page producers.

These units exercise real store/cache/handle state transitions with a substitute
runtime access constructor and without compiler or policy work. Existing snapshot
and reader integration tests own real Reload and prepared resource reuse.
"""

from collections import OrderedDict
from concurrent.futures import Future, ThreadPoolExecutor
from threading import Event, RLock
from types import SimpleNamespace

import pytest

from continuous_assurance.source_models import FileSelection
from continuous_assurance.graph_access import GraphAccessError
from continuous_assurance_design_explorer import snapshots
from continuous_assurance.corpus_runtime import store as core_store
from continuous_assurance_design_explorer.features.continuous_assurance import reading
from continuous_assurance_design_explorer.features.continuous_assurance.reading import CorpusReader
from continuous_assurance_design_explorer.features.continuous_assurance.reading_content import ContentHandle, ReadingContent


@pytest.fixture
def store(tmp_path, monkeypatch):
    monkeypatch.setattr(core_store.SnapshotStore, "_prepare_access", lambda self, snapshot, workspace, key: SimpleNamespace(
        graph=object()))
    owner = SimpleNamespace(source_root=tmp_path, model_root=tmp_path / ".assurance", modeler_root=tmp_path / "modeler",
                            context={"source_root": str(tmp_path), "model_root": str(tmp_path / ".assurance"),
                                     "corpus_id": "corpus:one", "system_id": "system:one",
                                     "modeler": {"id": "compact", "revision": 1}})
    owner.owner = owner
    value = snapshots.SnapshotStore(workspace=owner, tooling_root=tmp_path)
    owner.refresh = lambda: owner
    monkeypatch.setattr(value, "_capture_metadata", lambda _: None)
    owner.declares = lambda key: True
    monkeypatch.setattr(value, "_build_candidate", lambda *args: SimpleNamespace(
        snapshot=SimpleNamespace(id="replacement", availability=[]), qualification=None))
    value._current.results[()] = SimpleNamespace(snapshot=SimpleNamespace(id="capture", availability=[]), qualification=None)
    return value


def test_construction_does_not_block_status_and_is_shared(store, monkeypatch):
    entered, release = Event(), Event()
    built, calls = object(), []
    def construct(*args, **kwargs):
        calls.append(1)
        entered.set()
        assert release.wait(5)
        return built
    monkeypatch.setattr(snapshots, "CorpusReader", construct)
    with ThreadPoolExecutor(max_workers=4) as pool:
        first = pool.submit(store.reader, "capture")
        assert entered.wait(2)
        second = pool.submit(store.reader, "capture")
        try:
            assert pool.submit(store.status).result(2)["reload"]["state"] == "idle"
        finally:
            release.set()
        assert first.result(2) is second.result(2) is built
    assert calls == [1]


@pytest.mark.parametrize("fails", [False, True])
def test_retired_construction_cannot_publish_or_fail_the_new_generation(store, monkeypatch, fails):
    entered, release = Event(), Event()
    def construct(*args, **kwargs):
        entered.set()
        assert release.wait(5)
        if fails:
            raise RuntimeError("retired construction")
        return object()
    monkeypatch.setattr(snapshots, "CorpusReader", construct)
    with ThreadPoolExecutor(max_workers=2) as pool:
        pending = pool.submit(store.reader, "capture")
        assert entered.wait(2)
        try:
            pool.submit(store.reload).result(2)
        finally:
            release.set()
        assert pending.result(2) is None
    assert store.reader("capture") is None


@pytest.mark.parametrize("error,calls_expected", [(RuntimeError("failure"), 1), (KeyboardInterrupt(), 2)])
def test_constructor_failure_is_retained_but_interrupt_allows_retry(store, monkeypatch, error, calls_expected):
    calls = []
    def construct(*args, **kwargs):
        calls.append(1)
        raise error
    monkeypatch.setattr(snapshots, "CorpusReader", construct)
    for _ in range(2):
        with pytest.raises(type(error)):
            store.reader("capture")
    assert len(calls) == calls_expected


@pytest.fixture
def reader():
    value = object.__new__(CorpusReader)
    value._lock, value._pages, value._pending = RLock(), OrderedDict(), {}
    value._overview_lock, value._overview = RLock(), None
    value._perspective = lambda identity: {"items": [identity]}
    return value


def test_slow_diagram_does_not_block_cached_or_new_pages_and_is_deduplicated(reader):
    entered, release = Event(), Event()
    calls = []
    def diagram(identity):
        calls.append(identity)
        entered.set()
        assert release.wait(5)
        return {"diagram": {"source": identity, "diagnostics": []}}
    reader._diagram = diagram
    expected = reader.get("perspective", "cached")
    with ThreadPoolExecutor(max_workers=4) as pool:
        first = pool.submit(reader.get, "diagram", "slow")
        assert entered.wait(2)
        second = pool.submit(reader.get, "diagram", "slow")
        try:
            assert pool.submit(reader.get, "perspective", "cached").result(2) == expected
            assert pool.submit(reader.get, "perspective", "new").result(2) == {"items": ["new"]}
        finally:
            release.set()
        assert first.result(2) == second.result(2) == {"diagram": {"source": "slow", "diagnostics": []}}
    assert calls == ["slow"]


def test_page_eviction_uses_recency_and_responses_are_detached(reader):
    calls = []
    def page(identity):
        calls.append(identity)
        return {"items": [identity]}
    reader._perspective = page
    for identity in range(32):
        reader.get("perspective", identity)
    reader.get("perspective", 0)["items"].append("mutated")
    reader.get("perspective", 32)
    assert reader.get("perspective", 0) == {"items": [0]}
    assert calls.count(0) == 1
    reader.get("perspective", 1)
    assert calls.count(1) == 2


@pytest.mark.parametrize("error", [RuntimeError("failed composition"), KeyboardInterrupt()])
def test_failed_page_can_be_retried(reader, error):
    def fail(identity):
        raise error
    reader._diagram = fail
    with pytest.raises(type(error)):
        reader.get("diagram", "retry")
    reader._diagram = lambda identity: {"diagram": {"source": identity, "diagnostics": []}}
    assert reader.get("diagram", "retry") == {"diagram": {"source": "retry", "diagnostics": []}}


def test_incomplete_diagram_payload_releases_its_pending_request(reader):
    reader._diagram = lambda identity: {}
    with pytest.raises(KeyError, match="diagram"):
        reader.get("diagram", "retry")
    assert not reader._pending
    reader._diagram = lambda identity: {"diagram": {"source": identity, "diagnostics": []}}
    assert reader.get("diagram", "retry")["diagram"]["source"] == "retry"


@pytest.mark.parametrize("layer", ["store", "page"])
def test_interrupt_releases_a_waiting_request_with_an_ordinary_error(store, reader, monkeypatch, layer):
    entered, waiting, release = Event(), Event(), Event()
    class ObservedFuture(Future):
        def result(self, timeout=None):
            if not self.done():
                waiting.set()
            return super().result(timeout)
    def interrupted(*args, **kwargs):
        entered.set()
        assert release.wait(5)
        raise KeyboardInterrupt()
    if layer == "store":
        monkeypatch.setattr(core_store, "Future", ObservedFuture)
        monkeypatch.setattr(snapshots, "CorpusReader", interrupted)
        request = lambda: store.reader("capture")
        expected = snapshots.SnapshotLoadError
    else:
        monkeypatch.setattr(reading, "Future", ObservedFuture)
        reader._diagram = interrupted
        request = lambda: reader.get("diagram", "capture")
        expected = GraphAccessError
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(request)
        assert entered.wait(2)
        second = pool.submit(request)
        try:
            assert waiting.wait(2)
        finally:
            release.set()
        with pytest.raises(KeyboardInterrupt):
            first.result(2)
        with pytest.raises(expected, match="interrupted"):
            second.result(2)


def test_concurrent_handle_creation_retains_one_destination():
    content = ReadingContent(SimpleNamespace())
    target = ContentHandle("system:area", FileSelection("repo:corpus", "notes.md"))
    with ThreadPoolExecutor(max_workers=8) as pool:
        handles = list(pool.map(lambda _: content.handle(target), range(64)))
    assert len(set(handles)) == 1
    assert content.target(handles[0]) == target


def test_overview_shares_concurrent_composition_and_detaches_results(reader):
    entered, release = Event(), Event()
    calls = []
    def compose():
        calls.append(1)
        entered.set()
        assert release.wait(5)
        return [{"system": {"id": "system:one"}}]
    reader._build_overview = compose
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(reader.overview)
        assert entered.wait(2)
        second = pool.submit(reader.overview)
        release.set()
        a, b = first.result(2), second.result(2)
    a[0]["system"]["id"] = "mutated"
    assert b == reader.overview() == [{"system": {"id": "system:one"}}]
    assert calls == [1]


@pytest.mark.parametrize("error", [RuntimeError("failed navigation"), KeyboardInterrupt()])
def test_overview_failure_remains_retryable(reader, error):
    def fail():
        raise error
    reader._build_overview = fail
    with pytest.raises(type(error)):
        reader.overview()
    reader._build_overview = lambda: []
    assert reader.overview() == []
    reader._build_overview = fail
    assert reader.overview() == []  # An empty successful overview is cached too.


def test_reader_uses_the_fixed_workspace_context(store, monkeypatch):
    monkeypatch.setattr(snapshots, "CorpusReader", lambda *args, **kwargs: kwargs)
    reader = store.reader("capture")
    assert reader["workspace"]["system_id"] == "system:one"
    assert reader["workspace"]["modeler"] == {"id": "compact", "revision": 1}
    source, model, modeler = reader["content_roots"]
    assert str(source) == reader["workspace"]["source_root"]
    assert str(model) == reader["workspace"]["model_root"] and modeler == source / "modeler"
