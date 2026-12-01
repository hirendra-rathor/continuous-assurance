"""Exercise review transport integrity and HTTP response boundaries in the shared core.

Unit checks cover typed and serialized payloads; loopback tests verify that the
server queues browser connection bursts, validates typed responses, and returns
stable failures for invalid output.
"""

from __future__ import annotations

import errno
import json
import socket
import threading
import unittest
from contextlib import ExitStack, closing
from dataclasses import replace
from http import HTTPStatus
from http.client import HTTPResponse
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen

import pytest

from continuous_assurance._tools.visualizers.core import (
    ReviewContractError,
    ReviewDiagnostic,
    ReviewDocument,
    ReviewEdge,
    ReviewGraph,
    ReviewGroup,
    ReviewNode,
    ReviewSource,
    validate_review_document,
)
from continuous_assurance._tools.visualizers.core.server import create_server_with_port_fallback
from continuous_assurance._tools.visualizers.core.web import (
    GetRequest,
    StaticMount,
    RouteHandler,
    VisualizerApplication,
    VisualizerServer,
    VisualizerRequestHandler,
    is_loopback_authority,
    CONTENT_SECURITY_POLICY,
)


REPO_ROOT = Path(__file__).resolve().parents[3]


@pytest.mark.parametrize('authority,accepted', [
    ('localhost', True), ('LOCALHOST.:1083', True), ('127.0.0.1:1083', True),
    ('127.0.0.1.', True), ('127.12.3.4', True), ('[::1]:1083', True), ('[::1]', True),
    (None, False), ('', False), ('localhost:9999', False), ('localhost:', False),
    ('remote.example', False), ('localhost.example', False), ('0.0.0.0', False),
    ('[::]', False), ('[::ffff:192.0.2.1]', False), ('user@localhost', False),
    ('localhost/path', False), ('localhost?x', False), ('localhost#x', False),
    ('localhost\t', False), ('local\nhost', False), ('localhost:bad', False),
    ('[::1]trailing', False), ('localhost..', False), ('[::1%25scope]', False), ('localhost\\@evil.example', False),
])
def test_shared_authority_requires_a_loopback_host_and_matching_port(authority, accepted):
    assert is_loopback_authority(authority, 1083) is accepted


