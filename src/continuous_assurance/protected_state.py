"""Check operator-owned local state before setup recovery or validation reuse.

These checks protect directories that imported source and model files cannot
select or replace. Callers own their diagnostic vocabulary and publication.
"""

import os
from pathlib import Path
import stat


class UnsafeState(ValueError):
    def __init__(self, kind, message):
        super().__init__(message)
        self.kind = kind


def is_link(path):
    """Include junctions and non-symlink Windows reparse points."""
    if os.name != "nt":
        return path.is_symlink()
    try:
        return bool(path.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT)
    except FileNotFoundError:
        return False


def read_descriptor(path):
    if os.name == "nt":
        from .windows_files import open_regular
        return open_regular(path)
    return os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)


def regular_path(path):
    path = Path(path)
    if not path.is_absolute() or ".." in path.parts:
        raise UnsafeState("path", f"Use an absolute path without '..': {path}")
    if any(is_link(part) for part in (*reversed(path.parents), path)):
        raise UnsafeState("path", f"Refusing a symbolic-link or reparse-point destination: {path}")
    return path


def trusted_directory(path, *, create=False, _ancestor=False):
    """Reject state another account can replace, including through an ancestor.

    A system-owned sticky directory may contain a private operator directory
    (for example a disposable profile in /tmp). The selected directory itself
    must belong to the operator and must not be writable by another account.
    """
    path = regular_path(path)
    if os.name == "nt":
        from . import windows_files
        if create:
            windows_files.ensure_directory(path)
        else:
            os.close(windows_files.open_absolute(path))
        return path
    if create and not path.exists():
        trusted_directory(path.parent, create=True, _ancestor=True)
        path.mkdir(mode=0o700, exist_ok=True)
    for candidate in (path, *path.parents):
        info = candidate.lstat()
        ancestor = candidate != path or _ancestor
        allowed_owner = info.st_uid == os.getuid() or (ancestor and info.st_uid == 0)
        sticky_parent = ancestor and info.st_uid == 0 and info.st_mode & stat.S_ISVTX
        if (not stat.S_ISDIR(info.st_mode) or not allowed_owner
                or (info.st_mode & 0o022 and not sticky_parent)):
            raise UnsafeState("ownership", f"Refusing unsafe directory {candidate}.")
    return path


def trusted_file(path):
    """Check operator ownership before consuming an existing local state record."""
    regular_path(path)
    trusted_directory(path.parent)
    if os.name == "nt":
        # The operator selects the Windows store. Do not infer ACL ownership
        # from POSIX mode bits; verify any existing entry by handle instead.
        try:
            os.close(read_descriptor(path))
        except FileNotFoundError:
            pass
        return
    if path.exists():
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o022:
            raise UnsafeState("ownership", f"Refusing unsafe state file {path}.")
