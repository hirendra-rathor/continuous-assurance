"""Qualify the fixed Design Explorer workspace and loopback HTTP boundary.

Real local models exercise overview, missing binding, read-only behavior, retired
routes, and isolated processes. Shared runtime tests own capture qualification.
"""
from pathlib import Path
from http import HTTPStatus
import json
import subprocess
import shutil
from threading import Thread
from urllib.request import Request, urlopen
from urllib.error import HTTPError
import pytest

from tests.lifecycle_test_support import register_fixture

from continuous_assurance_design_explorer.runtime import DesignExplorerRuntime
from continuous_assurance_design_explorer.features.continuous_assurance.api import SYSTEM_ROUTE
from continuous_assurance_design_explorer.config import DesignExplorerConfig
from continuous_assurance_design_explorer.server import create_server, _is_loopback_host
from design_explorer_test_support import REPO_ROOT, running_server, prepare_recorded_source, record_model_validation

def _make_corpus(tmp_path):
    source = tmp_path / "source"
    source.mkdir(parents=True)
    prepare_recorded_source(source)
    shutil.copytree(REPO_ROOT / "modelers/compact/qualification/fixtures/parcel-desk/model", register_fixture(source) / "model")
    _, report = record_model_validation(source)
    assert report["outcome"] == "pass", report
    return source


def test_workspace_is_fixed_and_current_files_need_no_catalog(tmp_path):
    source = _make_corpus(tmp_path)
    before = _run_git(source, "status", "--porcelain")
    runtime = DesignExplorerRuntime(REPO_ROOT, source_root=source)
    result = runtime.continuous_assurance_get(SYSTEM_ROUTE, "")
    assert result.status == 200, result.payload
    assert result.payload["workspace"]["source_root"] == str(source)
    assert result.payload["build_id"]
    assert result.payload["validation"]["inputs"]["systems"][0]["path"] == "model/corpus-context.yaml"
    assert _run_git(source, "status", "--porcelain") == before
    assert not (source / "manifest.yaml").exists()
    assert runtime.continuous_assurance_get(SYSTEM_ROUTE, "repository_id=repo:other&branch=main").status == 400


def test_missing_binding_is_actionable_and_does_not_create_it(tmp_path):
    runtime = DesignExplorerRuntime(REPO_ROOT, source_root=tmp_path)
    result = runtime.continuous_assurance_get(SYSTEM_ROUTE, "")
    assert result.status == 503
    assert "model directory" in result.payload["error"]["message"]
    assert not (tmp_path / ".assurance").exists()


@pytest.mark.parametrize("method,path", [("GET", "/api/design-explorer/catalog"), ("GET", "/api/design-explorer/problems"),
    ("POST", "/api/design-explorer/configuration"), ("POST", "/api/design-explorer/selection"), ("GET", "/problems/")])
def test_catalog_and_instance_inventory_routes_are_retired(tmp_path, method, path):
    runtime = DesignExplorerRuntime(REPO_ROOT, source_root=tmp_path)
    with running_server(runtime=runtime) as base:
        with pytest.raises(HTTPError) as error:
            base.client.open(path, data=b"{}" if method == "POST" else None, method=method)
        assert error.value.code == 404


def _run_git(root: Path, *arguments: str) -> str:
    completed = subprocess.run(
        ("git", "-C", str(root), *arguments),
        check=True,
        capture_output=True,
        text=True,
    )
    return completed.stdout.strip()


@pytest.mark.parametrize(
    ("host", "expected"),
    (
        ("127.0.0.1", True),
        ("::1", False),
        ("localhost", True),
        ("0.0.0.0", False),
    ),
)
def test_design_explorer_host_is_loopback_only(host: str, expected: bool) -> None:
    assert _is_loopback_host(host) is expected


def test_server_rejects_non_loopback_bind_without_opening_socket(
    tmp_path: Path,
) -> None:
    runtime = DesignExplorerRuntime(
        REPO_ROOT, source_root=tmp_path,
    )

    with pytest.raises(ValueError, match="loopback"):
        create_server("0.0.0.0", 0, DesignExplorerConfig.load(REPO_ROOT), runtime)


@pytest.mark.parametrize("method", ("PUT", "PATCH", "DELETE"))
def test_server_preserves_continuous_assurance_error_contract_for_mutations(
    method: str,
    tmp_path: Path,
) -> None:
    runtime = DesignExplorerRuntime(
        REPO_ROOT, source_root=tmp_path,
    )
    server = create_server("127.0.0.1", 0, DesignExplorerConfig.load(REPO_ROOT), runtime)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    origin = f"http://127.0.0.1:{server.server_address[1]}"
    request = Request(
        f"{origin}{SYSTEM_ROUTE}",
        data=b"{}",
        headers={"Content-Type": "application/json"},
        method=method,
    )
    try:
        with pytest.raises(HTTPError) as caught:
            urlopen(request)
        payload = json.loads(caught.value.read())

        assert caught.value.code == HTTPStatus.METHOD_NOT_ALLOWED
        assert caught.value.headers["Allow"] == "GET"
        assert payload["kind"] == "continuous-assurance-api-error"
        assert payload["error"]["code"] == "invalid-request"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


@pytest.mark.parametrize(
    ("method", "path"),
    (
        ("GET", "/api/design-explorer/catalog"),
        ("POST", "/api/design-explorer/reload"),
    ),
)
def test_server_rejects_non_loopback_host_header(
    method: str,
    path: str,
    tmp_path: Path,
) -> None:
    runtime = DesignExplorerRuntime(
        REPO_ROOT, source_root=tmp_path,
    )
    server = create_server("127.0.0.1", 0, DesignExplorerConfig.load(REPO_ROOT), runtime)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    origin = f"http://127.0.0.1:{server.server_address[1]}"
    request = Request(
        f"{origin}{path}",
        data=b"{}" if method == "POST" else None,
        headers={
            "Content-Type": "application/json",
            "Host": "design-explorer.example",
        },
        method=method,
    )
    try:
        with pytest.raises(HTTPError) as caught:
            urlopen(request)

        assert caught.value.code == HTTPStatus.FORBIDDEN
        error = json.loads(caught.value.read())["error"]
        assert "loopback Host" in (error["message"] if isinstance(error, dict) else error)
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_instances_have_independent_ports_and_snapshot_state(tmp_path):
    sources = [_make_corpus(tmp_path / name) for name in ("one", "two")]
    runtimes = [DesignExplorerRuntime(REPO_ROOT, source_root=source) for source in sources]
    first = create_server("127.0.0.1", 0, DesignExplorerConfig.load(REPO_ROOT), runtimes[0], allow_port_fallback=False)
    second = create_server("127.0.0.1", first.server_address[1], DesignExplorerConfig.load(REPO_ROOT), runtimes[1])
    try:
        assert first.server_address[1] != second.server_address[1]
        original = [runtime.snapshots.load() for runtime in runtimes]
        assert original[0].id != original[1].id
        runtimes[0].reload_model()
        assert runtimes[0].snapshots.load().id != original[0].id
        assert runtimes[1].snapshots.load() is original[1]
        assert runtimes[0].workspace.source_root == sources[0]
        assert runtimes[1].workspace.source_root == sources[1]
    finally:
        second.server_close()
        first.server_close()