def test_shared_http_protection_covers_success_failure_and_inherited_methods(tmp_path, capsys):
    index = tmp_path / 'index.html'
    index.write_text('<h1>Local diagram</h1>')

    def broken(request, config):
        raise RuntimeError('private failure')

    application = VisualizerApplication(index, (StaticMount('/assets/', tmp_path),),
                                      {'/broken': broken, '/invalid': lambda r, c: float('nan')},
                                      {'ok': True})
    with VisualizerServer(('127.0.0.1', 0), None, application) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            cases = [
                ('GET', '/', 'Host: localhost', 200),
                ('GET', '/assets/index.html', 'Host: localhost', 200),
                ('GET', '/api/health', 'Host: localhost', 200),
                ('GET', 'http://example.test/', 'Host: localhost', 400),
                ('GET', '/missing?private-fixture', 'Host: localhost', 404),
                ('GET', '/api/health', 'Host: localhost\r\nOrigin: http://localhost', 200),
                ('GET', '/api/health', 'Host: localhost\r\nSec-Fetch-Site: none', 200),
                ('GET', '/api/health', 'Host: localhost\r\nOrigin: https://example.test', 403),
                ('GET', '/api/health', 'Host: localhost\r\nSec-Fetch-Site: same-site', 403),
                ('GET', '/api/health', 'Host: localhost\r\nSec-Fetch-Site: cross-site', 403),
                ('GET', '/assets/../missing', 'Host: localhost', 404),
                ('GET', '/broken', 'Host: localhost', 500),
                ('GET', '/invalid', 'Host: localhost', 500),
                ('HEAD', '/', 'Host: localhost', 501),
                ('TRACE', '/', 'Host: localhost', 501),
                ('GET', '/', '', 403),
                ('GET', '/', 'Host: localhost\r\nHost: remote.example', 403),
            ]
            cases.extend((method, '/', 'Host: remote.example', 403)
                         for method in ('GET', 'HEAD', 'POST', 'PUT', 'DELETE', 'OPTIONS', 'TRACE', 'CONNECT'))
            for method, path, headers, status in cases:
                with socket.create_connection(server.server_address, timeout=3) as client:
                    client.sendall(f'{method} {path} HTTP/1.1\r\n{headers}\r\n\r\n'.encode())
                    with HTTPResponse(client, method=method) as response:
                        response.begin()
                        assert response.status == status, (method, path, headers)
                        assert response.headers.get_all('Content-Security-Policy') == [CONTENT_SECURITY_POLICY]
                        assert response.headers['X-Content-Type-Options'] == 'nosniff'
                        assert response.headers['Cross-Origin-Resource-Policy'] == 'same-origin'
                        assert b'private failure' not in response.read()
            with socket.create_connection(server.server_address, timeout=3) as client:
                client.sendall(b'GET / HTTP/1.invalid\r\nHost: localhost\r\n\r\n')
                with HTTPResponse(client) as response:
                    response.begin()
                    assert response.status == 400
                    assert response.headers['Content-Security-Policy'] == CONTENT_SECURITY_POLICY
                    assert response.headers['X-Content-Type-Options'] == 'nosniff'
                    assert response.headers['Cross-Origin-Resource-Policy'] == 'same-origin'
            with socket.create_connection(server.server_address, timeout=3) as client:
                client.sendall(b'GET / HTTP/0.9\r\nHost: localhost\r\n\r\n')
                with HTTPResponse(client) as response:
                    response.begin()
                    assert response.status == 505
                    assert response.headers['Cross-Origin-Resource-Policy'] == 'same-origin'
            assert 'private-fixture' not in capsys.readouterr().err
        finally:
            server.shutdown()
            thread.join(timeout=5)


def test_visualizer_escapes_control_characters_in_diagnostics(capsys):
    handler = object.__new__(VisualizerRequestHandler)
    handler.client_address = ("127.0.0.1", 12345)
    handler.log_error("fixture %s", "first\nsecond\x1b\x9b\u202e")
    assert capsys.readouterr().err == "127.0.0.1 - fixture first\\nsecond\\x1b\\x9b\\u202e\n"


def test_idle_connection_expires(tmp_path, monkeypatch):
    monkeypatch.setattr(VisualizerRequestHandler, "timeout", 0.1)
    application = VisualizerApplication(tmp_path, (), {}, {})
    with VisualizerServer(("127.0.0.1", 0), None, application) as server:
        thread = threading.Thread(target=server.handle_request)
        thread.start()
        with socket.create_connection(server.server_address, timeout=3) as client:
            assert client.recv(1) == b""
        thread.join(timeout=3)
        assert not thread.is_alive()


@pytest.mark.contract
class ReviewContractTests(unittest.TestCase):
    def test_obsolete_compatibility_fields_are_rejected(self) -> None:
        for field in ("schema_version", "tooling_version", "contract_version", "version"):
            with self.subTest(field=field):
                payload = {**sample_document().to_dict(), field: "1.0.0"}
                with self.assertRaisesRegex(ReviewContractError, f"unknown field '{field}'"):
                    validate_review_document(payload)

    def test_semantic_identity_may_repeat_but_occurrence_identity_may_not(self) -> None:
        document = sample_document()

        validate_review_document(document)

        invalid = document.to_dict()
        invalid["graph"]["nodes"][1]["occurrence_id"] = "node:one"
        with self.assertRaisesRegex(ReviewContractError, "duplicate ID 'node:one'"):
            validate_review_document(invalid)

    def test_edges_and_sidecars_reference_occurrence_and_source_ids(self) -> None:
        invalid = sample_document().to_dict()
        invalid["graph"]["edges"][0]["target_occurrence_id"] = "concept:shared"
        invalid["diagnostics"][0]["source_ids"] = ["source:missing"]

        with self.assertRaises(ReviewContractError) as raised:
            validate_review_document(invalid)

        message = str(raised.exception)
        self.assertIn("unknown node occurrence ID 'concept:shared'", message)
        self.assertIn("unknown source ID 'source:missing'", message)

    def test_adapter_extensions_are_json_only_and_unknown_fields_are_rejected(self) -> None:
        invalid = sample_document().to_dict()
        invalid["extra"] = True
        invalid["graph"]["nodes"][0]["data"]["not_json"] = object()

        with self.assertRaises(ReviewContractError) as raised:
            validate_review_document(invalid)

        message = str(raised.exception)
        self.assertIn("unknown field 'extra'", message)
        self.assertIn("must contain only JSON values", message)


