"""Bounded verbatim text retrieval and factual filesystem enumeration.

Callers select documents and traversal policy. Pagination does not summarize,
classify source, or establish semantic coverage. Inputs must remain unchanged.
"""

from __future__ import annotations

import base64
import codecs
from hashlib import sha256
import json
import os
from pathlib import Path
import stat

from continuous_assurance.file_boundary import descend, entry_stat, open_directory, owned, regular_stream
from continuous_assurance.repository_files import InputError, path_within, scan_directory

from .errors import ToolError
from .paths import directory, member_parent, member_path


def encoded(value: object) -> str:
    # Escapes also preserve POSIX names represented with surrogateescape.
    return json.dumps(value, ensure_ascii=True, separators=(",", ":"))


def _size(value: object) -> int:
    return len((encoded(value) + "\n").encode())


def _budget(value: int) -> None:
    if type(value) is not int or not 1024 <= value <= 128000:
        raise ToolError("invalid-budget", "max-bytes must be between 1024 and 128000")


def _cursor(query: object, position: object) -> str:
    # Query size must not consume the response's continuation budget.
    digest = sha256(encoded(query).encode()).hexdigest()
    return base64.urlsafe_b64encode(encoded([digest, position]).encode()).decode()


def _position(cursor: str | None, query: object, default: object) -> object:
    if cursor is None:
        return default
    try:
        if not isinstance(cursor, str) or len(cursor) > 4096:
            raise ValueError("cursor exceeds the supported size")
        value = json.loads(base64.b64decode(cursor, altchars=b"-_", validate=True))
        digest = sha256(encoded(query).encode()).hexdigest()
        if not isinstance(value, list) or len(value) != 2 or value[0] != digest:
            raise ValueError("cursor does not match query")
        return value[1]
    except (ValueError, TypeError, UnicodeError, RecursionError) as exc:
        raise ToolError("invalid-cursor", "Use the returned cursor with the same query") from exc


def _text_position(cursor, query, count):
    position = _position(cursor, query, [0, 0, 1, 1])
    # Older cursors stored a Unicode character offset without its byte position.
    if isinstance(position, list) and len(position) == 2 and type(position[1]) is int and position[1] == 0:
        position = [position[0], 0, 1, 1]
    if (not isinstance(position, list) or len(position) != 4
            or any(type(n) is not int or not 0 <= n <= (1 << 63) - 1 for n in position)
            or position[0] >= count or not 1 <= position[2] <= position[1] + 1
            or not 1 <= position[3] <= position[1] + 1):
        raise ToolError("invalid-cursor", "Restart files read without --cursor to obtain a new text position.")
    return position


def _text_window(stream, offset, budget):
    if offset > os.fstat(stream.fileno()).st_size:
        raise ToolError("invalid-cursor", "Text position exceeds file length. Restart without --cursor.")
    stream.seek(offset)
    raw = stream.read(budget + 1)
    eof = len(raw) <= budget
    try:
        # An incomplete final code point belongs to the next window.
        return codecs.utf_8_decode(raw[:budget], "strict", eof)[0], eof
    except UnicodeDecodeError as exc:
        # Lookahead can encounter invalid bytes beyond the serialized page.
        # Offer the valid prefix. A read starting at the bad byte reports it.
        if exc.start:
            return raw[:exc.start].decode("utf-8"), False
        raise ToolError("non-utf8-text", "The selected file contains invalid UTF-8 at the current position.") from exc


def read_files(paths: list[str], *, root: Path, max_bytes: int = 12000,
               cursor: str | None = None, cursor_scope: object = None) -> dict:
    _budget(max_bytes)
    root = directory(root)
    if not paths:
        raise ToolError("missing-paths", "Supply at least one file")
    with owned(open_directory(root)) as root_fd:
        names = [member_path(root, root_fd, p).relative_to(root).as_posix() for p in paths]
        query = ["read", str(root), names]
        if cursor_scope is not None:
            query.append(cursor_scope)
        position = _text_position(cursor, query, len(names))
        return _read_segments(root, root_fd, names, query, position, max_bytes)


