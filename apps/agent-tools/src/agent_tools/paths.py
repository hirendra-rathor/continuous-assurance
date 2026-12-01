"""Select portable member names and acquire regular files under prepared roots."""

from collections.abc import Iterable
from contextlib import contextmanager
import os
from pathlib import Path
import stat
from unicodedata import normalize

from continuous_assurance.file_boundary import (
    descend, ensure_child_directory, entry_stat, open_directory, owned, regular_stream,
)
from continuous_assurance.repository_files import atomic_write_at, bounded_file_read, scan_directory
from continuous_assurance.yaml_loader import load_yaml_bytes

from .errors import ToolError


def directory(root: Path) -> Path:
    """Resolve aliases at an explicitly selected root."""
    try:
        resolved = Path(root).resolve(strict=True)
        if not resolved.is_dir():
            raise ToolError("invalid-root", f"Expected a directory: {root}")
        return resolved
    except (OSError, RuntimeError, ValueError) as exc:
        raise ToolError("invalid-root", f"Cannot select directory {root}") from exc


def _parts(root, descriptor, name):
    path = Path(name)
    if ".." in path.parts or (path.anchor and not path.is_absolute()):
        raise ToolError("outside-root", str(name))
    if path.is_absolute():
        if path.is_relative_to(root):
            path = path.relative_to(root)
        else:
            # An absolute argument may spell the selected root through an alias.
            # Match that ancestor to the open root before interpreting its suffix.
            selected = os.fstat(descriptor)
            for ancestor in reversed((path, *path.parents)):
                try:
                    if os.path.samestat(ancestor.stat(), selected):
                        path = path.relative_to(ancestor)
                        break
                except (OSError, ValueError):
                    continue
            else:
                raise ToolError("outside-root", str(name))
    if os.name == "nt":
        from continuous_assurance.windows_files import component
        try:
            for part in path.parts:
                component(part)
        except (OSError, ValueError) as exc:
            raise ToolError("invalid-path", f"Invalid Windows filename in {name!r}") from exc
    return path.parts


def _spelling(parent, name, info):
    folded = normalize("NFC", name).casefold()
    alias = None
    with scan_directory(parent) as entries:
        for entry in entries:
            if entry.name == name:
                return name
            if normalize("NFC", entry.name).casefold() == folded:
                try:
                    other = entry.stat(follow_symlinks=False)
                except FileNotFoundError:
                    continue
                if other.st_ino == info.st_ino:
                    alias = entry.name
    if alias is None:
        raise FileNotFoundError(name)
    return alias


def _link(info):
    return stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT


@contextmanager
def member_parent(root, descriptor, name, *, canonicalize=True, create_parents=False):
    """Keep the parent of a selected member open until its caller finishes."""
    parts = _parts(root, descriptor, name)
    current = root
    parent = os.dup(descriptor)
    try:
        for index, part in enumerate(parts):
            last = index + 1 == len(parts)
            try:
                info = entry_stat(parent, part)
            except FileNotFoundError:
                if last or not create_parents:
                    yield parent if last else None, current.joinpath(*parts[index:])
                    return
                following = ensure_child_directory(parent, part)
            else:
                if _link(info):
                    raise ToolError("symlink-path", str(current / part))
                if canonicalize:
                    part = _spelling(parent, part, info)
                if last:
                    yield parent, current / part
                    return
                following = descend(parent, (part,))
                if not os.path.samestat(info, os.fstat(following)):
                    os.close(following)
                    raise ToolError("path-changed", "A selected directory changed during acquisition. Retry the operation.")
            os.close(parent)
            parent = following
            current /= part
        yield parent, root
    finally:
        os.close(parent)


def member_path(root, descriptor, name, *, canonicalize=True):
    """Return a display/policy name. I/O must acquire the member by handle."""
    with member_parent(root, descriptor, name, canonicalize=canonicalize) as (_, target):
        return target


