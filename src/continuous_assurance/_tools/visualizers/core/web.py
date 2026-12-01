"""Small HTTP primitives shared by local review visualizers."""

from __future__ import annotations

import json
import ipaddress
import mimetypes
import re
import sys
import traceback
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from socketserver import TCPServer
from types import MappingProxyType
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse, urlsplit

from continuous_assurance.cli.terminal import terminal_text

from .contract import ReviewDocument
from .validation import ReviewContractError, validate_review_document


JsonPayload = Any

# Shared local-browser baseline. Inline styles support Mermaid labels; scripts
# remain same-origin assets, and embedded objects and base URL changes are denied.
CONTENT_SECURITY_POLICY = (
    "default-src 'self'; base-uri 'none'; connect-src 'self'; "
    "form-action 'self'; frame-ancestors 'none'; img-src 'self' data:; "
    "object-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'"
)


def is_loopback_authority(authority: str | None, expected_port: int) -> bool:
    """Accept a local HTTP authority, without URL decorations or ambiguous hosts."""
    if not authority or not re.fullmatch(r"(?:\[[0-9A-Fa-f:]+\]|[A-Za-z0-9.-]+)(?::[0-9]+)?", authority):
        return False
    try:
        parsed = urlsplit(f"http://{authority}")
        host, port = parsed.hostname, parsed.port
        if (host is None or parsed.username is not None or parsed.password is not None
                or parsed.path or parsed.query or parsed.fragment
                or (port is not None and port != expected_port)
                or authority.endswith(":") or "%" in authority or "\\" in authority):
            return False
        host = host.removesuffix(".")
        if host == "localhost":
            return True
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


@dataclass(frozen=True, slots=True)
class GetRequest:
    path: str
    query: str

    def query_value(self, name: str, default: str | None = None) -> str | None:
        values = parse_qs(self.query).get(name)
        return values[0] if values else default


RouteHandler = Callable[[GetRequest, Any], JsonPayload]


@dataclass(frozen=True, slots=True)
class StaticMount:
    prefix: str
    root: Path

    def __post_init__(self) -> None:
        if (
            not self.prefix.startswith("/")
            or not self.prefix.endswith("/")
            or self.prefix == "/"
        ):
            raise ValueError(
                "static mount prefixes must start and end with '/'"
            )
        object.__setattr__(self, "root", self.root.resolve())


@dataclass(frozen=True, slots=True)
class VisualizerApplication:
    index_file: Path
    static_mounts: tuple[StaticMount, ...]
    routes: Mapping[str, RouteHandler]
    health: Mapping[str, JsonPayload]
    client_error_types: tuple[type[Exception], ...] = (OSError, ValueError)

    def __post_init__(self) -> None:
        prefixes = [mount.prefix for mount in self.static_mounts]
        if len(prefixes) != len(set(prefixes)):
            raise ValueError("static mount prefixes must be unique")
        invalid_routes = [
            route
            for route in self.routes
            if not route.startswith("/") or "?" in route
        ]
        if invalid_routes:
            raise ValueError(
                f"invalid exact routes: {', '.join(sorted(invalid_routes))}"
            )
        if "/api/health" in self.routes:
            raise ValueError("/api/health is owned by the shared runtime")
        object.__setattr__(self, "index_file", self.index_file.resolve())
        object.__setattr__(
            self,
            "static_mounts",
            tuple(
                sorted(
                    self.static_mounts,
                    key=lambda mount: len(mount.prefix),
                    reverse=True,
                )
            ),
        )
        object.__setattr__(self, "routes", MappingProxyType(dict(self.routes)))
        object.__setattr__(self, "health", MappingProxyType(dict(self.health)))


