"""Coordinate lazy corpus snapshots and atomic replacement in one process."""

from concurrent.futures import Future
from copy import deepcopy
from dataclasses import dataclass, field
from pathlib import Path
from threading import RLock

from continuous_assurance.corpus_snapshots import CorpusBuildResult, CorpusSnapshot, build_corpus
from continuous_assurance.graph_access import GraphAccess
from .workspace import WorkspaceSelection


class SnapshotLoadError(ValueError):
    """The requested load or reload could not produce a usable replacement."""


@dataclass
class _Generation:
    """One generation of a SnapshotStore's selection and derived caches.

    Load results, pending work, and snapshot resources belong to this selection source
    and are replaced together. Object identity distinguishes generations even
    when their sources resolve to the same captured content.
    """

    source: WorkspaceSelection
    builds: dict[tuple, CorpusBuildResult] = field(default_factory=dict)
    results: dict[tuple, CorpusBuildResult] = field(default_factory=dict)
    pending: dict[tuple, Future] = field(default_factory=dict)
    stages: dict[tuple, str] = field(default_factory=dict)
    errors: dict[tuple, str] = field(default_factory=dict)
    resources: dict[tuple[str, str], Future] = field(default_factory=dict)
    metadata: dict[tuple, object] = field(default_factory=dict)


def _available(result):
    return {item["perspective"] for item in (result.snapshot.availability if result.snapshot else ())
            if item["available"]}


