"""Exercise Design Explorer configuration, recovery, and both experiences in Chrome.

Temporary corpora and real HTTP responses cover empty and configured states.
Compact definitions and bounded independent renderer probes cover structured
fields and navigation. A forced Puppeteer timeout verifies cleanup.
The source-distance scenario uses Agent Tools lifecycle fixtures to prepare a
current model before checking its browser presentation.
"""

from __future__ import annotations

from pathlib import Path
import os
import time
import subprocess
import tempfile

from browser_smoke_support import browser_executable, capture_dom, run_browser_scenario
import pytest

from continuous_assurance_design_explorer.runtime import DesignExplorerRuntime
from continuous_assurance_design_explorer.snapshots import SnapshotLoadError
from test_design_explorer_corpus import _make_corpus, _run_git
from tests.toolchain_test_support import shipped_modeler_reference
from design_explorer_test_support import (
    REPO_ROOT,
    record_model_validation,
    compact_config,
    running_server,
)


def _render(browser: str, url: str) -> str:
    with tempfile.TemporaryDirectory(prefix="design-explorer-chrome-") as profile:
        return capture_dom([
            browser,
            "--headless=new",
            "--disable-gpu",
            "--disable-background-networking",
            "--disable-component-update",
            "--disable-extensions",
            "--no-first-run",
            "--no-default-browser-check",
            f"--user-data-dir={profile}",
            "--virtual-time-budget=4000",
            "--dump-dom",
            url,
        ])