class VisualizerRequestHandler(BaseHTTPRequestHandler):
    server: "VisualizerServer"
    # Release idle speculative browser connections and incomplete request bodies.
    timeout = 10
    # Even a malformed request line gets a framed response with security headers.
    default_request_version = "HTTP/1.0"

    def parse_request(self) -> bool:
        # Run before method dispatch, including inherited and unsupported methods.
        if not super().parse_request():
            return False
        if self.request_version == "HTTP/0.9":
            self.request_version = "HTTP/1.0"
            self.send_error(HTTPStatus.HTTP_VERSION_NOT_SUPPORTED)
            return False
        if not self.path.startswith("/") and self.path != "*":
            self.send_error(HTTPStatus.BAD_REQUEST)
            return False
        hosts = self.headers.get_all("Host", []) if self.headers else []
        if len(hosts) != 1 or not is_loopback_authority(hosts[0], self.server.server_port):
            self.close_connection = True
            self._send_host_rejection()
            return False
        if not self._browser_context_allowed():
            self.close_connection = True
            self._send_origin_rejection()
            return False
        return True

    def _browser_context_allowed(self) -> bool:
        authority = self.headers["Host"].lower().removesuffix(":80")
        origins = self.headers.get_all("Origin", [])
        sites = self.headers.get_all("Sec-Fetch-Site", [])
        return (not origins or origins == [f"http://{authority}"]) and (
            not sites or sites in (["same-origin"], ["none"])
        )

    def _send_origin_rejection(self) -> None:
        self._send_error(HTTPStatus.FORBIDDEN, "Use the local visualizer origin")

    def _send_host_rejection(self) -> None:
        """Applications may specialize the error envelope, never the Host check."""
        self._send_error(HTTPStatus.FORBIDDEN, "Visualizer requests require a loopback Host")

    def end_headers(self) -> None:
        # BaseHTTPRequestHandler's parse errors and method errors also use this.
        self.send_header("Content-Security-Policy", CONTENT_SECURITY_POLICY)
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        super().end_headers()

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        route = parsed.path

        if route == "/":
            self._serve_file(self.server.application.index_file)
            return

        for mount in self.server.application.static_mounts:
            if route.startswith(mount.prefix):
                relative_path = unquote(route.removeprefix(mount.prefix))
                self._serve_static(mount.root, relative_path)
                return

        if route == "/api/health":
            self._send_payload(dict(self.server.application.health))
            return

        handler = self.server.application.routes.get(route)
        if handler is None:
            self._send_error(HTTPStatus.NOT_FOUND, "Not found")
            return

        try:
            payload = handler(
                GetRequest(path=route, query=parsed.query),
                self.server.config,
            )
        except ReviewContractError as exc:
            self._send_invalid_response(exc)
            return
        except self.server.application.client_error_types as exc:
            self._send_error(HTTPStatus.BAD_REQUEST, str(exc))
            return
        except Exception as exc:
            self._send_invalid_response(exc)
            return
        self._send_payload(payload)

    def _send_payload(
        self,
        payload: JsonPayload,
        *,
        status: HTTPStatus = HTTPStatus.OK,
        headers: Mapping[str, str] | None = None,
    ) -> None:
        try:
            self._send_json(payload, status=status, headers=headers)
        except (TypeError, ValueError) as exc:
            self._send_invalid_response(exc)

    def _send_invalid_response(self, error: Exception) -> None:
        self.log_error("invalid visualizer response: %s", error)
        self._send_error(
            HTTPStatus.INTERNAL_SERVER_ERROR,
            "Invalid visualizer response",
        )

    def send_error(self, code, message=None, explain=None):
        # Protocol errors can quote an entire untrusted request line.
        super().send_error(code)

    def log_request(self, code="-", size="-"):
        # Only log registered paths. Queries, unknown targets, headers and
        # malformed request lines can all contain private client input.
        path = getattr(self, "path", "").partition("?")[0]
        label = path if path in self.server.application.routes or path in {"/", "/api/health"} else "[resource]"
        self.log_message("HTTP %s %s", code, label)

    def log_message(self, format: str, *args: object) -> None:
        sys.stderr.write(terminal_text(f"{self.address_string()} - {format % args}") + "\n")

    def _serve_static(self, root: Path, relative_path: str) -> None:
        try:
            path = (root / relative_path).resolve()
            path.relative_to(root)
            exists = path.is_file()
        except (OSError, ValueError):
            self._send_error(HTTPStatus.NOT_FOUND, "Not found")
            return
        if not exists:
            self._send_error(HTTPStatus.NOT_FOUND, "Not found")
            return
        self._serve_file(path)

    def _serve_file(self, path: Path) -> None:
        try:
            body = path.read_bytes()
        except FileNotFoundError:
            self._send_error(HTTPStatus.NOT_FOUND, "Not found")
            return
        except OSError:
            self._send_error(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                "Could not read static asset",
            )
            return

        content_type = _content_type(path)
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _send_json(
        self,
        payload: JsonPayload,
        status: HTTPStatus = HTTPStatus.OK,
        *,
        headers: Mapping[str, str] | None = None,
    ) -> None:
        if isinstance(payload, ReviewDocument):
            validate_review_document(payload)
            payload = payload.to_dict()
        body = json.dumps(
            payload,
            allow_nan=False,
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        ).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _send_error(self, status: HTTPStatus, message: str) -> None:
        self._send_json({"error": message}, status=status)


class VisualizerServer(ThreadingHTTPServer):
    daemon_threads = True
    # HTTP/1.0 closes each asset response, so browser module loading creates
    # bursts of new connections. Queue them while the accept loop dispatches
    # earlier requests.
    request_queue_size = 128

    def __init__(
        self,
        server_address: tuple[str, int],
        config: Any,
        application: VisualizerApplication,
        handler_class: type[VisualizerRequestHandler] = VisualizerRequestHandler,
    ) -> None:
        self.config = config
        self.application = application
        super().__init__(server_address, handler_class)

    def handle_error(self, request, client_address):
        # Browsers routinely cancel pending asset reads during navigation.
        if isinstance(sys.exc_info()[1], (BrokenPipeError, ConnectionResetError)):
            return
        sys.stderr.write(terminal_text(traceback.format_exc().rstrip()) + "\n")

    def server_bind(self) -> None:
        TCPServer.server_bind(self)
        self.server_name = str(self.server_address[0])
        self.server_port = self.server_address[1]


def visualizer_static_mounts(
    app_root: Path,
    *,
    include_graph: bool = True,
    extras: tuple[StaticMount, ...] = (),
) -> tuple[StaticMount, ...]:
    """Build the conventional app and shared-core static mounts."""

    visualizers_root = Path(__file__).resolve().parents[1]
    mounts = [
        StaticMount("/static/", app_root),
        StaticMount(
            "/visualizer-core/",
            visualizers_root / "core" / "static",
        ),
    ]
    if include_graph:
        mounts.append(
            StaticMount(
                "/graph-core/",
                visualizers_root / "graph" / "static",
            )
        )
    mounts.extend(extras)
    return tuple(mounts)


def _content_type(path: Path) -> str:
    content_type = (
        mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    )
    if path.suffix in {".js", ".mjs"}:
        content_type = "text/javascript"
    if content_type.startswith("text/") or path.suffix in {".js", ".mjs", ".json"}:
        return f"{content_type}; charset=utf-8"
    return content_type
