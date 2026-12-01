"""Local Design Explorer for corpus-backed assurance and modeling review."""

from __future__ import annotations

import argparse
import ipaddress
import json
import logging
import re
import sys
from collections.abc import Callable
from dataclasses import replace
from functools import lru_cache
from http import HTTPStatus
from pathlib import Path
from urllib.parse import unquote, urlparse

from continuous_assurance._tools.visualizers import core as visualizer_core
from continuous_assurance._tools.visualizers.core import (
    ReviewContractError,
    ReviewContractIssue,
    ReviewDocument,
)
from continuous_assurance._tools.visualizers.core.server import create_server_with_port_fallback
from continuous_assurance._tools.visualizers.core.web import (
    GetRequest,
    StaticMount,
    VisualizerApplication,
    VisualizerRequestHandler,
    VisualizerServer,
)
from continuous_assurance._tools.visualizers.mermaid.config import (
    STATIC_ROOT as MERMAID_STATIC_ROOT,
)
from continuous_assurance.cli.terminal import terminal_text
from continuous_assurance.contract_validation.schemas import validate_payload
from continuous_assurance.runtime_resources import runtime_root
from continuous_assurance_design_explorer.access import ExplorerAccess, LAUNCH_ROUTE, RECOVERY, SESSION_ROUTE
from continuous_assurance_design_explorer.launch import configure_logging, serve
from continuous_assurance_design_explorer.definitions import (
    SEMANTIC_AREA_EXPLORER_ROUTE,
    SEMANTIC_AREAS_ROUTE,
    SEMANTIC_ROUTE,
    build_semantic_area_catalog,
)
from continuous_assurance_design_explorer.config import (
    DEFAULT_HOST,
    DEFAULT_PORT,
    STATIC_ROOT,
    DesignExplorerConfig,
    DesignExplorerConfigError,
)
from continuous_assurance_design_explorer.features.continuous_assurance.api import (
    ROUTE_PREFIX as CONTINUOUS_ASSURANCE_ROUTE_PREFIX,
    HttpResult,
)
from continuous_assurance_design_explorer.http_queries import InvalidQuery, QueryContract, query_parameters
from continuous_assurance_design_explorer.resources import DEFINITIONS_OPENAPI_CONTRACT
from continuous_assurance_design_explorer.features.semantic_areas.graph import (
    build_definition_graph,
)
from continuous_assurance_design_explorer.features.semantic_areas.explanation_sources import ExplanationGraphError
from continuous_assurance_design_explorer.features.semantic_areas.review_document import (
    build_review_document,
)
from continuous_assurance_design_explorer.runtime import (
    DesignExplorerRuntime,
    CONTINUOUS_ASSURANCE_ROUTES,
    DesignExplorerRuntimeError,
)

_SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
LOGGER = logging.getLogger(__name__)
WORKSPACE_ROUTE = "/api/design-explorer/workspace"
RELOAD_ROUTE = "/api/design-explorer/reload"
MAX_RELOAD_BODY = 16 * 1024


def _semantic_graph(
    request: GetRequest,
    config: DesignExplorerConfig,
) -> dict[str, object]:
    del request
    return build_definition_graph(build_semantic_area_catalog(config))


@lru_cache(maxsize=1)
def _definition_queries():
    return QueryContract.load(DEFINITIONS_OPENAPI_CONTRACT)


def _semantic_definitions(request: GetRequest, config: DesignExplorerConfig) -> dict:
    params = query_parameters(request.query)
    _definition_queries().validate(request.path, params)
    area_id, version = params.get("area_id"), params.get("version")
    if version is not None and area_id is None:
        raise DesignExplorerConfigError("A governing version requires area_id.")
    result = config.definition_catalog.to_dict(area_id=area_id, version=version)
    if validate_payload(config.repo_root, "semantic-area-definitions", result):
        raise ValueError("Definition response violates the shared exchange contract")
    return result