class VisualizerResponseBoundaryTests(unittest.TestCase):
    def test_browser_connection_burst_survives_delayed_acceptance(self) -> None:
        application = VisualizerApplication(
            index_file=REPO_ROOT / "README.md",
            static_mounts=(),
            routes={},
            health={"ok": True},
        )
        with VisualizerServer(("127.0.0.1", 0), None, application) as server:
            with ExitStack() as clients:
                # Hold acceptance until all connections are queued. Browsers can
                # open six asset connections plus speculative connections while
                # an earlier request is still being dispatched.
                sockets = [
                    clients.enter_context(socket.create_connection(server.server_address, timeout=2))
                    for _ in range(8)
                ]
                for client in sockets:
                    client.sendall(b"GET /api/health HTTP/1.0\r\nHost: localhost\r\n\r\n")
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    for client in sockets:
                        with HTTPResponse(client) as response:
                            response.begin()
                            self.assertEqual(response.status, HTTPStatus.OK)
                            self.assertEqual(json.loads(response.read()), {"ok": True})
                finally:
                    server.shutdown()
                    thread.join(timeout=5)
                self.assertFalse(thread.is_alive())

    def test_invalid_typed_response_returns_a_deterministic_server_error(
        self,
    ) -> None:
        document = sample_document()
        invalid = replace(
            document,
            graph=replace(
                document.graph,
                nodes=(document.graph.nodes[0], document.graph.nodes[0]),
            ),
        )
        status, payload = self._request_error(invalid)

        self.assertEqual(status, HTTPStatus.INTERNAL_SERVER_ERROR)
        self.assertEqual(payload, {"error": "Invalid visualizer response"})

    def test_non_finite_json_response_returns_a_deterministic_server_error(
        self,
    ) -> None:
        status, payload = self._request_error({"value": float("nan")})

        self.assertEqual(status, HTTPStatus.INTERNAL_SERVER_ERROR)
        self.assertEqual(payload, {"error": "Invalid visualizer response"})

    def test_contract_error_from_handler_is_a_server_response_error(
        self,
    ) -> None:
        invalid = sample_document().to_dict()
        invalid["graph"]["nodes"][1]["occurrence_id"] = "node:one"

        def invalid_response(
            _request: GetRequest,
            _config: object,
        ) -> object:
            validate_review_document(invalid)
            return invalid

        status, payload = self._request_handler_error(invalid_response)

        self.assertEqual(status, HTTPStatus.INTERNAL_SERVER_ERROR)
        self.assertEqual(payload, {"error": "Invalid visualizer response"})

    def _request_error(self, route_payload: object) -> tuple[int, object]:
        return self._request_handler_error(
            lambda request, config: route_payload
        )

    def _request_handler_error(
        self,
        handler: RouteHandler,
    ) -> tuple[int, object]:
        application = VisualizerApplication(
            index_file=REPO_ROOT / "README.md",
            static_mounts=(),
            routes={"/api/invalid": handler},
            health={"ok": True},
        )
        server = VisualizerServer(
            ("127.0.0.1", 0),
            config=None,
            application=application,
        )
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        host, port = server.server_address
        try:
            with self.assertRaises(HTTPError) as raised:
                urlopen(f"http://{host}:{port}/api/invalid", timeout=5)
            payload = json.loads(
                raised.exception.read().decode("utf-8")
            )
        finally:
            server.shutdown()
            thread.join(timeout=5)
            server.server_close()

        return raised.exception.code, payload


