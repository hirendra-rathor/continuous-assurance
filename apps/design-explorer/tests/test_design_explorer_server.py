"""Integration tests of Design Explorer HTTP routes, assets, and request failures."""

from __future__ import annotations

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from http.client import HTTPConnection
import json
import subprocess
import sys

import pytest
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from xml.etree import ElementTree

from continuous_assurance_design_explorer.config import DesignExplorerConfig
from continuous_assurance_design_explorer.runtime import DesignExplorerRuntime
from tests.toolchain_test_support import shipped_modeler_reference
from continuous_assurance_design_explorer.server import APPLICATION
from design_explorer_test_support import (
    REPO_ROOT,
    compact_config,
    running_server,
)


def _get(base_url, path: str, *, timeout: float = 10) -> tuple[int, str, dict[str, str]]:
    try:
        with base_url.client.open(path, headers={"Accept": "application/json"}, timeout=timeout) as response:
            return (
                response.status,
                response.read().decode("utf-8"),
                dict(response.headers.items()),
            )
    except HTTPError as error:
        return (
            error.code,
            error.read().decode("utf-8"),
            dict(error.headers.items()),
        )


def _json(base_url, path: str, *, timeout: float = 10) -> tuple[int, object]:
    status, body, _ = _get(base_url, path, timeout=timeout)
    return status, json.loads(body)


def test_http_definitions_and_pages_use_the_selected_package() -> None:
    config = DesignExplorerConfig.load(REPO_ROOT)
    with running_server(config) as base_url:
        # The first request loads all maintained area definitions. Allow cold
        # loading on shared CI runners before asserting the HTTP payload.
        status, areas = _json(base_url, "/api/design-explorer/semantic-areas", timeout=60)
        assert status == 200
        assert areas["kind"] == "design-explorer-semantic-area-catalog"
        assert all(area["available"] for area in areas["areas"])
        assert areas["modeler"] == shipped_modeler_reference()
        prefix = "area:"
        area_ids = [prefix + name for name in (
            "domain", "architecture", "subsystem-design",
            "subsystem-interfaces", "state-management", "verification",
        )]
        assert [area["id"] for area in areas["areas"]] == area_ids
        assert areas["stats"] == {
            "area_count": len(area_ids),
            "available_area_count": len(area_ids),
        }
        definition_ids = set(area_ids)
        for area in areas["areas"]:
            assert _get(base_url, area["href"])[0] == 200
            status, explanations = _json(base_url, "/api/design-explorer/semantic-areas/graphs?area_id=" + area["id"])
            assert status == 200 and explanations["diagnostics"] == []
            for explanation in explanations["graphs"]:
                for basis in explanation["basis"]:
                    assert _get(base_url, basis["href"])[0] == 200
            for facet in area["definition"]["facet_kinds"]:
                definition_ids.add(facet["id"])
                definition_ids.update(aspect["id"] for aspect in facet["aspects"])
        unavailable = "area:unavailable"
        assert _get(base_url, f"/semantic-areas/{unavailable}/")[0] == 404

        status, problems = _json(base_url, "/api/design-explorer/problems")
        assert status == 404

        status, graph = _json(base_url, "/api/semantic-model/graph")
        assert status == 200
        assert [area["id"] for area in graph["areas"]] == area_ids
        assert len(graph["nodes"]) == len(definition_ids)
        assert {node["id"] for node in graph["nodes"]} == definition_ids
        assert graph["edges"]

        status, review = _json(
            base_url,
            "/api/semantic-model/review-document",
        )
        assert status == 200
        assert len(review["graph"]["nodes"]) == len(definition_ids)
        assert review["graph"]["edges"]


def test_unconfigured_continuous_assurance_has_a_stable_unavailable_result(tmp_path) -> None:
    runtime = DesignExplorerRuntime(REPO_ROOT, source_root=tmp_path)
    with running_server(runtime=runtime) as base_url:
        status, payload = _json(
            base_url,
            "/api/design-explorer/continuous-assurance/system"
            ,
        )

    assert status == 503
    assert payload["kind"] == "continuous-assurance-api-error"
    assert payload["error"]["code"] == "snapshot-unavailable"
    assert "model directory" in payload["error"]["message"]


