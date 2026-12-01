"""Verify browser discovery, bounded process execution, and cleanup with local subprocesses.

Small Python children exercise timeouts and diagnostics without launching Chrome.
Design Explorer smoke suites own real browser integration.
"""

from __future__ import annotations

import os
from pathlib import Path
import sys
import time

import pytest

from browser_smoke_support import browser_executable, capture_dom, run_browser_scenario, RELOAD_TIMEOUT_SECONDS


@pytest.mark.parametrize("configured", [True, False], ids=["override", "discovery"])
@pytest.mark.parametrize("kind", ["missing", "not-executable", "executable"])
def test_browser_selection_checks_file_and_execute_permission(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, configured: bool, kind: str,
) -> None:
    candidate = tmp_path / "chrome"
    if kind != "missing":
        candidate.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        candidate.chmod(0o755 if kind == "executable" else 0o600)
    monkeypatch.delenv("DESIGN_EXPLORER_CHROME", raising=False)
    if configured:
        monkeypatch.setenv("DESIGN_EXPLORER_CHROME", str(candidate))
    if kind == "executable":
        assert browser_executable((str(candidate),)) == str(candidate)
    else:
        with pytest.raises(RuntimeError, match="DESIGN_EXPLORER_CHROME"):
            browser_executable((str(candidate),))


def test_discovery_skips_an_unusable_candidate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("DESIGN_EXPLORER_CHROME", raising=False)
    blocked = tmp_path / "blocked"
    blocked.write_text("not executable", encoding="utf-8")
    assert browser_executable((str(blocked), sys.executable)) == sys.executable


def test_complete_dom_does_not_wait_for_browser_exit(tmp_path: Path) -> None:
    pid_file = tmp_path / "pid"
    script = (
        "import os, pathlib, time; "
        f"pathlib.Path({str(pid_file)!r}).write_text(str(os.getpid())); "
        "print('<html>ready</html>', flush=True); time.sleep(30)"
    )
    started = time.monotonic()
    assert "ready" in capture_dom([sys.executable, "-u", "-c", script], timeout=10)
    assert time.monotonic() - started < 5
    with pytest.raises(ProcessLookupError):
        os.kill(int(pid_file.read_text()), 0)


def test_chunked_dom_and_large_stderr_are_drained() -> None:
    script = (
        "import sys, time; sys.stderr.write('x' * 100000); "
        "print('<html>', end='', flush=True); time.sleep(0.05); "
        "print('ready</html>', flush=True)"
    )
    # Capture completes at the closing tag; print's newline may arrive in a later read.
    assert capture_dom([sys.executable, "-u", "-c", script]).removesuffix("\n") == "<html>ready</html>"


def test_browser_crash_is_rejected_even_with_complete_dom() -> None:
    script = "print('<html>crashed</html>', flush=True); raise SystemExit(7)"
    with pytest.raises(AssertionError, match="Browser exited with 7"):
        capture_dom([sys.executable, "-u", "-c", script])


@pytest.mark.parametrize("script", ["print('<html>partial')", "import time; time.sleep(30)"])
def test_incomplete_or_stalled_render_fails(script: str) -> None:
    with pytest.raises(AssertionError, match="did not serialize a complete DOM"):
        capture_dom([sys.executable, "-u", "-c", script], timeout=0.2)


def test_browser_scenario_supplies_reload_budget_and_reports_failures(tmp_path):
    script = (
        "import os; "
        f"assert os.environ['DESIGN_EXPLORER_RELOAD_TIMEOUT_MS'] == '{RELOAD_TIMEOUT_SECONDS * 1000}'; "
        "print('scenario diagnostic', flush=True); raise SystemExit(7)"
    )
    with pytest.raises(AssertionError, match="scenario diagnostic"):
        run_browser_scenario([sys.executable, "-c", script], cwd=tmp_path)
    run_browser_scenario([sys.executable, "-c", "pass"], cwd=tmp_path)


def test_browser_scenario_timeout_stops_descendants_and_preserves_output(tmp_path):
    stopped = tmp_path / "child-stopped"
    child = (
        "import pathlib, signal, sys, time; "
        f"signal.signal(signal.SIGINT, lambda *_: (pathlib.Path({str(stopped)!r}).touch(), sys.exit(0))); "
        "print('browser ready', flush=True); time.sleep(30)"
    )
    parent = (
        "import subprocess, sys, time; "
        f"subprocess.Popen([sys.executable, '-c', {child!r}]); "
        "print('node diagnostic', file=sys.stderr, flush=True); time.sleep(30)"
    )
    with pytest.raises(AssertionError) as error:
        run_browser_scenario([sys.executable, "-c", parent], cwd=tmp_path, timeout=1)
    assert "exceeded 1s" in str(error.value)
    assert "browser ready" in str(error.value)
    assert "node diagnostic" in str(error.value)
    assert stopped.exists()
