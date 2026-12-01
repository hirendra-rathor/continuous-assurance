"""Read one source checkout's selected model for this Design Explorer process."""

from http import HTTPStatus
import logging
from pathlib import Path

from continuous_assurance.runtime_resources import runtime_root
from continuous_assurance.repository_files import InputError
from continuous_assurance_design_explorer.config import DesignExplorerConfigError
from continuous_assurance.corpus_runtime.workspace import WorkspaceSelection
from continuous_assurance_design_explorer.features.continuous_assurance.api import SYSTEM_ROUTE, RESPONSE_SCHEMAS, HttpResult, HttpResponses
from continuous_assurance_design_explorer.corpus import build_evidence, snapshot_payload
from continuous_assurance_design_explorer.snapshots import SnapshotStore, SnapshotLoadError
from continuous_assurance_design_explorer.features.continuous_assurance.reading import READING_ROUTES
from continuous_assurance_design_explorer.features.continuous_assurance.connected import CONNECTED_ROUTES
from continuous_assurance_design_explorer.features.continuous_assurance.system_map import MAP_ROUTE
from continuous_assurance.graph_access import GraphAccessError
from continuous_assurance_design_explorer.http_queries import InvalidQuery, query_parameters

LOGGER = logging.getLogger(__name__)
CONTINUOUS_ASSURANCE_ROUTES = frozenset({SYSTEM_ROUTE, MAP_ROUTE, *READING_ROUTES, *CONNECTED_ROUTES})


class DesignExplorerRuntimeError(ValueError):
    """The fixed workspace or its refresh is unavailable."""