def test_retired_routes_and_assets_are_absent_from_the_application() -> None:
    with running_server(DesignExplorerConfig.load(REPO_ROOT)) as base_url:
        for path in (
            "/modeling-foundations",
            "/modeling-foundations/",
            "/api/design-explorer/navigation",
            "/assets/design-explorer/index.html",
            "/assets/design-explorer/navigation.js",
            "/continuous-assurance/model-item/",
            "/api/design-explorer/continuous-assurance/model-item?snapshot_id=old&model_item_id=old",
            "/assets/continuous-assurance/views/model-item.mjs",
            "/assets/continuous-assurance/views/system.mjs",
            "/assets/semantic-model/provenance.js",
        ):
            status, _, _ = _get(base_url, path)
            assert status == 404, path


def test_shell_pages_and_active_static_assets_are_served() -> None:
    with running_server(DesignExplorerConfig.load(REPO_ROOT)) as base_url:
        for path, marker in (
            ("/", "Design Explorer"),
            ("/continuous-assurance/", "Design Explorer"),
            ("/semantic-areas/", "Design vocabulary"),
            ("/assets/design-explorer/design-explorer.css", ".page-shell"),
        ):
            status, body, headers = _get(base_url, path)
            assert status == 200
            assert marker in body
            assert "default-src 'self'" in headers["Content-Security-Policy"]


def test_unknown_semantic_and_problem_id_pages_fail_closed() -> None:
    with running_server(DesignExplorerConfig.load(REPO_ROOT)) as base_url:
        for path in ("/semantic-areas/missing/", "/problems/missing/"):
            status, payload = _json(base_url, path)
            assert status == 404
            assert payload == {"error": "Not found"}


def _request_json(base, path, *, method="GET", body=None, headers=None):
    try:
        response = base.client.open(path, method=method, data=body,
                                    headers={"Content-Type": "application/json", **(headers or {})})
    except HTTPError as error:
        response = error
    with response:
        return response.status, json.load(response), dict(response.headers.items())


def test_definition_queries_and_responses_obey_the_published_contract(tmp_path, monkeypatch):
    from types import SimpleNamespace
    config = DesignExplorerConfig.load(REPO_ROOT)
    runtime = DesignExplorerRuntime(REPO_ROOT, source_root=tmp_path)
    route = "/api/semantic-areas/definitions"
    with running_server(config, runtime) as base:
        for query in ("area_id=NOT%20A%20PATTERN", "area_id=%ff", "area_id=%ZZ",
                      "area_id=area:domain&area_id=area:architecture", "unknown=value", "version=1"):
            status, _, _ = _request_json(base, route + "?" + query)
            assert status == 400, query
        assert _request_json(base, route + "?area_id=area:domain")[0] == 200
        monkeypatch.setattr(DesignExplorerConfig, "definition_catalog",
                            property(lambda self: SimpleNamespace(to_dict=lambda **kwargs: {})))
        status, payload, _ = _request_json(base, route)
        assert status == 500 and payload == {"error": "Invalid visualizer response"}


def test_workspace_and_reload_return_checked_responses_and_coded_errors(tmp_path, monkeypatch):
    runtime = DesignExplorerRuntime(REPO_ROOT, source_root=tmp_path)
    with running_server(runtime=runtime) as base:
        status, payload, _ = _request_json(base, "/api/design-explorer/workspace")
        assert status == 200 and payload["configuration_error"]
        assert payload["source_root"] == str(tmp_path) and "model_root" not in payload
        status, payload, _ = _request_json(base, "/api/design-explorer/reload", method="POST", body=b"{}")
        assert status == 503 and payload["error"]["code"] == "reload-failed"
        for route, method, body in [("workspace", "GET", None), ("reload", "POST", b"{}")]:
            status, payload, _ = _request_json(base, "/api/design-explorer/" + route + "?unknown=value", method=method, body=body)
            assert status == 400 and payload["error"]["code"] == "invalid-request"
        monkeypatch.setattr(runtime, "workspace_payload", lambda: {"source_root": "invalid context"})
        assert _request_json(base, "/api/design-explorer/workspace")[0] == 500
        monkeypatch.setattr(runtime, "reload_model", lambda: {"source_root": "invalid context"})
        status, payload, _ = _request_json(base, "/api/design-explorer/reload", method="POST", body=b"{}")
        assert status == 500 and payload["error"]["code"] == "invalid-response"