def contained(root: Path, name: str | Path, *, canonicalize: bool = True) -> Path:
    """Select a name below an explicitly supplied root, including root aliases."""
    return physical_member(directory(root), name, canonicalize=canonicalize)


def physical_member(root: Path, name: str | Path, *, canonicalize: bool = True) -> Path:
    """Select a display name below a previously resolved workspace directory."""
    with owned(open_directory(root)) as fd:
        return member_path(root, fd, name, canonicalize=canonicalize)


def open_member(root: Path, name: str | Path):
    """Acquire the file through the same parent used to select its spelling."""
    with owned(open_directory(root)) as root_fd:
        with member_parent(root, root_fd, name) as (parent, target):
            if parent is None:
                raise FileNotFoundError(target)
            if target == root:
                raise IsADirectoryError(root)
            return regular_stream(parent, target.name)


def open_file(path: Path):
    """Open an already selected physical path without resolving any component again."""
    with owned(open_directory(path.parent)) as parent:
        return regular_stream(parent, path.name)


def read_bytes(path: Path) -> bytes:
    with open_file(path) as stream:
        return bounded_file_read(stream)


def read_text(path: Path) -> str:
    # Preserve Path.read_text's newline normalization for structured Markdown consumers.
    return read_bytes(path).decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")


def load_yaml(path: Path):
    return load_yaml_bytes(read_bytes(path))


def selected_file(path: Path) -> Path:
    """The caller explicitly selects a file through its containing directory."""
    return contained(path.parent, path.name)


class RepositoryNames:
    """Resolve a spelling alias only when both names select the same directory entry."""

    def __init__(self, root: Path, names: Iterable[str]):
        self.root, self.names = root, frozenset(names)
        self.aliases: dict[str, list[str]] = {}
        for name in self.names:
            self.aliases.setdefault(normalize("NFC", name).casefold(), []).append(name)

    def match(self, name: str) -> str | None:
        if name in self.names:
            return name
        candidates = self.aliases.get(normalize("NFC", name).casefold(), [])
        if candidates:
            selected = physical_member(self.root, name)
            matches = [p for p in candidates if physical_member(self.root, p) == selected]
            if len(matches) == 1:
                return matches[0]
        return None


@contextmanager
def record_destination(root, name, *, create_parents=False, expected_root=None):
    """Hold the selected parent across preflight, staging and publication."""
    with owned(open_directory(root)) as root_fd:
        if expected_root is not None and not os.path.samestat(expected_root, os.fstat(root_fd)):
            raise ToolError("lifecycle.binding-drift", "The selected model directory changed. Reopen the workspace.")
        with member_parent(root, root_fd, name, create_parents=create_parents) as (parent, target):
            if target == root:
                raise ToolError("existing-result", str(target))
            if parent is None:
                raise ToolError("missing-directory", str(target.parent))
            yield parent, target


def publish_record(parent, target, content, *, replace, staging_prefix=".#agent-tools-"):
    if not staging_prefix or Path(staging_prefix).name != staging_prefix:
        raise ToolError("invalid-temporary-record", staging_prefix)
    try:
        info = entry_stat(parent, target.name)
    except FileNotFoundError:
        pass
    else:
        if _link(info):
            raise ToolError("symlink-path", str(target))
        if not replace or not stat.S_ISREG(info.st_mode):
            raise ToolError("existing-result", str(target))
    try:
        atomic_write_at(parent, target.name, content.encode("utf-8") if isinstance(content, str) else content,
                        replace=replace, staging_prefix=staging_prefix)
    except FileExistsError as exc:
        raise ToolError("existing-result", str(target)) from exc


def write_record(root: Path, name: str | Path, content: str | bytes, *, replace: bool,
                 staging_prefix: str = ".#agent-tools-", create_parents: bool = False,
                 expected_root: os.stat_result | None = None) -> None:
    physical = directory(root) if expected_root is None else root
    with record_destination(physical, name, create_parents=create_parents, expected_root=expected_root) as (parent, target):
        publish_record(parent, target, content, replace=replace, staging_prefix=staging_prefix)