def _fit_text(text, eof, name, position, count, query, root, available):
    index, offset, line, column = position

    def candidate(length):
        part = text[:length]
        following_line = line + part.count("\n")
        following_column = len(part) - part.rfind("\n") if following_line != line else column + length
        segment = {"path": name, "start_line": line, "start_column": column,
                   "end_line": following_line - int(part.endswith("\n")), "text": part}
        if eof and length == len(text):
            following = [index + 1, 0, 1, 1]
        else:
            following = [index, offset + len(part.encode("utf-8")), following_line, following_column]
        done = following[0] == count
        envelope = {"operation": "files.read", "root": str(root), "segments": [],
                    "complete": done, "next_cursor": None if done else _cursor(query, following)}
        added = len(encoded(segment))
        return segment, following, envelope, added, _size(envelope) + added

    full = candidate(len(text))
    if full[-1] <= available:
        return full
    # A final segment can fit after dropping the continuation cursor.
    # Measure partial candidates with their own byte offset and coordinates.
    low, high = 0, len(text) - 1
    while low < high:
        middle = (low + high + 1) // 2
        if candidate(middle)[-1] <= available:
            low = middle
        else:
            high = middle - 1
    return candidate(low) if low else None


def _read_segments(root, root_fd, names, query, position, budget):
    segments = []
    segment_bytes = 0
    while position[0] < len(names):
        index, offset, _, _ = position
        path = Path(names[index])
        if not path.parts:
            raise ToolError("not-regular-file", str(root))
        try:
            with member_parent(root, root_fd, path, canonicalize=False) as (parent, target):
                if parent is None:
                    raise FileNotFoundError(target)
                with regular_stream(parent, target.name) as stream:
                    text, eof = _text_window(stream, offset, budget)
        except (InputError, IsADirectoryError, FileNotFoundError, NotADirectoryError) as exc:
            raise ToolError("not-regular-file", str(root / path)) from exc
        except ToolError as exc:
            if segments and exc.code == "non-utf8-text":
                break
            raise
        separator = int(bool(segments))
        best = _fit_text(text, eof, names[index], position, len(names), query, root,
                         budget - segment_bytes - separator)
        if best is None:
            if segments:
                break
            raise ToolError("response-budget-too-small", "Increase max-bytes to fit a text segment.")
        segment, position, result, added, _ = best
        segments.append(segment)
        segment_bytes += added + separator
        if position[0] == index:
            break
    return {**result, "segments": segments}


def _directory_entries(path, descriptor):
    """Pair display paths with metadata obtained from the pinned directory."""
    with scan_directory(descriptor) as iterator:
        for child in iterator:
            child_path = path / child.name
            try:
                info = child.stat(follow_symlinks=False)
            except OSError as exc:
                yield child_path, None, str(exc)
            else:
                yield child_path, info, None


def _repository_marker(descriptor):
    try:
        entry_stat(descriptor, ".git")
    except FileNotFoundError:
        return False
    return True


def _selected_entries(path, descriptor, names):
    if names is None:
        yield from _directory_entries(path, descriptor)
        return
    for name in sorted(names):
        try:
            info = entry_stat(descriptor, name)
        except FileNotFoundError:
            continue
        except OSError as exc:
            yield path / name, None, str(exc)
        else:
            yield path / name, info, None


def _scan_children(path, descriptor, selected, device, exclude_names, include_stat, entries, pending, names):
    for child, metadata, error in _selected_entries(path, descriptor, names):
        relative = child.relative_to(selected).as_posix()
        if metadata is None:
            entries.append({"path": relative, "kind": "unknown", "boundary": "unreadable", "detail": error})
            continue
        mode = metadata.st_mode
        kind = ("symlink" if stat.S_ISLNK(mode) else "directory" if stat.S_ISDIR(mode)
                else "regular-file" if stat.S_ISREG(mode) else "special")
        item = {"path": relative, "kind": kind}
        if include_stat and kind != "directory":
            item["stat"] = [metadata.st_size, metadata.st_mtime_ns, metadata.st_ctime_ns, metadata.st_ino]
        if child.name in exclude_names:
            item["boundary"] = "excluded-name"
        elif kind == "directory":
            pending.append((child, (getattr(metadata, "st_dev", device), metadata.st_ino)))
            continue
        entries.append(item)