def test_malformed_reload_bodies_fail_before_reloading(tmp_path, monkeypatch):
    runtime = DesignExplorerRuntime(REPO_ROOT, source_root=tmp_path)
    monkeypatch.setattr(runtime, "reload_model", lambda: pytest.fail("Invalid input cannot trigger Reload"))
    with running_server(runtime=runtime) as base:
        for body in (b"[" * 16384, b'{"x":' * 2000, b"\xff", b"[]", b'{"source_root":"other"}',
                     b'{"x":' + b"1" * 4301 + b"}", b" " * 16385):
            status, payload, _ = _request_json(base, "/api/design-explorer/reload", method="POST", body=body)
            assert status == 400 and payload["error"]["code"] == "invalid-request"


def test_methods_and_host_rejection_use_each_routes_contract(tmp_path):
    runtime = DesignExplorerRuntime(REPO_ROOT, source_root=tmp_path)
    with running_server(runtime=runtime) as base:
        for route, method, allowed in [("/api/design-explorer/reload", "GET", "POST"),
                                       ("/api/design-explorer/reload", "DELETE", "POST"),
                                       ("/api/design-explorer/workspace", "POST", "GET"),
                                       ("/assets/design-explorer/design-explorer.css", "POST", "GET"),
                                       ("/api/semantic-areas/definitions", "PUT", "GET"),
                                       ("/api/design-explorer/continuous-assurance/system", "OPTIONS", "GET")]:
            status, _, headers = _request_json(base, route, method=method)
            assert status == 405 and headers["Allow"] == allowed, (route, method)
        for route in ("/api/design-explorer/continuous-assurance/system", "/api/design-explorer/workspace", "/api/design-explorer/reload"):
            status, payload, _ = _request_json(base, route, headers={"Host": "remote.example"})
            assert status == 403 and payload["error"]["code"] == "forbidden"
        status, payload, headers = _request_json(base, "/api/design-explorer/continuous-assurance/absent", method="POST")
        assert status == 404 and payload["error"]["code"] == "resource-not-found" and "Allow" not in headers


def test_overlong_asset_names_return_not_found_without_terminating_requests(tmp_path):
    runtime = DesignExplorerRuntime(REPO_ROOT, source_root=tmp_path)
    with running_server(runtime=runtime) as base:
        for mount in APPLICATION.static_mounts:
            assert _request_json(base, mount.prefix + "a" * 256 + ".css")[0] == 404
        status, health, _ = _request_json(base, "/api/health")
        assert status == 200
        assert health["kind"] == "continuous-assurance-design-explorer"


@pytest.mark.parametrize("route", ["definition", "page", "reload"])
def test_unexpected_route_failures_log_the_cause_and_sanitize_the_response(tmp_path, monkeypatch, caplog, route):
    from continuous_assurance_design_explorer import server
    runtime = DesignExplorerRuntime(REPO_ROOT, source_root=tmp_path)
    def fail(*args, **kwargs):
        raise RuntimeError("PRIVATE-ROUTE-CAUSE")
    if route == "definition":
        monkeypatch.setattr(server, "validate_payload", fail)
        path, method, body = "/api/semantic-areas/definitions", "GET", None
    elif route == "page":
        monkeypatch.setattr(server, "_dynamic_page", fail)
        path, method, body = "/semantic-areas/area:domain/", "GET", None
    else:
        monkeypatch.setattr(runtime, "reload_model", fail)
        path, method, body = "/api/design-explorer/reload", "POST", b"{}"
    with running_server(runtime=runtime) as base:
        status, payload, _ = _request_json(base, path, method=method, body=body)
    assert status == 500 and "PRIVATE-ROUTE-CAUSE" not in json.dumps(payload)
    assert "PRIVATE-ROUTE-CAUSE" in caplog.text
    assert any(record.exc_info and path in record.message for record in caplog.records)


