"""Issue one private launch ticket and one process-local Explorer session."""

from __future__ import annotations

import os
import secrets
import threading
import time
from contextlib import contextmanager
from pathlib import Path

from continuous_assurance.private_workspace import private_directory

LAUNCH_ROUTE = "/launch"
SESSION_ROUTE = "/api/design-explorer/session"
TICKET_LIFETIME = 120
RECOVERY = "Stop Design Explorer with Ctrl+C and run ca browse again to open a new session."


class ExplorerAccess:
    def __init__(self, host: str, port: int):
        self.authority = host if port == 80 else f"{host}:{port}"
        self.origin = f"http://{self.authority}"
        self._lock = threading.Lock()
        self._ticket: str | None = None
        self._expires = 0.0
        self._credential: str | None = None

    @contextmanager
    def launch_file(self):
        with private_directory(prefix="ca-browse-") as directory:
            path = directory / "open-explorer.html"
            with self._lock:
                ticket = secrets.token_urlsafe(32)
                self._ticket = ticket
                self._expires = time.monotonic() + TICKET_LIFETIME
            try:
                _write_launch_file(path, self.origin, ticket)
                yield path
            finally:
                self.revoke()

    def redeem(self, bearer: str) -> str | None:
        with self._lock:
            if time.monotonic() >= self._expires:
                self._ticket = None
            if not _matches(bearer, self._ticket):
                return None
            self._ticket = None
            self._credential = secrets.token_urlsafe(32)
            return self._credential

    def authorized(self, bearer: str) -> bool:
        with self._lock:
            return _matches(bearer, self._credential)

    def revoke(self) -> None:
        with self._lock:
            self._ticket = self._credential = None


def _matches(value: str, expected: str | None) -> bool:
    return expected is not None and value.isascii() and secrets.compare_digest(value, expected)


def _write_launch_file(path: Path, origin: str, ticket: str) -> None:
    # Browser history can retain even a fragment removed with replaceState.
    # A form navigation keeps the ticket out of every URL, including redirects.
    body = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"/><meta name="referrer" content="no-referrer"/>
<title>Open Design Explorer</title></head>
<body><form id="launch" action="{origin}{LAUNCH_ROUTE}#open" method="post" autocomplete="off">
<input type="hidden" name="ticket" value="{ticket}"/><button type="submit">Open Design Explorer</button>
</form><script>document.getElementById("launch").submit()</script></body></html>
"""
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as stream:
        stream.write(body)