def scan(root: Path, *, exclude_names: tuple[str, ...] = (),
         stop_at_repositories: bool = False, exclude_roots: tuple[Path, ...] = (),
         prune=None, include_stat=False, scope=".", selected_children=None) -> list[dict]:
    """Inventory a selected subtree, checking pruning before probing descendants."""
    root = directory(root)
    try:
        excluded = tuple(Path(path).resolve() for path in exclude_roots)
        identities = set()
        for path in excluded:
            try:
                info = path.stat()
            except FileNotFoundError:
                continue
            identities.add((info.st_dev, info.st_ino))
    except (OSError, RuntimeError) as exc:
        raise ToolError("invalid-exclusion", f"Cannot resolve an excluded root: {exc}") from exc
    if any(not name or "/" in name or name in (".", "..") for name in exclude_names):
        raise ToolError("invalid-exclusion", "Exclusions must be entry basenames")

    entries = []
    try:
        descriptor = open_directory(root)
    except OSError as exc:
        raise ToolError("unreadable-root", str(exc)) from exc
    with owned(descriptor) as root_fd:
        selected = member_path(root, root_fd, scope, canonicalize=False)
        if any(path_within(selected, boundary) for boundary in excluded):
            return [{"path": ".", "kind": "directory", "boundary": "excluded-root"}]
        pending = [(selected, None)]
        while pending:
            path, expected = pending.pop()
            entry = {"path": path.relative_to(selected).as_posix(), "kind": "directory"}
            if path in excluded or expected in identities:
                entries.append({**entry, "boundary": "excluded-root"})
                continue
            reason = prune(path) if prune is not None else None
            if reason:
                entries.append({**entry, "boundary": "pruned", "detail": reason})
                continue
            try:
                # Reacquire from the same root and compare the enumerated identity.
                # Deep trees do not hold one descriptor or Python frame per level.
                with owned(descend(root_fd, path.relative_to(root).parts)) as descriptor:
                    info = os.fstat(descriptor)
                    identity = (info.st_dev, info.st_ino)
                    if expected is not None and expected != identity:
                        raise OSError("Directory changed during enumeration.")
                    if identity in identities:
                        entries.append({**entry, "boundary": "excluded-root"})
                        continue
                    if stop_at_repositories and path != selected and _repository_marker(descriptor):
                        entries.append({**entry, "boundary": "repository"})
                        continue
                    names = selected_children.get(entry["path"]) if selected_children else None
                    _scan_children(path, descriptor, selected, info.st_dev, exclude_names, include_stat, entries, pending, names)
            except OSError as exc:
                if path == selected:
                    raise ToolError("unreadable-root", str(exc)) from exc
                entries.append({**entry, "boundary": "unreadable", "detail": str(exc)})
    return sorted(entries, key=lambda e: e["path"])


def page_entries(entries: list[dict], *, query: object, operation: str,
                 max_bytes: int = 12000, limit: int = 100, cursor: str | None = None,
                 context: dict | None = None) -> dict:
    _budget(max_bytes)
    if type(limit) is not int or limit < 1:
        raise ToolError("invalid-limit", "limit must be a positive integer")
    start = _position(cursor, query, 0)
    if type(start) is not int or not 0 <= start <= len(entries):
        raise ToolError("invalid-cursor", "Invalid entry position")
    result = {**(context or {}), "operation": operation, "entries": [], "total": len(entries),
              "complete": start == len(entries), "next_cursor": None}
    if _size(result) > max_bytes:
        raise ToolError("response-budget-too-small", "Response context exceeds max-bytes")
    entry_bytes = 0
    for index in range(start, min(start + limit, len(entries))):
        done = index + 1 == len(entries)
        envelope = {**result, "entries": [], "complete": done,
                     "next_cursor": None if done else _cursor(query, index + 1)}
        added_bytes = len(encoded(entries[index]).encode()) + bool(result["entries"])
        if _size(envelope) + entry_bytes + added_bytes > max_bytes:
            break
        entry_bytes += added_bytes
        result["entries"].append(entries[index])
        result["complete"], result["next_cursor"] = done, envelope["next_cursor"]
    if start < len(entries) and not result["entries"]:
        raise ToolError("response-budget-too-small", "One entry exceeds max-bytes")
    return result