def test_rejected_requests_never_read_a_model_or_render_a_diagram(tmp_path, monkeypatch):
    from continuous_assurance_design_explorer import server
    from continuous_assurance_design_explorer.features.continuous_assurance import reading_content
    from continuous_assurance_design_explorer.features.semantic_areas import explanation_graphs

    calls = Counter()

    def count(operation):
        def unexpected(*args, **kwargs):
            calls[operation] += 1
            raise AssertionError(operation)
        return unexpected

    runtime = DesignExplorerRuntime(REPO_ROOT, source_root=tmp_path)
    config = compact_config()
    with running_server(config, runtime) as explorer:
        client = explorer.client
        monkeypatch.setattr(server, "_dynamic_page", count("area lookup"))
        monkeypatch.setattr(DesignExplorerConfig, "definition_catalog", property(count("definition load")))
        monkeypatch.setattr(runtime, "workspace_payload", count("workspace metadata"))
        monkeypatch.setattr(runtime.snapshots, "load_capture", count("model load"))
        monkeypatch.setattr(runtime.snapshots, "reader", count("model reader"))
        monkeypatch.setattr(runtime, "reload_model", count("reload"))
        monkeypatch.setattr(reading_content.ReadingContent, "diagram", count("model render"))
        monkeypatch.setattr(explanation_graphs.ExplanationGraphs, "diagram", count("definition render"))

        routes = {**dict.fromkeys(server.CONTINUOUS_ASSURANCE_ROUTES | set(server.APPLICATION.routes), "GET"),
                  "/semantic-areas/area:fixture/": "GET", "/api/health": "GET",
                  server.WORKSPACE_ROUTE: "GET", server.RELOAD_ROUTE: "POST"}
        routes["/api/design-explorer/continuous-assurance/diagram?diagram_id=fixture&snapshot_id=fixture"] = "GET"
        routes["/api/design-explorer/semantic-areas/graph?area_id=area:fixture&graph_id=fixture"] = "GET"
        for route, method in routes.items():
            for headers, status in [
                ({}, 401),
                ({"Authorization": "Bearer unrelated-fixture"}, 401),
                ({"Origin": "https://example.test"}, 403),
                ({"Sec-Fetch-Site": "same-site"}, 403),
                ({"Sec-Fetch-Site": "cross-site"}, 403),
                ({"Host": "localhost:" + str(urlsplit(explorer.origin).port)}, 403),
            ]:
                with pytest.raises(HTTPError) as rejected:
                    if status == 403:
                        client.open(route, method=method, headers=headers)
                    else:
                        urlopen(Request(explorer.origin + route, method=method, headers=headers))
                assert rejected.value.code == status, route
                assert rejected.value.headers["Cross-Origin-Resource-Policy"] == "same-origin"
                assert str(tmp_path) not in rejected.value.read().decode()
        # A browser can navigate to fixed HTML for either area. Membership and
        # workspace identity are resolved only by subsequent authorized requests.
        pages = []
        for area in ("area:domain", "area:fixture"):
            request = Request(explorer.origin + "/semantic-areas/" + area + "/",
                              headers={"Sec-Fetch-Mode": "navigate"})
            with urlopen(request) as response:
                pages.append(response.read())
        assert pages[0] == pages[1] and str(tmp_path).encode() not in pages[0]
        assert calls == {}