class SnapshotStore:
    """Deduplicate loads and publish a selection with its replacement cache together.

    Candidate work runs outside the lock. A generation identity prevents older
    loads from entering the current cache. Reload waits for pending selections
    and preserves their available Perspectives. A request retries once after supersession.
    """

    def __init__(self, *, workspace: WorkspaceSelection | None, tooling_root: Path,
                 builder=build_corpus, prepare_access=False):
        self._lock = RLock()
        self._current = _Generation(workspace) if workspace is not None else None
        self._tooling_root = tooling_root
        self._builder = builder
        self._prepare_access_on_load = prepare_access
        self._reload_token = 0
        self._reload_state = "idle"
        self._reload_error = None
        self._failed_attempts = ()

    def status(self):
        with self._lock:
            return self._status()

    def _status(self):
        """Compose status while the caller holds the generation lock."""
        current = self._current
        return {
            "reload": {"state": self._reload_state, "error": self._reload_error},
            "failed_attempts": self._failed_attempts,
            "selections": {} if current is None else {
                key: {"state": stage, "error": current.errors.get(key),
                      "result": current.results.get(key), "access": self._retained_access(current, key)}
                for key, stage in current.stages.items()
            },
        }

    @staticmethod
    def _retained_access(generation, key):
        result = generation.results.get(key)
        if result is None or result.snapshot is None:
            return None
        resource = generation.resources.get((result.snapshot.id, "graph-access"))
        return (resource.result() if resource is not None and resource.done()
                and resource.exception() is None else None)

    def _prepare_access(self, snapshot, source, key):
        graph = GraphAccess(snapshot, tooling_root=self._tooling_root)
        return source.bind(snapshot, graph, key)

    def _capture_metadata(self, owner):
        """Applications may observe supplemental context once per capture."""
        return None

    def _build_candidate(self, source, key, on_stage):
        """Prepare one candidate while the store owns caching and replacement.

        Applications may specialize preparation, for example by calling the
        recorded lifecycle reader with the workspace selection itself.
        """
        selection = source.capture(key)
        result = self._builder(selection, tooling_root=self._tooling_root, on_stage=on_stage)
        source.verify(selection, result)
        return result

    def load_capture(self, *requested, acquire=None):
        """Acquire a build, supplemental resource, metadata, and status together.

        The optional callback acquires an application resource by snapshot ID
        outside the lock. A missing resource or replacement during acquisition
        returns None, so a caller can retry instead of publishing a partial page.
        """
        result = self.load(*requested)
        with self._lock:
            generation = self._current
            if generation is None:
                return None
            selected = next((key for key, retained in generation.results.items() if retained is result), None)
            if selected is None:
                return None
        resource = None
        if acquire is not None and result.snapshot is not None:
            try:
                resource = acquire(result.snapshot.id)
            except Exception:
                with self._lock:
                    if self._current is not generation:
                        return None
                raise
            if resource is None:
                return None
        with self._lock:
            if self._current is not generation:
                return None
            return {"result": result, "metadata": deepcopy(generation.metadata.get(selected)),
                    "status": self._status(), "resource": resource}

    def _failure_message(self, error, operation):
        """Applications may code and log failures before the store retains them."""
        return str(error) or f"Snapshot {operation} stopped with {type(error).__name__}."

    def has_snapshot(self, *requested):
        """Read readiness without composing selection or validation reports."""
        with self._lock:
            if self._current is None or not self._current.results:
                return False
            try:
                key = self._current.source.key(requested)
            except ValueError:
                return False
            result = self._current.results.get(key)
            return result is not None and result.snapshot is not None

    def _load(self, generation, key):
        with self._lock:
            if key in generation.results:
                return generation.results[key]
            if key in generation.errors:
                raise SnapshotLoadError(generation.errors[key])
            pending = generation.pending.get(key)
            owner = pending is None
            if owner:
                pending = Future()
                generation.pending[key] = pending
                generation.stages[key] = "loading"
        if not owner:
            return pending.result()

        def stage(value):
            with self._lock:
                generation.stages[key] = value

        try:
            metadata = self._capture_metadata(generation.source.owner)
            result = self._build_candidate(generation.source, key, stage)
            with self._lock:
                # Keep qualified evidence even when preparing its query index
                # fails. Only results with all required resources enter results.
                generation.builds[key] = result
                generation.metadata[key] = metadata
            access = (self._prepare_access(result.snapshot, generation.source, key)
                      if self._prepare_access_on_load and result.snapshot is not None else None)
        except BaseException as exc:
            interrupted = not isinstance(exc, Exception)
            message = self._failure_message(exc, "loading")
            failure = SnapshotLoadError(message)
            if not interrupted:
                failure.__cause__ = exc
            with self._lock:
                generation.pending.pop(key, None)
                if interrupted:
                    # The owner receives its interrupt. Waiters receive an
                    # ordinary request failure, and a new request may retry.
                    generation.stages.pop(key, None)
                else:
                    generation.stages[key] = "failed"
                    generation.errors[key] = message
                pending.set_exception(failure)
            if interrupted:
                raise
            raise failure from exc
        with self._lock:
            generation.results[key] = result
            if access is not None:
                resource = Future()
                resource.set_result(access)
                generation.resources[(result.snapshot.id, "graph-access")] = resource
            generation.pending.pop(key, None)
            # The build result is ready for inspection, even without a usable
            # Perspective. Consumers check snapshot presence for query readiness.
            generation.stages[key] = "ready"
            pending.set_result(result)
        return result

    def load(self, *requested):
        selected_key = None
        for _ in range(2):
            with self._lock:
                generation = self._current
            if generation is None:
                raise SnapshotLoadError("Select a prepared model workspace first.")
            try:
                key = generation.source.key(requested)
                if selected_key is not None and key != selected_key:
                    raise SnapshotLoadError("The selected workspace changed during loading; reopen the workspace.")
                selected_key = key
                requested = key
                result = self._load(generation, key)
            except SnapshotLoadError:
                with self._lock:
                    if self._current is not generation:
                        continue
                raise
            except ValueError as exc:
                raise SnapshotLoadError(self._failure_message(exc, "loading")) from exc
            with self._lock:
                if self._current is generation:
                    return result
        raise SnapshotLoadError(
            "The workspace selection changed repeatedly while loading. Retry the selection."
        )

    def snapshot(self, identity: str) -> CorpusSnapshot | None:
        with self._lock:
            if self._current is None:
                return None
            return next((result.snapshot for result in self._current.results.values()
                         if result.snapshot is not None and result.snapshot.id == identity), None)

    def resource(self, identity, kind, factory):
        """Share a snapshot resource; retire it with its owning generation."""
        with self._lock:
            generation = self._current
            if generation is None:
                return None
            captured = next(((key, result.snapshot) for key, result in generation.results.items()
                             if result.snapshot is not None and result.snapshot.id == identity), None)
            if captured is None:
                return None
            key, snapshot = captured
            resource_key = (identity, kind)
            pending = generation.resources.get(resource_key)
            owner = pending is None
            if owner:
                pending = Future()
                generation.resources[resource_key] = pending
        if owner:
            try:
                reader = factory(snapshot, generation.source.owner, key)
            except BaseException as exc:
                with self._lock:
                    if isinstance(exc, Exception):
                        # A failed constructor is retried in a new generation,
                        # not by each poll of the status page.
                        pending.set_exception(exc)
                    else:
                        generation.resources.pop(resource_key, None)
                        pending.set_exception(SnapshotLoadError("Snapshot resource construction was interrupted; retry the request."))
                if not isinstance(exc, Exception):
                    raise
            else:
                pending.set_result(reader)
        try:
            reader = pending.result()
        except Exception:
            with self._lock:
                if self._current is not generation:
                    return None
            raise
        with self._lock:
            return reader if self._current is generation else None

    def access(self, identity):
        """Acquire query access and its selection context from one generation."""
        return self.resource(identity, "graph-access",
                             lambda snapshot, owner, key: self._prepare_access(
                                 snapshot, owner, key))

    def reload(self):
        with self._lock:
            previous = self._current
            if previous is None:
                raise SnapshotLoadError("Select a prepared model workspace before reloading.")
            self._reload_token += 1
            token = self._reload_token
            self._reload_state, self._reload_error = "loading", None
            self._failed_attempts = ()
        failure = "Corpus reload did not complete."
        candidate = None
        try:
            source = previous.source.refresh()
            candidate = _Generation(source)
            while True:
                with self._lock:
                    if token != self._reload_token or self._current is not previous:
                        raise SnapshotLoadError("A newer workspace selection or reload superseded this reload.")
                    retained = {key for key in previous.results.keys() | previous.pending.keys()
                                if candidate.source.declares(key)}
                    pending = [previous.pending[key] for key in retained if key in previous.pending]
                    missing = retained - set(candidate.results)
                    if not missing and not pending:
                        self._current = candidate
                        self._reload_state, self._reload_error = "idle", None
                        return candidate.source.owner
                if pending:
                    # Never wait under the store lock: the owning loads need it
                    # to publish their evidence. A failed old load has no usable
                    # scope to preserve; the new generation can retry it lazily.
                    for future in pending:
                        try:
                            future.result()
                        except SnapshotLoadError:
                            pass
                    continue
                for key in sorted(missing):
                    replacement = self._load(candidate, key)
                    if previous.results[key].qualification is not None and replacement.qualification is None:
                        raise SnapshotLoadError("Reload lacks locally verified qualification. The previous snapshot remains active.")
                    lost = _available(previous.results[key]) - _available(replacement)
                    if lost:
                        raise SnapshotLoadError(
                            "Reload would make previously available Perspectives unavailable: "
                            + ", ".join(sorted(lost)) + ". The previous snapshot remains active."
                        )
        except BaseException as exc:
            failure = self._failure_message(exc, "reload")
            if not isinstance(exc, Exception):
                raise
            raise SnapshotLoadError(failure) from exc
        finally:
            with self._lock:
                if token == self._reload_token and self._current is previous:
                    self._reload_state = "failed"
                    self._reload_error = failure
                    # Only this latest failed generation is retained. The active
                    # snapshots and their evidence remain in the previous one.
                    self._failed_attempts = tuple(
                        (key, candidate.source.revision, result)
                        for key, result in sorted(candidate.builds.items())
                    ) if candidate is not None else ()