class DesignExplorerRuntime:
    """Own one fixed workspace and its shared snapshot lifecycle."""

    def __init__(self, application_root=None, *, source_root=None, modeler_root=None, model_directory=None):
        self.application_root = Path(application_root or runtime_root()).resolve()
        self.source_root = Path(source_root or Path.cwd()).expanduser().resolve()
        self.content_roots = (self.source_root,)
        if model_directory is not None:
            self.content_roots += (Path(model_directory).expanduser().resolve(),)
        self.modeler_root = Path(modeler_root).expanduser().resolve() if modeler_root else None
        self.responses = HttpResponses(self.application_root)
        self.workspace = None
        self._configuration_error = None
        try:
            self.workspace = WorkspaceSelection.load(self.source_root, tooling_root=self.application_root,
                                                      modeler_root=self.modeler_root, require_modeler_revision=False, model_directory=model_directory)
            self.source_root = self.workspace.source_root
            self.modeler_root = self.workspace.modeler_root
            self.content_roots = (self.workspace.source_root, self.workspace.model_root)
        except (OSError, ValueError, RuntimeError) as exc:
            if isinstance(exc, InputError) and exc.code.startswith("corpus.modeler-"):
                raise DesignExplorerConfigError(str(exc)) from exc
            self._configuration_error = f"{exc.code}: {exc}" if isinstance(exc, InputError) else str(exc)
        self.snapshots = SnapshotStore(tooling_root=self.application_root,
                                       workspace=self.workspace)

    def workspace_payload(self):
        status = self.snapshots.status()
        return {"source_root": str(self.source_root),
                **(self.workspace.context if self.workspace else {}),
                "configuration_error": self._configuration_error,
                "reload": status["reload"]}

    def reload_model(self):
        if self.workspace is None:
            raise DesignExplorerRuntimeError(self._configuration_error or "Create or associate a model and restart Design Explorer.")
        try:
            self.snapshots.reload()
        except SnapshotLoadError as exc:
            raise DesignExplorerRuntimeError(str(exc)) from exc
        return self.workspace_payload()

    def continuous_assurance_get(self, path: str, raw_query: str) -> HttpResult:
        try:
            result = self._continuous_assurance_get(path, raw_query)
        except Exception:
            LOGGER.exception("Corpus reader request failed")
            result = self.responses.error(HTTPStatus.INTERNAL_SERVER_ERROR, "invalid-response",
                                "The corpus reader could not produce a valid response.")
        kind = "continuous-assurance-api-error"
        if result.status == HTTPStatus.OK:
            supplied_kind = result.payload.get("kind") if isinstance(result.payload, dict) else None
            kind = supplied_kind if isinstance(supplied_kind, str) and supplied_kind in (
                "continuous-assurance-reading", "continuous-assurance-map",
            ) else "continuous-assurance-snapshot-status"
        return self.responses.validate_response(RESPONSE_SCHEMAS[kind], result)

    def _continuous_assurance_get(self, path: str, raw_query: str) -> HttpResult:
        if path not in CONTINUOUS_ASSURANCE_ROUTES:
            return self.responses.not_found()
        try:
            params = query_parameters(raw_query)
            self.responses.validate_query(path, params)
        except InvalidQuery as exc:
            return self.responses.error(HTTPStatus.BAD_REQUEST, "invalid-request", str(exc))
        if path == SYSTEM_ROUTE:
            if self.workspace is None:
                return self.responses.error(HTTPStatus.SERVICE_UNAVAILABLE, "snapshot-unavailable",
                                            self._configuration_error or "Create or associate a model and restart Design Explorer.")
            try:
                capture = self.snapshots.load_capture(acquire=self._capture_navigation)
            except SnapshotLoadError as exc:
                return self.responses.error(HTTPStatus.SERVICE_UNAVAILABLE, "snapshot-load-failed", str(exc))
            if capture is None:
                return self._retired_snapshot()
            result = capture["result"]
            payload = snapshot_payload(self.workspace.context, result)
            observation = capture["metadata"]
            if observation is not None:
                payload["source_status"] = observation
            status = capture["status"]
            payload["reload"] = status["reload"]
            attempts = status["failed_attempts"]
            if attempts:
                _, _, failed = attempts[0]
                payload["replacement_attempt"] = build_evidence(failed)
            if capture["resource"] is not None:
                payload.update(capture["resource"])
            return HttpResult(HTTPStatus.OK, payload)

        snapshot_id = params["snapshot_id"]
        if path == MAP_ROUTE:
            return self._map_get(params, snapshot_id)
        if path in CONNECTED_ROUTES:
            return self._connected_get(path, params, snapshot_id)
        operation, selector = READING_ROUTES[path]
        reader = self.snapshots.reader(snapshot_id)
        if reader is None:
            return self._retired_snapshot()
        try:
            payload = reader.get(operation, params[selector])
            return HttpResult(HTTPStatus.OK, payload)
        except GraphAccessError as exc:
            return self._graph_access_error(exc)

    def _capture_navigation(self, snapshot_id):
        try:
            reader = self.snapshots.reader(snapshot_id)
            return {"reading": reader.overview()} if reader is not None else None
        except Exception:
            LOGGER.exception("Snapshot navigation could not be prepared")
            return {"reading_diagnostics": [{"code": "reader.navigation-unavailable", "severity": "error",
                    "message": "Corpus navigation could not be prepared. Validation evidence remains available. Relaunch Design Explorer to retry."}]}

    def _graph_access_error(self, exc):
        if exc.code in {"invalid-snapshot", "snapshot-mismatch"}:
            LOGGER.exception("Captured graph could not produce a valid response")
            return self.responses.invalid_response()
        if exc.code == "invalid-lens-policy":
            status, code = HTTPStatus.SERVICE_UNAVAILABLE, "view-unavailable"
        elif exc.code == "scope-unavailable":
            status, code = HTTPStatus.CONFLICT, "scope-unavailable"
        elif exc.code in {"identity-not-found", "content-unavailable"}:
            status, code = HTTPStatus.NOT_FOUND, "resource-not-found"
        else:
            status, code = HTTPStatus.BAD_REQUEST, "invalid-request"
        return self.responses.error(status, code, str(exc))

    def _retired_snapshot(self):
        return self.responses.error(HTTPStatus.SERVICE_UNAVAILABLE, "snapshot-unavailable",
                                   "The selected corpus snapshot is no longer active. Retry the overview.")

    def _map_get(self, params, snapshot_id):
        operation = params.get("operation", "overview")
        allowed = {"snapshot_id", "operation"}
        if operation != "overview":
            allowed |= {"focus_id", "limit", "cursor"}
        if operation == "neighbors":
            allowed.add("direction")
        if params.keys() - allowed or (operation != "overview" and "focus_id" not in params):
            return self.responses.error(HTTPStatus.BAD_REQUEST, "invalid-request", "Select the focus and options supported by this map operation.")
        reader = self.snapshots.reader(snapshot_id)
        if reader is None:
            return self._retired_snapshot()
        try:
            return HttpResult(HTTPStatus.OK, reader.system_map.page(params))
        except GraphAccessError as exc:
            return self._graph_access_error(exc)

    def _connected_get(self, path, params, snapshot_id):
        view = CONNECTED_ROUTES[path]
        reader = self.snapshots.reader(snapshot_id)
        if reader is None:
            return self._retired_snapshot()
        try:
            return HttpResult(HTTPStatus.OK, reader.connected.page(view, params))
        except GraphAccessError as exc:
            return self._graph_access_error(exc)