def test_file_navigation_relays_only_its_submitted_ticket():
    form = {"Origin": "null", "Sec-Fetch-Mode": "navigate", "Sec-Fetch-Dest": "document"}
    ticket = "a" * 43
    data = ("ticket=" + ticket).encode()
    with running_server() as explorer:
        url = explorer.origin + "/launch"
        with urlopen(Request(url, data=data, headers=form)) as response:
            assert response.headers["Cache-Control"] == "no-store"
            assert response.headers["Cross-Origin-Resource-Policy"] == "same-origin"
            assert f'data-launch-ticket="{ticket}"'.encode() in response.read()
        for body, headers, status in [
            (data, {}, 403),
            (data, {**form, "Origin": "https://example.test"}, 403),
            (data, {**form, "Sec-Fetch-Mode": "cors"}, 403),
            (data, {**form, "Sec-Fetch-Dest": "iframe"}, 403),
            (b"ticket=short", form, 400),
            (b"missing" + b"a" * 43, form, 400),
            (data, {**form, "Content-Type": "text/plain"}, 400),
        ]:
            with pytest.raises(HTTPError) as rejected:
                urlopen(Request(url, data=body, headers=headers))
            assert rejected.value.code == status
            assert ticket.encode() not in rejected.value.read()
        # The page can relay an input, but only a ticket issued by this server
        # can create a session. Its real ticket has not been consumed.
        with pytest.raises(HTTPError) as invalid:
            urlopen(Request(explorer.origin + "/api/design-explorer/session", method="POST",
                            headers={"Origin": explorer.origin, "Authorization": "Bearer " + ticket}))
        assert invalid.value.code == 401
        with explorer.client.open("/api/health") as response:
            assert response.status == 200


def test_one_ticket_redeems_once_and_only_on_its_origin(tmp_path):
    from continuous_assurance_design_explorer.access import SESSION_ROUTE

    with running_server(runtime=DesignExplorerRuntime(REPO_ROOT, source_root=tmp_path)) as explorer:
        ticket = ElementTree.parse(explorer.launch_file).find(".//input[@name='ticket']").attrib["value"]
        headers = {"Authorization": "Bearer " + ticket}
        def exchange(extra_headers=None):
            request = Request(explorer.origin + SESSION_ROUTE, method="POST", headers=headers | (extra_headers or {}))
            try:
                with urlopen(request) as response:
                    return response.status, json.load(response)["credential"]
            except HTTPError as error:
                return error.code, None

        for target, data in [(SESSION_ROUTE + "?unused=fixture", b""), (SESSION_ROUTE, b"{}")]:
            with pytest.raises(HTTPError) as invalid:
                urlopen(Request(explorer.origin + target, method="POST", data=data, headers=headers))
            assert invalid.value.code == 400 and json.load(invalid.value)["error"]["code"] == "invalid-request"
        assert exchange({"Origin": "null"}) == (403, None)
        assert exchange({"Sec-Fetch-Site": "same-site"}) == (403, None)
        with pytest.raises(HTTPError) as rejected:
            urlopen(Request(explorer.origin + "/api/health", headers=headers))
        assert rejected.value.code == 401
        with ThreadPoolExecutor(4) as pool:
            results = list(pool.map(lambda _: exchange(), range(4)))
        assert sorted(code for code, _ in results) == [200, 401, 401, 401]
        credential = next(value for _, value in results if value)
        assert credential != ticket
        auth = {"Authorization": "Bearer " + credential, "Origin": explorer.origin, "Sec-Fetch-Site": "same-origin"}
        with urlopen(Request(explorer.origin + "/api/health", headers=auth)) as response:
            assert response.status == 200
        with closing(HTTPConnection(urlsplit(explorer.origin).netloc, timeout=3)) as connection:
            for key in ("Authorization", "Origin", "Sec-Fetch-Site"):
                connection.putrequest("GET", "/api/health")
                for name, value in auth.items():
                    connection.putheader(name, value)
                connection.putheader(key, auth[key])
                connection.endheaders()
                with connection.getresponse() as response:
                    assert response.status == (401 if key == "Authorization" else 403)
                    response.read()
        with running_server() as other:
            with pytest.raises(HTTPError) as wrong_server:
                urlopen(Request(other.origin + "/api/health", headers={"Authorization": "Bearer " + credential}))
            assert wrong_server.value.code == 401


