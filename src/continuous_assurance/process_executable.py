"""Select installed tools from absolute paths outside caller-supplied input roots."""

from collections.abc import Iterator
from collections import deque
import os
from pathlib import Path

from .protected_state import is_link


def ordinary_path(value):
    """Use ordinary spelling to compare Windows extended DOS and UNC names with local paths."""
    value = str(value)
    if os.name == "nt":
        if value.startswith("\\\\?\\UNC\\"):
            value = "\\\\" + value[8:]
        elif value.startswith("\\\\?\\"):
            value = value[4:]
    return Path(value)


def _outside_roots(path, roots):
    """Inspect every link hop, including links whose final destination is safe."""
    path = ordinary_path(path)
    pending = deque(path.parts[1:])
    current = Path(path.anchor)
    links = 0
    while pending:
        part = pending.popleft()
        current = current.parent if part == ".." else current / part
        if any(current.is_relative_to(root) for root in roots):
            return False
        if is_link(current):
            links += 1
            if links > 40:
                return False
            destination = ordinary_path(os.readlink(current))
            current = Path(destination.anchor) if destination.is_absolute() else current.parent
            pending.extendleft(reversed(destination.parts[1:] if destination.is_absolute() else destination.parts))
        elif os.name == "nt":
            # Expand short (8.3) component names without skipping a link hop.
            current = current.resolve()
    return not any(current.is_relative_to(root) for root in roots)


def external_path(path: Path, excluded_roots: tuple[Path, ...]) -> Path | None:
    """Check both the selected name and its destination before using an absolute path."""
    if not path.is_absolute() or ".." in path.parts:
        return None
    try:
        roots = tuple(root.resolve() for root in excluded_roots)
        if roots and not _outside_roots(path, roots):
            return None
        # A venv or dispatcher can depend on the selected invocation path.
        return path
    except (OSError, RuntimeError):
        return None


def executable_directories(excluded_roots: tuple[Path, ...] = ()) -> Iterator[Path]:
    for entry in os.get_exec_path():
        path = Path(entry.strip('"') if os.name == "nt" else entry)
        if not path.is_absolute() or ".." in path.parts:
            continue
        directory = external_path(path, excluded_roots) if excluded_roots else path
        if directory is not None and directory.is_dir():
            yield directory


def find_executable(command: str, *, excluded_roots: tuple[Path, ...] = ()) -> str | None:
    """Accept native Windows executables or executable POSIX files, never a relative path."""

    path = Path(command)
    if not path.is_absolute() and (not command or path.name != command):
        return None
    if os.name == "nt":
        if not path.suffix and not path.is_absolute():
            path = path.with_suffix(".exe")
        if path.suffix.lower() != ".exe":
            return None
    candidates = (path,) if path.is_absolute() else (directory / path for directory in executable_directories(excluded_roots))
    for name in candidates:
        candidate = external_path(name, excluded_roots)
        if candidate is None or not candidate.is_file():
            continue
        if os.name == "nt" and candidate.resolve().suffix.lower() != ".exe":
            continue
        if os.access(candidate, os.X_OK):
            return str(candidate)
    return None


def git_executable(*, excluded_roots: tuple[Path, ...] = ()) -> str:
    selected = find_executable("git", excluded_roots=excluded_roots)
    if selected:
        return os.path.abspath(selected)
    if excluded_roots and find_executable("git"):
        raise FileNotFoundError("Git on PATH is inside an excluded source directory. "
                                "Run from an empty directory that does not contain the installed tools, "
                                "or put Git on an absolute PATH outside the source directory.")
    raise FileNotFoundError("Git is required. Install Git and put its executable on PATH.")


def windows_git_environment(environment, executable, roots):
    """Keep Git for Windows' installed dispatcher and its helper search outside the checkout."""
    paths = dict.fromkeys([Path(executable).parent, *executable_directories(roots)])
    env = dict(environment)
    # The dispatcher sets up mingw64/bin and its compiled-in git-core directory.
    # Relative PATH entries would change meaning after Git's own -C or submodule chdir.
    env.pop("GIT_EXEC_PATH", None)
    env.update(PATH=os.pathsep.join(map(str, paths)), NoDefaultCurrentDirectoryInExePath="1")
    return env