def _semantic_review_document(
    request: GetRequest,
    config: DesignExplorerConfig,
) -> ReviewDocument:
    return build_review_document(_semantic_graph(request, config))


def _semantic_area_catalog(
    request: GetRequest,
    config: DesignExplorerConfig,
) -> dict[str, object]:
    del request
    return build_semantic_area_catalog(config)


def _explanation_graphs(request, config):
    return config.explanation_graphs.catalog(request.query_value("area_id"))


def _explanation_graph(request, config):
    return config.explanation_graphs.diagram(request.query_value("area_id"), request.query_value("graph_id"))


def _explanation_document(request, config):
    path = request.query_value("path")
    if not path:
        raise ExplanationGraphError("Select a supporting explanation.")
    return config.explanation_graphs.document(request.query_value("area_id"), path, request.query_value("graph_id"))


DESIGN_EXPLORER_CLIENT_ERROR_TYPES = (
    ExplanationGraphError,
    DesignExplorerConfigError,
    DesignExplorerRuntimeError,
    InvalidQuery,
)
DESIGN_EXPLORER_ROUTE_PASSTHROUGH_ERRORS = (
    ReviewContractError,
    *DESIGN_EXPLORER_CLIENT_ERROR_TYPES,
)


def _guard_route(
    handler: Callable[[GetRequest, DesignExplorerConfig], object],
) -> Callable[[GetRequest, DesignExplorerConfig], object]:
    """Convert unexpected route failures to the shared sanitized 500 boundary."""

    def guarded(request: GetRequest, config: DesignExplorerConfig) -> object:
        try:
            return handler(request, config)
        except DESIGN_EXPLORER_ROUTE_PASSTHROUGH_ERRORS:
            raise
        except Exception as exc:
            raise ReviewContractError(
                (ReviewContractIssue("$", "Design Explorer route failed"),)
            ) from exc

    return guarded


SHELL_STATIC_ROOT = STATIC_ROOT / "shell"
SEMANTIC_STATIC_ROOT = STATIC_ROOT / "semantic-model"
CONTINUOUS_ASSURANCE_STATIC_ROOT = STATIC_ROOT / "continuous-assurance"
VISUALIZERS_ROOT = Path(visualizer_core.__file__).resolve().parent.parent

APPLICATION = VisualizerApplication(
    index_file=CONTINUOUS_ASSURANCE_STATIC_ROOT / "index.html",
    static_mounts=(
        StaticMount("/assets/design-explorer/", SHELL_STATIC_ROOT),
        StaticMount(
            "/assets/continuous-assurance/",
            CONTINUOUS_ASSURANCE_STATIC_ROOT,
        ),
        StaticMount("/assets/semantic-model/", SEMANTIC_STATIC_ROOT),
        StaticMount(
            "/visualizer-core/",
            VISUALIZERS_ROOT / "core" / "static",
        ),
        StaticMount(
            "/graph-core/",
            VISUALIZERS_ROOT / "graph" / "static",
        ),
        StaticMount("/mermaid-core/", MERMAID_STATIC_ROOT),
    ),
    routes={
        "/api/design-explorer/semantic-areas": _guard_route(_semantic_area_catalog),
        "/api/semantic-areas/definitions": _guard_route(_semantic_definitions),
        "/api/semantic-model/graph": _guard_route(_semantic_graph),
        "/api/semantic-model/review-document": _guard_route(_semantic_review_document),
        "/api/design-explorer/semantic-areas/graphs": _guard_route(_explanation_graphs),
        "/api/design-explorer/semantic-areas/graph": _guard_route(_explanation_graph),
        "/api/design-explorer/semantic-areas/explanation": _guard_route(_explanation_document),
    },
    health={
        "ok": True,
        "kind": "continuous-assurance-design-explorer",
        "mode": "local-read-only",
    },
    client_error_types=DESIGN_EXPLORER_CLIENT_ERROR_TYPES,
)