def test_restart_on_the_same_origin_revokes_the_previous_session():
    with running_server() as original:
        client = original.client
        port = urlsplit(original.origin).port
    with running_server(port=port) as replacement:
        assert replacement.origin == original.origin
        with pytest.raises(HTTPError) as revoked:
            client.open("/api/health")
        assert revoked.value.code == 401
        with replacement.client.open("/api/health") as response:
            assert response.status == 200


def test_expired_ticket_cannot_start_a_session(tmp_path, monkeypatch):
    from continuous_assurance_design_explorer import access
    monkeypatch.setattr(access, "TICKET_LIFETIME", 0)
    with running_server(runtime=DesignExplorerRuntime(REPO_ROOT, source_root=tmp_path)) as explorer:
        with pytest.raises(HTTPError) as rejected:
            _ = explorer.client
        assert rejected.value.code == 401
        assert "ca browse" in rejected.value.read().decode()


@pytest.mark.unit
@pytest.mark.parametrize("args", [["--host", "::1"], ["--port", "-1"], ["--port", "65536"]])
def test_startup_rejects_unsupported_addresses_before_runtime_construction(monkeypatch, args, capsys):
    from continuous_assurance_design_explorer import server
    monkeypatch.setattr(server, "DesignExplorerRuntime", lambda *a, **k: pytest.fail("Invalid startup configuration"))
    with pytest.raises(SystemExit) as error:
        server.main(args)
    assert error.value.code == 2 and "Traceback" not in capsys.readouterr().err


@pytest.mark.unit
@pytest.mark.parametrize("failure", [OSError("Address already in use"), OverflowError("invalid port")])
def test_startup_bind_failures_have_one_line_diagnostics(tmp_path, monkeypatch, capsys, failure):
    from continuous_assurance_design_explorer import server
    def fail(*args, **kwargs):
        raise failure
    monkeypatch.setattr(server, "create_server", fail)
    assert server.main(["--source-root", str(tmp_path)]) == 2
    error = capsys.readouterr().err
    assert error.startswith("Design Explorer could not start:") and error.count("\n") == 1


@pytest.mark.unit
def test_port_fallback_stops_at_the_largest_legal_port(tmp_path, monkeypatch):
    import errno
    from continuous_assurance_design_explorer import server
    attempts = []
    def occupied(address, *args):
        attempts.append(address)
        raise OSError(errno.EADDRINUSE, "occupied")
    monkeypatch.setattr(server, "DesignExplorerServer", occupied)
    runtime = DesignExplorerRuntime(REPO_ROOT, source_root=tmp_path)
    with pytest.raises(OSError, match="65535"):
        server.create_server("127.0.0.1", 65535, DesignExplorerConfig.load(REPO_ROOT), runtime)
    assert attempts == [("127.0.0.1", 65535)]


@pytest.mark.parametrize("selection, expected", [("help", 0), ("explicit", 0), ("default", 2)])
def test_deleted_working_directory_does_not_break_help_or_explicit_source(tmp_path, selection, expected):
    args = {"help": ["--help"], "explicit": ["--source-root", str(tmp_path), "--port", "0"], "default": []}[selection]
    directory = tmp_path / "deleted"
    directory.mkdir()
    code = f'''
import os
from continuous_assurance_design_explorer import server

def stop(server, **kwargs):
    server.server_close()
    return 0
server.serve = stop
os.chdir({str(directory)!r})
os.rmdir({str(directory)!r})
raise SystemExit(server.main({args!r}))
'''
    result = subprocess.run([sys.executable, "-c", code], cwd=REPO_ROOT, capture_output=True, text=True, timeout=30)
    assert result.returncode == expected, result.stderr
    assert "Traceback" not in result.stderr
    if selection == "default":
        assert result.stderr.startswith("Design Explorer could not start:")
