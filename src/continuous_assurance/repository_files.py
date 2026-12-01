"""Tooling identity, path rules, and local asset reads shared by core packages."""

from __future__ import annotations

import os
from contextlib import contextmanager
from dataclasses import dataclass
from importlib import metadata
from pathlib import Path, PurePosixPath
import posixpath
import re
import stat
import uuid
from unicodedata import normalize


TOOLING_REPOSITORY = "repo:tooling"
AREA_REPOSITORY = "repo:semantic-areas"
UNIVERSAL_REGISTRY_PATH = "product/design/architecture-specification.md"


class ToolingConfigurationError(RuntimeError):
    """An executable or required tooling asset is unavailable to the caller."""


def software_release() -> str:
    """Identify the installed software for execution provenance."""
    try:
        return metadata.version("continuous-assurance")
    except metadata.PackageNotFoundError as exc:
        raise ToolingConfigurationError(
            "Install the continuous-assurance distribution before recording execution provenance."
        ) from exc


class InputError(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class CaptureLimits:
    file_bytes: int = 8 * 1024 * 1024
    total_bytes: int = 128 * 1024 * 1024
    members: int = 20_000


DEFAULT_CAPTURE_LIMITS = CaptureLimits()


class CaptureBudget:
    """Bound reads and directory inventories for one capture, including failures."""

    def __init__(self, limits=None):
        self.limits = limits or DEFAULT_CAPTURE_LIMITS
        self.bytes = 0
        self.members = 0
        self.entries = 0

    def allowance(self, members=1, overhead=0):
        if self.members + members > self.limits.members:
            raise InputError("corpus.input-limit-exceeded", "Capture member count exceeds the supported limit.")
        if self.bytes + overhead > self.limits.total_bytes:
            raise InputError("corpus.input-limit-exceeded", "Total captured bytes exceed the supported limit.")
        return min(self.limits.file_bytes, self.limits.total_bytes - self.bytes - overhead)

    def charge(self, size, members=1):
        self.bytes += size
        self.members += members
        if self.bytes > self.limits.total_bytes or self.members > self.limits.members:
            raise InputError("corpus.input-limit-exceeded", "Capture exceeds the supported byte or member limit.")

    def discover(self):
        if self.entries >= self.limits.members:
            raise InputError("corpus.input-limit-exceeded", "Directory inventory exceeds the supported member limit.")
        self.entries += 1


def bounded_file_read(stream, *, limit=None, charge=None):
    """Check apparent size and cap the read, including growth after inspection."""
    limit = DEFAULT_CAPTURE_LIMITS.file_bytes if limit is None else limit
    metadata = os.fstat(stream.fileno())
    if not stat.S_ISREG(metadata.st_mode):
        raise InputError("corpus.source-unavailable", "Input is not a readable regular file.")
    if metadata.st_size > limit:
        raise InputError("corpus.input-limit-exceeded", f"Input file exceeds the available byte limit ({limit} bytes).")
    content = stream.read(limit + 1)
    if charge is not None:
        charge(len(content))
    if len(content) > limit:
        raise InputError("corpus.input-limit-exceeded", f"Input file grew beyond the available byte limit ({limit} bytes).")
    return content


def atomic_write(path: Path, content: bytes, *, replace: bool,
                 staging_prefix: str = ".#write-", creation_mode: int = 0o666,
                 staging_name: str | None = None) -> None:
    """Publish complete bytes, preserve replacement modes, and sync the directory.

    The caller selects the parent by path. A caller that already acquired a
    managed parent passes its descriptor to atomic_write_at instead. Unique
    staging names isolate concurrent writes. A caller that serializes writers
    may reserve a sibling filename for staging and recover it after a crash.
    """
    from .file_boundary import owned
    if os.name == "nt":
        from .windows_files import open_absolute
        parent = open_absolute(path.parent)
    else:
        parent = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    with owned(parent):
        atomic_write_at(parent, path.name, content, replace=replace,
                        staging_prefix=staging_prefix, creation_mode=creation_mode, staging_name=staging_name)


def atomic_write_at(parent, name, content, *, replace, staging_prefix=".#write-", creation_mode=0o666,
                    staging_name=None):
    """Stage, publish, and clean up within the caller's acquired directory."""
    if not name or name in (".", "..") or Path(name).name != name:
        raise ValueError("Expected one destination filename.")
    if not staging_prefix or Path(staging_prefix).name != staging_prefix:
        raise ValueError("Expected a staging filename prefix.")
    if staging_name is None:
        candidate = staging_prefix + uuid.uuid4().hex
    else:
        if (not staging_name or staging_name in (".", "..") or Path(staging_name).name != staging_name
                or normalize("NFC", staging_name).casefold() == normalize("NFC", name).casefold()):
            raise ValueError("Expected a distinct sibling filename for staging.")
        candidate = staging_name
    if os.name == "nt":
        from . import windows_files
        windows_files.atomic_write_at(parent, name, content, replace=replace, staging_name=candidate)
        return
    mode = None
    if replace:
        try:
            info = os.stat(name, dir_fd=parent, follow_symlinks=False)
        except FileNotFoundError:
            pass
        else:
            # An explicit replacement can replace a link entry. Only a regular
            # destination supplies mode bits for the new file.
            if stat.S_ISREG(info.st_mode):
                mode = info.st_mode & 0o777
    descriptor = os.open(candidate, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                         mode if mode is not None else creation_mode, dir_fd=parent)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(content)
            stream.flush()
            if mode is not None:
                os.fchmod(stream.fileno(), mode)
            os.fsync(stream.fileno())
            if replace:
                os.replace(candidate, name, src_dir_fd=parent, dst_dir_fd=parent)
            else:
                # Link creation refuses a destination introduced after preflight.
                os.link(candidate, name, src_dir_fd=parent, dst_dir_fd=parent, follow_symlinks=False)
    finally:
        try:
            os.unlink(candidate, dir_fd=parent)
        except FileNotFoundError:
            pass
    os.fsync(parent)


def same_path(left: Path, right: Path) -> bool:
    """Compare existing filesystem identities, including case and Unicode aliases."""
    try:
        return Path(left).samefile(right)
    except FileNotFoundError:
        return False


def path_within(path: Path, root: Path) -> bool:
    """Test containment after resolving links, using existing ancestor identities."""
    resolved = Path(path).resolve()
    return any(same_path(parent, root) for parent in (resolved, *resolved.parents))


def canonical_directory(path: Path) -> Path:
    """Resolve links and retain entry spellings where ancestors can be listed."""
    resolved = Path(path).resolve(strict=True)
    current = Path(resolved.anchor)
    for part in resolved.parts[1:]:
        try:
            with os.scandir(current) as entries:
                entries = list(entries)
        except PermissionError:
            # Traversal does not require listing every ancestor. Keep the
            # resolved spelling when the containing directory cannot be listed.
            current /= part
            continue
        if any(entry.name == part for entry in entries):
            current /= part
            continue
        selected = (current / part).lstat()
        name = None
        spelling = normalize("NFC", part).casefold()
        for entry in entries:
            # Another hardlink shares the inode without being a spelling alias.
            if normalize("NFC", entry.name).casefold() != spelling:
                continue
            try:
                # Compare entries themselves: following a sibling symlink could
                # put a link back into the path that resolve() already resolved.
                if os.path.samestat(entry.stat(follow_symlinks=False), selected):
                    name = entry.name
                    break
            except OSError:
                continue  # An unrelated entry cannot invalidate the selected one.
        if name is None:
            raise FileNotFoundError(f"Directory entry disappeared: {current / part}")
        current /= name
    return current


def require_entry_spelling(path: Path) -> None:
    """Reject an existing member addressed through a filesystem spelling alias."""
    with os.scandir(path.parent) as entries:
        if any(entry.name == path.name for entry in entries):
            return
    if path.exists() or path.is_symlink():
        raise InputError("corpus.input-path-invalid",
                         f"Path component {path.name!r} does not match its directory entry at {path.parent}.")


def checked_path(path: str) -> str:
    if (
        not isinstance(path, str)
        or re.match(r"[A-Za-z]:", path)
        or "\\" in path
        or re.search(r"[\x00-\x1f\x7f\ud800-\udfff]", path)
        or any(part in {"", ".", ".."} for part in path.split("/"))
    ):
        raise InputError(
            "corpus.input-path-invalid",
            f"Invalid repository-relative path {path!r}: use '/' between nonempty "
            "segments; absolute paths, drive prefixes, '.' or '..' segments, "
            "backslashes, control characters, and invalid Unicode are not supported.",
        )
    return path


def scan_directory(descriptor):
    """Enumerate the acquired directory without resolving its pathname again."""
    if os.name == "nt":
        from .windows_files import scandir
        return scandir(descriptor)
    return os.scandir(descriptor)


def _open_member(parent, name, *, directory, spelling):
    if os.name == "nt":
        from .windows_files import open_member
        return open_member(parent, name, directory=directory, spelling=spelling)
    mode = os.stat(name, dir_fd=parent, follow_symlinks=False).st_mode
    if not spelling:
        raise InputError("corpus.input-path-invalid", f"Path component {name!r} does not match its directory entry.")
    if stat.S_ISLNK(mode):
        return None, os.readlink(name, dir_fd=parent)
    if not (stat.S_ISREG(mode) or stat.S_ISDIR(mode)):
        raise InputError("corpus.source-unavailable", f"Entry {name!r} is not a regular file or directory.")
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    return os.open(name, flags | (os.O_DIRECTORY if directory else 0), dir_fd=parent), None


class LocalFiles:
    """Read regular files inside one root, retaining relative symlink bindings."""

    def __init__(self, identity: str, root: Path, *, budget=None):
        self.budget = budget or CaptureBudget()
        self._directories = {}
        self.identity = identity
        self.root = Path(root).resolve()
        if os.name == "nt":
            # Select the directory identity, not just a reusable NTFS name.
            # A missing root stays unavailable for this reader's lifetime.
            try:
                self._root_identity = self.root.stat()
            except FileNotFoundError:
                self._root_identity = None

    def _directory_names(self, descriptor, *, requested=None):
        metadata = os.fstat(descriptor)
        identity = (metadata.st_dev, metadata.st_ino)
        stamp = (metadata.st_mtime_ns, metadata.st_ctime_ns)
        cached = self._directories.get(identity)
        # Directory timestamps can be unchanged when another name is added.
        # A cached miss needs a fresh, budgeted scan before rejecting an alias.
        if cached is not None and cached[0] == stamp and (requested is None or requested in cached[1]):
            return cached[1]
        names = set()
        with scan_directory(descriptor) as entries:
            for entry in entries:
                self.budget.discover()
                names.add(entry.name)
        self._directories[identity] = (stamp, names)
        return names

    @contextmanager
    def _acquire(self, path, *, check_spelling=True):
        """Open through pinned directories; link checks and reads share descriptors."""
        from .file_boundary import open_directory
        requested, links, descriptor = path, {}, None
        yielded = False
        try:
            path = checked_path(path) if path != "." else path
            while True:
                descriptor = open_directory(self.root)
                if os.name == "nt" and (self._root_identity is None or
                        not os.path.samestat(self._root_identity, os.fstat(descriptor))):
                    raise InputError("corpus.workspace-access-denied", f"The selected directory was replaced: {self.root}.")
                parts = [] if path == "." else path.split("/")
                for index, part in enumerate(parts):
                    spelling = not check_spelling or part in self._directory_names(descriptor, requested=part)
                    following, link = _open_member(descriptor, part, directory=index < len(parts) - 1,
                                                   spelling=spelling)
                    if link is not None:
                        prefix = "/".join(parts[:index + 1])
                        if prefix in links or len(links) >= 40:
                            raise InputError("corpus.input-path-invalid", f"Symlink cycle at {prefix}.")
                        if link.startswith("/") or "\\" in link:
                            raise InputError("corpus.input-path-invalid", f"Symlink {prefix} leaves the selected resource root.")
                        path = checked_path(posixpath.normpath(str(PurePosixPath(prefix).parent / link / PurePosixPath(*parts[index + 1:]))))
                        links[prefix] = link.encode("utf-8")
                        os.close(descriptor)
                        descriptor = None
                        break
                    os.close(descriptor)
                    descriptor = following
                else:
                    yielded = True
                    yield descriptor, path, tuple(links.items())
                    return
        except InputError as exc:
            if yielded:
                raise  # The caller already supplied the operation's diagnostic.
            raise InputError(exc.code, f"Cannot read {self.identity}:{requested!r}: {exc}") from exc
        except (OSError, RuntimeError) as exc:
            raise InputError("corpus.source-unavailable", f"Cannot read {self.identity}:{requested!r}: {exc}.") from exc
        finally:
            if descriptor is not None:
                os.close(descriptor)

    def entry_info(self, path):
        with self._acquire(path) as (descriptor, resolved, links):
            mode = os.fstat(descriptor).st_mode
        kind = "directory" if stat.S_ISDIR(mode) else "file" if stat.S_ISREG(mode) else "other"
        return resolved, kind, bool(links)

    def directory_entries(self, path):
        with self._acquire(path) as (descriptor, _, _):
            if not stat.S_ISDIR(os.fstat(descriptor).st_mode):
                raise InputError("corpus.source-unavailable", f"Entry {path!r} is not a directory.")
            names = self._directory_names(descriptor)
            # Cached spelling evidence does not make another traversal free.
            # Charge before returning names that a caller can visit and retain.
            for _ in names:
                self.budget.discover()
            return sorted(names)

    def read(self, path: str, *, budget=None) -> tuple[str, bytes, tuple[tuple[str, bytes], ...]]:
        """Read a regular file, preserving resolved paths and symlink evidence."""
        budgets = (self.budget,) if budget is None or budget is self.budget else (self.budget, budget)
        for selected in budgets:
            selected.allowance()
        with self._acquire(path) as (descriptor, resolved, links):
            if not stat.S_ISREG(os.fstat(descriptor).st_mode):
                raise InputError("corpus.source-unavailable", f"Cannot read {self.identity}:{path!r}: input is not a readable regular file.")
            overhead = sum(len(raw) for _, raw in links)
            count = 1 + len(links)
            limit = min(selected.allowance(count, overhead) for selected in budgets)
            def charge(size):
                for selected in budgets:
                    selected.charge(size + overhead, count)
            with os.fdopen(os.dup(descriptor), "rb") as stream:
                content = bounded_file_read(stream, limit=limit, charge=charge)
            return resolved, content, links


class ToolingFiles(LocalFiles):
    """Read assets beside the running tooling's schemas without Git metadata.

    Each caller owns its captured bytes. Tooling resources must remain unchanged
    while the process runs.
    """

    def __init__(self, root: Path, *, budget=None):
        super().__init__(TOOLING_REPOSITORY, root, budget=budget)