PAGE_ROUTES = {
    LAUNCH_ROUTE: SHELL_STATIC_ROOT / "launch.html",
    "/continuous-assurance": CONTINUOUS_ASSURANCE_STATIC_ROOT / "index.html",
    "/continuous-assurance/": CONTINUOUS_ASSURANCE_STATIC_ROOT / "index.html",
    **{
        route: CONTINUOUS_ASSURANCE_STATIC_ROOT / "index.html"
        for name in (
            "system-map",
            "perspective",
            "facet",
            "facet-connection",
            "source-document",
            "diagram",
            "connected-model",
        )
        for route in (
            f"/continuous-assurance/{name}",
            f"/continuous-assurance/{name}/",
        )
    },
    "/semantic-areas": SHELL_STATIC_ROOT / "semantic-areas.html",
    SEMANTIC_AREAS_ROUTE: SHELL_STATIC_ROOT / "semantic-areas.html",
    "/semantic-areas/explorer": SEMANTIC_STATIC_ROOT / "index.html",
    SEMANTIC_AREA_EXPLORER_ROUTE: SEMANTIC_STATIC_ROOT / "index.html",
    "/semantic-model": SEMANTIC_STATIC_ROOT / "index.html",
    SEMANTIC_ROUTE: SEMANTIC_STATIC_ROOT / "index.html",
}


def _dynamic_page(path: str, config: DesignExplorerConfig) -> Path | None:
    segments = [unquote(segment) for segment in path.strip("/").split("/")]
    if (
        len(segments) == 2
        and segments[0] == "semantic-areas"
        and _SLUG.fullmatch(segments[1].removeprefix("area:"))
        and segments[1] in {area.id for area in config.definition_catalog.sources.areas}
    ):
        return SHELL_STATIC_ROOT / "semantic-area.html"
    return None


def _is_continuous_assurance_path(path: str) -> bool:
    return path == CONTINUOUS_ASSURANCE_ROUTE_PREFIX.removesuffix(
        "/"
    ) or path.startswith(CONTINUOUS_ASSURANCE_ROUTE_PREFIX)


def _is_loopback_host(host: str) -> bool:
    if host.lower() == "localhost":
        return True
    try:
        address = ipaddress.ip_address(host)
        return address.version == 4 and address.is_loopback
    except ValueError:
        return False


