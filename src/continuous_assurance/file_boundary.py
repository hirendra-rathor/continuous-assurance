"""Pin authorized directories while acquiring a model, independently of its host.

Only descriptor-relative, no-follow traversal acquires contents. Resolving a
path identifies a candidate; it never grants permission to read that candidate.
The context is propagated into the reader's worker thread by AnyIO.
"""

from contextlib import contextmanager
from contextvars import ContextVar
import os
from pathlib import Path
import stat


_boundary = ContextVar("assurance_file_boundary", default=None)


def bounded():
    return _boundary.get() is not None


def _error(message):
    from .repository_files import InputError
    return InputError("corpus.workspace-access-denied", message)


def descend(descriptor, parts):
    parts = tuple(parts)
    if any(part in ("", ".", "..") or "/" in part for part in parts):
        raise _error("Directory traversal requires individual names without '.' or '..'.")
    if os.name == "nt":
        from . import windows_files
        return windows_files.descend(descriptor, parts)
    search = getattr(os, "O_SEARCH", getattr(os, "O_PATH", None))
    if parts and search is None and hasattr(os, "O_NOFOLLOW_ANY"):
        # Older macOS Python builds may omit O_SEARCH. The kernel can reject
        # every symlink in one relative lookup without opening each ancestor
        # for reading; the selected directory still needs read permission.
        return os.open("/".join(parts), os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW_ANY, dir_fd=descriptor)
    current = os.dup(descriptor)
    try:
        for index, part in enumerate(parts):
            # Ancestors need traversal permission, not permission to list them.
            # The returned directory remains readable for the caller's capture.
            access = os.O_RDONLY if index == len(parts) - 1 or search is None else search
            following = os.open(part, access | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=current)
            os.close(current)
            current = following
        return current
    except BaseException:
        os.close(current)
        raise


def open_absolute(path):
    if os.name == "nt":
        from . import windows_files
        return windows_files.open_absolute(path)
    if not hasattr(os, "O_NOFOLLOW") or os.open not in os.supports_dir_fd:
        raise _error("This platform cannot enforce descriptor-relative model reads.")
    descriptor = os.open(path.anchor, os.O_RDONLY | os.O_DIRECTORY)
    try:
        return descend(descriptor, path.parts[1:])
    finally:
        os.close(descriptor)


def open_directory(path):
    """Return a caller-owned descriptor anchored in an authorized directory."""
    path = Path(path)
    boundary = _boundary.get()
    if boundary is None:
        return open_absolute(path)
    for root, descriptor in boundary:
        if path.is_relative_to(root):
            return descend(descriptor, path.relative_to(root).parts)
    raise _error(f"Reading {path} requires an authorized directory.")


@contextmanager
def owned(descriptor):
    try:
        yield descriptor
    finally:
        os.close(descriptor)


def _check_name(name):
    if not name or name in (".", "..") or "/" in name:
        raise _error("Expected one directory entry name.")


def entry_stat(parent, name):
    """Inspect one directory entry without following links or reparse points."""
    _check_name(name)
    if os.name == "nt":
        from . import windows_files as nt
        return nt.entry_stat(parent, name)
    return os.stat(name, dir_fd=parent, follow_symlinks=False)


def regular_stream(parent, name):
    """Return a binary stream checked on the same handle used for reading."""
    from .repository_files import InputError

    before = entry_stat(parent, name)
    if (not stat.S_ISREG(before.st_mode)
            or getattr(before, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
        raise InputError("corpus.source-unavailable", f"Expected a regular file: {name!r}.")
    if os.name == "nt":
        from . import windows_files as nt
        descriptor = nt.child(parent, name)
    else:
        descriptor = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
    try:
        info = os.fstat(descriptor)
        if (not stat.S_ISREG(info.st_mode) or not os.path.samestat(before, info)
                or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
                or os.name == "nt" and not info.st_ino):
            raise InputError("corpus.source-unavailable", f"Expected a regular file: {name!r}.")
        return os.fdopen(descriptor, "rb")
    except BaseException:
        os.close(descriptor)
        raise


def ensure_child_directory(parent, name, *, exist_ok=True):
    """Create one missing directory and return its no-follow descriptor."""
    _check_name(name)
    if os.name == "nt":
        from . import windows_files as nt
        return nt.ensure_child_directory(parent, name, exist_ok=exist_ok)
    try:
        os.mkdir(name, dir_fd=parent)
    except FileExistsError:
        if not exist_ok:
            raise
    return descend(parent, (name,))


def require_unbounded_git():
    if _boundary.get() is not None:
        raise _error("Git subprocesses are unavailable during bounded model capture.")


@contextmanager
def reading_within(roots):
    """Pin already-authorized canonical roots for one complete capture."""
    opened = []
    token = None
    try:
        identities = roots if isinstance(roots, dict) else {}
        for path in dict.fromkeys(Path(root) for root in roots):
            if not path.is_absolute() or path != path.resolve(strict=True):
                raise _error(f"The authorized directory changed: {path}. Reopen the workspace.")
            descriptor = open_absolute(path)
            opened.append((path, descriptor))
            actual = os.fstat(descriptor)
            if path in identities and identities[path] != (actual.st_dev, actual.st_ino):
                raise _error(f"The authorized directory was replaced: {path}. Reopen the workspace.")
        token = _boundary.set(tuple(opened))
        yield
    finally:
        if token is not None:
            _boundary.reset(token)
        for _, descriptor in opened:
            os.close(descriptor)
