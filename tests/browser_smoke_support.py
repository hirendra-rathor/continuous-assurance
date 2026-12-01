"""Browser discovery, DOM capture, and subprocess cleanup for browser tests.

Design Explorer corpus scenarios share a Reload allowance and a longer process limit.
Timed-out scenarios retain their output and signal Node to close its browser.
"""

from __future__ import annotations

import os
from pathlib import Path
import selectors
import signal
from shutil import which
import subprocess
import tempfile
import time


RELOAD_TIMEOUT_SECONDS = 90
# Reserve three minutes for launch, other navigation, assertions, and teardown.
CORPUS_BROWSER_TIMEOUT_SECONDS = RELOAD_TIMEOUT_SECONDS + 180


def run_browser_scenario(command: list[str], *, cwd: Path,
                         timeout: float = CORPUS_BROWSER_TIMEOUT_SECONDS) -> None:
    """Give Puppeteer its shutdown signal before forcing a stalled driver to exit."""
    process = subprocess.Popen(
        command, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True, start_new_session=True,
        env={**os.environ, "DESIGN_EXPLORER_RELOAD_TIMEOUT_MS": str(RELOAD_TIMEOUT_SECONDS * 1000)},
    )
    try:
        output, errors = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        # Puppeteer handles SIGINT by killing its separate Chrome process group.
        # SIGKILL alone would bypass that handler and leave the browser alive.
        try:
            os.killpg(process.pid, signal.SIGINT)
        except ProcessLookupError:
            pass
        try:
            output, errors = process.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            output, errors = process.communicate()
        raise AssertionError(f"Browser scenario exceeded {timeout}s.\n{output}{errors}") from None
    assert process.returncode == 0, output + errors


def browser_executable(candidates: tuple[str | None, ...] | None = None) -> str:
    configured = os.environ.get("DESIGN_EXPLORER_CHROME")
    if configured is not None:
        if not Path(configured).is_file() or not os.access(configured, os.X_OK):
            raise RuntimeError(
                "DESIGN_EXPLORER_CHROME does not identify an executable file: "
                f"{configured!r}"
            )
        return configured
    if candidates is None:
        candidates = (
            which("google-chrome"),
            which("chromium"),
            which("chromium-browser"),
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        )
    for candidate in candidates:
        if candidate and Path(candidate).is_file() and os.access(candidate, os.X_OK):
            return candidate
    raise RuntimeError(
        "Chrome or Chromium is required; set DESIGN_EXPLORER_CHROME to its executable"
    )


def capture_dom(command: list[str], *, timeout: float = 30) -> str:
    """Stop a lingering browser after serialization; reject early crashes."""
    output = bytearray()
    complete = False
    stopped_after_render = False
    # Chrome can emit enough stderr to fill a pipe before it writes the DOM.
    with tempfile.TemporaryFile() as errors:
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=errors)
        assert process.stdout is not None
        try:
            deadline = time.monotonic() + timeout
            with selectors.DefaultSelector() as selector:
                selector.register(process.stdout, selectors.EVENT_READ)
                while (remaining := deadline - time.monotonic()) > 0:
                    if not selector.select(remaining):
                        break
                    chunk = os.read(process.stdout.fileno(), 65536)
                    if not chunk:
                        break
                    output.extend(chunk)
                    if output.rstrip().endswith(b"</html>"):
                        complete = True
                        break
            if complete:
                # Observe normal exits and crashes before intentionally stopping
                # Chrome builds that remain alive after --dump-dom completes.
                try:
                    process.wait(timeout=0.2)
                except subprocess.TimeoutExpired:
                    stopped_after_render = True
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
            process.stdout.close()
        errors.seek(0)
        detail = errors.read().decode("utf-8", errors="replace")
    document = output.decode("utf-8")
    assert complete, f"Browser did not serialize a complete DOM within {timeout}s: {detail}"
    if not stopped_after_render:
        assert process.returncode == 0, f"Browser exited with {process.returncode}: {detail}"
    return document