class DesignExplorerRequestHandler(VisualizerRequestHandler):
    server: "DesignExplorerServer"

    def _browser_context_allowed(self) -> bool:
        host = self.headers["Host"].lower().removesuffix(":80")
        if host != self.server.access.authority:
            return False
        # A local file can navigate to the launch page with its own ticket. The
        # page only relays that submitted value. Redemption stays same-origin.
        if self.command == "POST" and self.path == LAUNCH_ROUTE:
            return (self.headers.get_all("Origin") == ["null"]
                    and self.headers.get_all("Sec-Fetch-Mode", ["navigate"]) == ["navigate"]
                    and self.headers.get_all("Sec-Fetch-Dest", ["document"]) == ["document"])
        return super()._browser_context_allowed()

    def _send_origin_rejection(self):
        self._send_failure(HTTPStatus.FORBIDDEN, "forbidden", "Use this Design Explorer server's origin.")

    def _bearer(self) -> str:
        values = self.headers.get_all("Authorization", [])
        if len(values) == 1:
            scheme, _, value = values[0].partition(" ")
            if scheme.lower() == "bearer":
                return value
        return ""

    def _require_session(self) -> bool:
        if self.server.access.authorized(self._bearer()):
            return True
        self._deny_access()
        return False

    def _deny_access(self):
        self.close_connection = True
        self._send_failure(HTTPStatus.UNAUTHORIZED, "access-required", RECOVERY,
                           headers={"WWW-Authenticate": 'Bearer realm="Design Explorer"'})

    def do_GET(self) -> None:
        if self._reject_method("GET"):
            return
        parsed = urlparse(self.path)
        path = parsed.path
        if path in PAGE_ROUTES:
            self._serve_file(PAGE_ROUTES[path])
            return
        if path == "/" or any(path.startswith(mount.prefix) for mount in APPLICATION.static_mounts):
            super().do_GET()
            return
        navigating = (self.headers.get_all("Sec-Fetch-Mode") == ["navigate"]
                      or "text/html" in self.headers.get("Accept", ""))
        if path.startswith("/semantic-areas/") and navigating and "Authorization" not in self.headers:
            # Browser navigation cannot send a bearer header. Every area URL gets
            # the same HTML. The reader selects its area via the protected catalog.
            self._serve_file(SHELL_STATIC_ROOT / "semantic-area.html")
            return
        if not self._require_session():
            return
        if path == WORKSPACE_ROUTE:
            try:
                self.server.responses.validate_query(path, query_parameters(parsed.query))
                self._send_workspace(self.server.runtime.workspace_payload())
            except InvalidQuery as exc:
                self._send_failure(HTTPStatus.BAD_REQUEST, "invalid-request", str(exc))
            except Exception as exc:
                self._send_invalid_response(exc)
            return
        if _is_continuous_assurance_path(path):
            result = self.server.runtime.continuous_assurance_get(path, parsed.query)
            self._send_payload(result.payload, status=result.status)
            return
        try:
            page = _dynamic_page(path, self.server.config)
        except DESIGN_EXPLORER_CLIENT_ERROR_TYPES as exc:
            self._send_error(HTTPStatus.BAD_REQUEST, str(exc))
            return
        except Exception as exc:
            self._send_invalid_response(exc)
            return
        if page is not None:
            self._serve_file(page)
            return
        super().do_GET()

    def do_POST(self) -> None:
        if self._reject_method("POST"):
            return
        parsed = urlparse(self.path)
        if not self._client_is_loopback():
            self.close_connection = True
            self._send_failure(
                HTTPStatus.FORBIDDEN, "forbidden",
                "Design Explorer access is available only from this computer",
            )
            return
        if parsed.path == LAUNCH_ROUTE:
            self._receive_launch_form()
            return
        if parsed.path == SESSION_ROUTE:
            if (self.path != SESSION_ROUTE or self.headers.get_all("Content-Length", ["0"]) != ["0"]
                    or "Transfer-Encoding" in self.headers):
                self.close_connection = True
                self._send_failure(HTTPStatus.BAD_REQUEST, "invalid-request", "Redeem the ticket with an empty POST.")
                return
            credential = self.server.access.redeem(self._bearer())
            if credential is None:
                self._deny_access()
            else:
                self._send_json({"credential": credential})
            return
        if not self._require_session():
            return
        try:
            self.server.responses.validate_query(parsed.path, query_parameters(parsed.query), method="post")
            payload = self._read_json_object()
            if payload:
                raise DesignExplorerRuntimeError("Reload does not accept configuration fields")
        except (DesignExplorerRuntimeError, InvalidQuery) as exc:
            self.close_connection = True
            self._send_failure(HTTPStatus.BAD_REQUEST, "invalid-request", str(exc))
            return
        except Exception as exc:
            self._send_invalid_response(exc)
            return
        try:
            response = self.server.runtime.reload_model()
        except DesignExplorerRuntimeError as exc:
            self._send_failure(HTTPStatus.SERVICE_UNAVAILABLE, "reload-failed", str(exc))
            return
        except Exception as exc:
            self._send_invalid_response(exc)
            return
        self._send_workspace(response)

    def _receive_launch_form(self):
        # token_urlsafe(32) produces 43 ASCII characters. Read exactly one field.
        field_length = len(b"ticket=") + 43
        if (self.path == LAUNCH_ROUTE and self.headers.get_all("Content-Length") == [str(field_length)]
                and self.headers.get_content_type() == "application/x-www-form-urlencoded"
                and "Transfer-Encoding" not in self.headers):
            field = re.fullmatch(rb"ticket=([A-Za-z0-9_-]{43})", self.rfile.read(field_length))
            if field:
                template = PAGE_ROUTES[LAUNCH_ROUTE].read_bytes()
                body = template.replace(b'data-launch-ticket=""', b'data-launch-ticket="' + field[1] + b'"')
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)
                return
        self.close_connection = True
        self._send_failure(HTTPStatus.BAD_REQUEST, "invalid-request", "Open the private launch file again.")

    def _send_workspace(self, payload):
        result = self.server.responses.validate_response("WorkspaceResult", HttpResult(HTTPStatus.OK, payload))
        self._send_payload(result.payload, status=result.status)

    def _send_failure(self, status, code, message, *, headers=None):
        path = urlparse(self.path).path
        if _is_continuous_assurance_path(path) or path in {WORKSPACE_ROUTE, RELOAD_ROUTE, SESSION_ROUTE}:
            result = self.server.responses.error(status, code, message)
            self._send_payload(result.payload, status=result.status, headers=headers)
        else:
            self._send_json({"error": message}, status=status, headers=headers)

    def _client_is_loopback(self) -> bool:
        try:
            return ipaddress.ip_address(self.client_address[0]).is_loopback
        except ValueError:
            return False

    def _send_host_rejection(self) -> None:
        self._send_failure(
            HTTPStatus.FORBIDDEN, "forbidden",
            "Design Explorer requests require a loopback Host",
        )

    def _read_json_object(self) -> dict[str, object]:
        if self.headers.get_content_type() != "application/json":
            self._discard_request_body()
            raise DesignExplorerRuntimeError(
                "Design Explorer reload requires application/json"
            )
        raw_length = self.headers.get("Content-Length")
        try:
            length = int(raw_length) if raw_length is not None else 0
        except ValueError as exc:
            raise DesignExplorerRuntimeError("Invalid Content-Length") from exc
        if length < 0 or length > MAX_RELOAD_BODY:
            self._discard_request_body()
            raise DesignExplorerRuntimeError("Reload request is too large")
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
        except (ValueError, RecursionError) as exc:
            raise DesignExplorerRuntimeError(
                "Reload request must contain a JSON object"
            ) from exc
        if not isinstance(payload, dict):
            raise DesignExplorerRuntimeError(
                "Reload request must contain a JSON object"
            )
        return payload

    def _discard_request_body(self) -> None:
        raw_length = self.headers.get("Content-Length")
        try:
            remaining = int(raw_length) if raw_length is not None else 0
        except ValueError:
            self.close_connection = True
            return
        if remaining < 0 or remaining > MAX_RELOAD_BODY:
            self.close_connection = True
            return
        while remaining:
            try:
                chunk = self.rfile.read(min(remaining, 64 * 1024))
            except OSError:
                self.close_connection = True
                return
            if not chunk:
                self.close_connection = True
                return
            remaining -= len(chunk)

    def _send_invalid_response(self, error: Exception) -> None:
        path = urlparse(self.path).path
        LOGGER.exception("Design Explorer route %s failed", terminal_text(path), exc_info=error)
        if not (_is_continuous_assurance_path(path) or path in {WORKSPACE_ROUTE, RELOAD_ROUTE, SESSION_ROUTE}):
            super()._send_invalid_response(error)
            return
        result = self.server.responses.invalid_response()
        self._send_json(result.payload, status=result.status)

    def _reject_method(self, method):
        path = urlparse(self.path).path
        if path == LAUNCH_ROUTE:
            if method in {"GET", "POST"}:
                return False
            allowed = "GET, POST"
        elif path in {RELOAD_ROUTE, SESSION_ROUTE}:
            allowed = "POST"
        elif (path in {"/", "/api/health", WORKSPACE_ROUTE}
              or path in CONTINUOUS_ASSURANCE_ROUTES or path in APPLICATION.routes
              or path in PAGE_ROUTES or path.startswith("/semantic-areas/")
              or any(path.startswith(mount.prefix) for mount in APPLICATION.static_mounts)):
            allowed = "GET"
        else:
            allowed = None
        if method == allowed:
            return False
        self.close_connection = True
        if allowed is None:
            self._send_failure(HTTPStatus.NOT_FOUND, "resource-not-found", "Not found")
        else:
            self._send_failure(HTTPStatus.METHOD_NOT_ALLOWED, "invalid-request",
                               "This resource does not support the requested HTTP method.",
                               headers={"Allow": allowed, "Connection": "close"})
        return True

    def _reject_other_method(self):
        self._reject_method(self.command)

    do_PUT = _reject_other_method
    do_PATCH = _reject_other_method
    do_DELETE = _reject_other_method
    do_OPTIONS = _reject_other_method