class ServerPortFallbackTests(unittest.TestCase):
    def test_exhausted_ports_raise_the_viewer_message_from_last_bind_error(
        self,
    ) -> None:
        attempted_addresses: list[tuple[str, int]] = []
        bind_errors: list[OSError] = []

        def unavailable_server(
            address: tuple[str, int],
            _config: object,
        ) -> VisualizerServer:
            attempted_addresses.append(address)
            error = OSError(errno.EADDRINUSE, "address already in use")
            bind_errors.append(error)
            raise error

        with self.assertRaises(OSError) as raised:
            create_server_with_port_fallback(
                unavailable_server,
                "127.0.0.1",
                4200,
                config=None,
                fallback_attempts=3,
                failure_message="could not bind test visualizer",
            )

        self.assertEqual(
            attempted_addresses,
            [
                ("127.0.0.1", 4200),
                ("127.0.0.1", 4201),
                ("127.0.0.1", 4202),
            ],
        )
        self.assertEqual(raised.exception.errno, errno.EADDRINUSE)
        self.assertIn("could not bind test visualizer", str(raised.exception))
        self.assertIn("127.0.0.1:4200-4202", str(raised.exception))
        self.assertIs(raised.exception.__cause__, bind_errors[-1])


def sample_document() -> ReviewDocument:
    source = ReviewSource(
        id="source:model",
        label="Model",
        locator="model.md#L10",
    )
    nodes = (
        ReviewNode(
            occurrence_id="node:one",
            semantic_id="concept:shared",
            label="First occurrence",
            source_ids=(source.id,),
        ),
        ReviewNode(
            occurrence_id="node:two",
            semantic_id="concept:shared",
            label="Second occurrence",
            source_ids=(source.id,),
        ),
    )
    edge = ReviewEdge(
        occurrence_id="edge:one",
        semantic_id="relationship:shared",
        source_occurrence_id=nodes[0].occurrence_id,
        target_occurrence_id=nodes[1].occurrence_id,
        label="relates to",
        source_ids=(source.id,),
    )
    diagnostic = ReviewDiagnostic(
        id="diagnostic:one",
        severity="warning",
        message="Review both occurrences.",
        source_ids=(source.id,),
        occurrence_ids=(edge.occurrence_id,),
    )
    return ReviewDocument(
        id="review:sample",
        label="Sample review",
        capabilities=("graph", "inspect"),
        graph=ReviewGraph(
            id="graph:sample",
            nodes=nodes,
            edges=(edge,),
            groups=(
                ReviewGroup(
                    id="group:sample",
                    label="Sample",
                    node_occurrence_ids=tuple(
                        node.occurrence_id for node in nodes
                    ),
                ),
            ),
        ),
        sources=(source,),
        diagnostics=(diagnostic,),
    )
if __name__ == "__main__":
    unittest.main()


def test_ipv6_loopback_server_and_announced_url(tmp_path, monkeypatch, capsys):
    from continuous_assurance._tools.visualizers.core.cli import serve
    from http.client import HTTPConnection

    class IPv6Server(VisualizerServer):
        address_family = socket.AF_INET6

    application = VisualizerApplication(tmp_path / 'index.html', (), {}, {'ok': True})
    with IPv6Server(('::1', 0), None, application) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with closing(HTTPConnection('::1', server.server_port, timeout=3)) as connection:
                connection.request('GET', '/api/health')
                response = connection.getresponse()
                assert response.status == 200
                assert response.headers['X-Content-Type-Options'] == 'nosniff'
                assert json.loads(response.read()) == {'ok': True}
        finally:
            server.shutdown()
            thread.join(timeout=5)
        monkeypatch.setattr(server, 'serve_forever', lambda: None)
        assert serve(server, label='Test', repo_root=tmp_path) == 0
        assert f'http://[::1]:{server.server_port}' in capsys.readouterr().out