@pytest.mark.parametrize("outcome", ["success", "failure"])
def test_snapshot_reload_interaction_and_retained_status(tmp_path, monkeypatch, outcome):
    runtime = DesignExplorerRuntime(REPO_ROOT, source_root=_make_corpus(tmp_path))
    if outcome == "failure":
        def fail():
            raise SnapshotLoadError("fixture reload failure")
        monkeypatch.setattr(runtime.snapshots, "reload", fail)
    with running_server(runtime=runtime) as explorer:
        result = subprocess.run([
            "node", str(Path(__file__).with_name("snapshot_browser.mjs")),
            explorer.origin + "/", str(explorer.launch_file), browser_executable(), outcome,
        ], cwd=REPO_ROOT, capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stdout + result.stderr


def test_semantic_area_exploration_without_a_corpus(tmp_path):
    runtime = DesignExplorerRuntime(REPO_ROOT, source_root=tmp_path)
    config = compact_config()
    with running_server(config, runtime=runtime) as explorer:
        run_browser_scenario([
            "node", str(Path(__file__).with_name("semantic_area_browser.mjs")),
            explorer.origin, str(explorer.launch_file), browser_executable(), str(tmp_path / "semantic-area-explorer.png"),
        ], cwd=REPO_ROOT, timeout=180)


@pytest.mark.parametrize("area_id", [
    area.id for area in compact_config().definition_catalog.sources.areas
])
def test_semantic_area_graph_layout_without_a_corpus(tmp_path, area_id):
    runtime = DesignExplorerRuntime(REPO_ROOT, source_root=tmp_path)
    config = compact_config()
    with running_server(config, runtime=runtime) as explorer:
        # Each process owns one cold render (up to 90s), plus navigation and layout.
        run_browser_scenario([
            "node", str(Path(__file__).with_name("semantic_area_graph_browser.mjs")),
            explorer.origin, str(explorer.launch_file), browser_executable(), area_id, str(tmp_path / "area-graph.png"),
        ], cwd=REPO_ROOT, timeout=180)


@pytest.mark.parametrize("with_runtime", [False, True])
def test_unconfigured_overview_renders_failure_without_reload_loop(tmp_path, with_runtime):
    runtime = DesignExplorerRuntime(REPO_ROOT, source_root=tmp_path) if with_runtime else None
    with running_server(runtime=runtime) as explorer:
        run_browser_scenario([
            "node", str(Path(__file__).with_name("unconfigured_browser.mjs")),
            explorer.origin + "/", str(explorer.launch_file), browser_executable(),
        ], cwd=REPO_ROOT)


def test_compact_catalog_identifies_package_and_opens_area(tmp_path):
    with running_server() as explorer:
        run_browser_scenario([
            "node", str(Path(__file__).with_name("compact_area_browser.mjs")),
            explorer.origin, str(explorer.launch_file), browser_executable(), str(tmp_path / "compact-area.png"),
            str(shipped_modeler_reference()["revision"]),
        ], cwd=REPO_ROOT)


def test_private_launch_refresh_new_tab_and_recovery_in_chrome(tmp_path, monkeypatch, capsys):
    import sqlite3
    from contextlib import closing
    from xml.etree import ElementTree
    from continuous_assurance_design_explorer.access import ExplorerAccess
    from continuous_assurance_design_explorer.server import DesignExplorerRequestHandler

    origins = []
    credentials = []
    redeem = ExplorerAccess.redeem
    def record_redemption(access, value):
        credential = redeem(access, value)
        if credential:
            credentials.append(credential)
        return credential
    monkeypatch.setattr(ExplorerAccess, "redeem", record_redemption)

    targets = []
    check_context = DesignExplorerRequestHandler._browser_context_allowed
    def record_target(handler):
        targets.append(handler.path)
        if handler.command == "POST":
            origins.append((handler.path, handler.headers.get("Origin")))
        return check_context(handler)
    monkeypatch.setattr(DesignExplorerRequestHandler, "_browser_context_allowed", record_target)
    runtime = DesignExplorerRuntime(REPO_ROOT, source_root=_make_corpus(tmp_path))
    with running_server(runtime=runtime) as explorer, tempfile.TemporaryDirectory() as profile:
        ticket = ElementTree.parse(explorer.launch_file).find(".//input[@name='ticket']").attrib["value"]
        run_browser_scenario([
            "node", str(Path(__file__).with_name("browser_session_checks.mjs")),
            explorer.origin, str(explorer.launch_file), browser_executable(), profile,
        ], cwd=REPO_ROOT)
        with closing(sqlite3.connect(Path(profile) / "Default" / "History")) as history:
            stored_urls = [url for (url,) in history.execute("SELECT url FROM urls")]
    assert ("/launch", "null") in origins
    assert ("/api/design-explorer/session", explorer.origin) in origins
    assert ("/api/design-explorer/reload", explorer.origin) in origins
    assert len(credentials) == 1 and any(url.startswith(explorer.origin) for url in stored_urls)
    assert "/api/design-explorer/session" in targets and all("#" not in target for target in targets)
    observations = [*stored_urls, *targets, capsys.readouterr().err]
    assert all(secret not in value for secret in (ticket, *credentials) for value in observations)


def test_browser_scenario_timeout_closes_chrome(tmp_path):
    pid_file = tmp_path / "chrome.pid"
    script = """
import { launch } from 'puppeteer';
import { writeFileSync } from 'node:fs';
const browser = await launch({ executablePath: process.argv[1], headless: true });
writeFileSync(process.argv[2], String(browser.process().pid));
await new Promise(() => {});
"""
    with pytest.raises(AssertionError, match="Browser scenario exceeded"):
        run_browser_scenario([
            "node", "--input-type=module", "-e", script,
            browser_executable(), str(pid_file),
        ], cwd=REPO_ROOT, timeout=5)
    pid = int(pid_file.read_text())
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return
        time.sleep(0.05)
    # The test owns this process and must clean it up even if qualification fails.
    os.kill(pid, 9)
    pytest.fail("Chrome survived the browser scenario timeout")


def test_default_empty_state_in_a_real_browser(tmp_path):
    runtime = DesignExplorerRuntime(REPO_ROOT, source_root=tmp_path)
    with running_server(runtime=runtime) as base:
        page = _render(browser_executable(), base.launch_file.as_uri())
    assert "request-failure" in page and "model directory" in page
    assert "Choose a repository" not in page


def test_source_workspace_opens_the_overview(tmp_path, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from queue import Queue
    from continuous_assurance_design_explorer import launch, server

    # Stand in for the OS file association, using a disposable Chrome profile.
    opened = Queue()
    monkeypatch.setattr(launch, "open_desktop", opened.put)
    monkeypatch.chdir(_make_corpus(tmp_path))

    def browse_until_rendered(http, *, open_browser):
        with ThreadPoolExecutor(max_workers=1) as workers:
            serving = workers.submit(launch.serve, http, open_browser=open_browser)
            try:
                path = opened.get(timeout=15)
                page = _render(browser_executable(), path.as_uri())
                assert "System overview" in page and "Reload model" not in page
                assert "Graph details" in page and "Git commit used for this graph" in page
            finally:
                if not serving.done():
                    http.shutdown()
            assert serving.result(timeout=10) == 0 and not path.parent.exists()
        return 0

    monkeypatch.setattr(server, "serve", browse_until_rendered)
    assert server.main([]) == 0


def test_source_commit_distance_in_a_real_browser(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(REPO_ROOT / "apps/agent-tools/tests"))
    from tests.lifecycle_test_support import prepare_model, git
    from tests.lifecycle_test_support import finish_group
    from test_source_status import commit

    model = prepare_model(tmp_path)
    finish_group(model, "state-and-subsystem")
    git(model.source, "config", "user.name", "Design Explorer Test")
    git(model.source, "config", "user.email", "test@example.invalid")
    for index in range(10):
        commit(model.source, f"Source advance {index}")
    runtime = DesignExplorerRuntime(REPO_ROOT, source_root=model.source)
    with running_server(runtime=runtime) as explorer:
        run_browser_scenario([
            "node", str(Path(__file__).with_name("snapshot_browser.mjs")),
            explorer.origin, str(explorer.launch_file), browser_executable(), "success", "10",
        ], cwd=REPO_ROOT)


def test_browser_distinguishes_an_imported_pass_from_local_verification(tmp_path, monkeypatch):
    source = _make_corpus(tmp_path)
    from tests.lifecycle_test_support import private_receipts
    private_receipts(monkeypatch, tmp_path / "fresh-operator")
    runtime = DesignExplorerRuntime(REPO_ROOT, source_root=source)
    with running_server(runtime=runtime) as explorer:
        result = subprocess.run([
            "node", str(Path(__file__).with_name("snapshot_browser.mjs")),
            explorer.origin + "/", str(explorer.launch_file), browser_executable(), "success", "", "unverified",
        ], cwd=REPO_ROOT, capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stdout + result.stderr
