"""Create a disposable child-process workspace inaccessible to other local users."""

from collections.abc import Iterator
from contextlib import contextmanager
import os
from pathlib import Path
import re
import shutil
import tempfile
import time

from .protected_state import UnsafeState, trusted_directory


def _remove(directory):
    # Closing a Windows job terminates its descendants asynchronously. Their
    # file handles can briefly deny deletion after the direct child exits.
    deadline = time.monotonic() + 3
    while True:
        try:
            shutil.rmtree(directory)
            return
        except OSError as exc:
            if getattr(exc, "winerror", None) not in (32, 33) or time.monotonic() >= deadline:
                raise
            time.sleep(0.05)


def create_private_directory(*, prefix: str) -> Path:
    """Allocate a private directory whose caller owns any retained recovery files."""
    if not re.fullmatch(r"[a-zA-Z0-9_.-]+", prefix):
        raise ValueError("Use a filename prefix containing letters, digits, dots, hyphens or underscores.")
    try:
        if os.name == "nt":
            from .windows_private_workspace import create_directory
            directory = create_directory(prefix)
        else:
            # Use the platform's system temp directory, independent of the checkout
            # and TMPDIR. macOS provides /tmp through a system-owned symlink.
            parent = trusted_directory(Path("/tmp").resolve(strict=True), _ancestor=True)
            directory = Path(tempfile.mkdtemp(prefix=prefix, dir=parent))
    except (OSError, UnsafeState) as exc:
        location = "the permissions on your local NTFS user profile" if os.name == "nt" else "/tmp ownership and permissions"
        raise OSError(f"Cannot create a private workspace. Check {location}. {exc}") from exc
    return directory


@contextmanager
def private_directory(*, prefix: str) -> Iterator[Path]:
    """Yield an absolute, private directory and remove its contents on exit."""
    directory = create_private_directory(prefix=prefix)
    try:
        yield directory
    finally:
        _remove(directory)