class DesignExplorerServer(VisualizerServer):
    def __init__(
        self,
        server_address: tuple[str, int],
        config: DesignExplorerConfig,
        runtime: DesignExplorerRuntime,
    ) -> None:
        self.runtime = runtime
        config = replace(config, content_roots=(*config.content_roots, *runtime.content_roots))
        super().__init__(
            server_address,
            config,
            APPLICATION,
            DesignExplorerRequestHandler,
        )
        # Snapshot status and transport errors share the same checked contract.
        self.responses = runtime.responses
        self.access = ExplorerAccess(self.server_name, self.server_port)

    def server_close(self):
        # HTTPServer also closes the socket if binding fails during construction.
        if hasattr(self, "access"):
            self.access.revoke()
        super().server_close()


def create_server(
    host: str,
    port: int,
    config: DesignExplorerConfig,
    runtime: DesignExplorerRuntime,
    allow_port_fallback: bool = True,
) -> DesignExplorerServer:
    if not _is_loopback_host(host):
        raise ValueError("the Design Explorer server requires an IPv4 loopback host or localhost")
    if not 0 <= port <= 65535:
        raise ValueError("the Design Explorer port must be between 0 and 65535")

    def server_factory(
        server_address: tuple[str, int],
        selected_config: DesignExplorerConfig,
    ) -> DesignExplorerServer:
        return DesignExplorerServer(server_address, selected_config, runtime)

    return create_server_with_port_fallback(
        server_factory,
        host,
        port,
        config,
        allow_port_fallback=allow_port_fallback and port != 0,
        fallback_attempts=min(20, 65536 - port),
        failure_message="could not bind Design Explorer server",
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ca browse", description="Browse a software system in Design Explorer.")
    parser.add_argument("--host", default=DEFAULT_HOST)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--no-open", action="store_true", help="Print the private launch file path for manual access")
    parser.add_argument("--no-port-fallback", action="store_true")
    parser.add_argument("--source-root", type=Path,
                        help="Source worktree whose model to browse; defaults to the current directory")
    parser.add_argument("--model-directory", type=Path, help="Model directory for a source outside Git, or the registered directory of a clone.")
    parser.add_argument("--modeler-root", type=Path,
                        help="Explicit matching modeler package; defaults to the running installation's recorded modeler")
    args = parser.parse_args(argv)
    if not _is_loopback_host(args.host):
        parser.error(
            "Design Explorer serves local filesystem data and must bind to a "
            "IPv4 loopback host or localhost"
        )
    if not 0 <= args.port <= 65535:
        parser.error("port must be between 0 and 65535")
    configure_logging()
    application_root = runtime_root()
    try:
        runtime = DesignExplorerRuntime(application_root, source_root=args.source_root, modeler_root=args.modeler_root, model_directory=args.model_directory)
        config = DesignExplorerConfig.load(application_root, modeler_root=runtime.modeler_root)
        server = create_server(
            args.host,
            args.port,
            config,
            runtime,
            allow_port_fallback=not args.no_port_fallback,
        )
        return serve(server, open_browser=not args.no_open)
    except (OSError, OverflowError, ValueError) as exc:
        print("Design Explorer could not start: " + terminal_text(str(exc)), file=sys.stderr)
        return 2
