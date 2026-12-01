"""Batched baseline blob evidence with bounded, verbatim UTF-8 segments.

This is an occasional old-version read. Normal target-source examination stays
with the filesystem reader; no checkout or temporary source file is created.
"""

from __future__ import annotations

from itertools import islice
from pathlib import Path

from .errors import ToolError
from .files import _budget, page_entries
from .git_changes import Comparison, relative_path
from .git_process import Limits
from .git_tree import metadata


def read_before(*, repository_path: Path, repository: str, baseline: str, target: str,
                paths, root=".", excludes=(), limits: Limits | None = None,
                max_bytes=12000, limit=25, cursor=None) -> dict:
    """Read at most 100 explicitly selected baseline paths in one batch."""
    _budget(max_bytes)
    paths = tuple(sorted(set(relative_path(p) for p in paths)))
    if not 1 <= len(paths) <= 100:
        raise ToolError("invalid-before-selection", "Select between 1 and 100 baseline file paths")
    comparison = Comparison.bind(repository_path=repository_path, repository=repository,
                                 baseline=baseline, target=target, root=root, excludes=excludes, limits=limits)
    if any(not comparison.contains(p) for p in paths):
        raise ToolError("outside-git-scope", "Baseline paths must be within the source scope and outside its exclusions")
    observations = metadata(comparison.git, comparison.baseline, paths)
    blobs = _blobs(comparison, observations)
    retained = list(islice(_segments(observations, blobs), comparison.git.limits.max_records + 1))
    qualifications = comparison.warnings()
    if len(retained) > comparison.git.limits.max_records:
        retained.pop()
        qualifications.append({"code": "change-record-limit", "detail": "Additional baseline segments were omitted; increase the record bound or select fewer files"})
    content_complete = not qualifications and all(item["state"] == "text" for item in observations.values())
    context = {**comparison.context(), "paths": list(paths), "content_complete": content_complete,
               "qualifications": qualifications}
    return page_entries(retained, query=[context, observations], operation="git.before", context=context,
                        max_bytes=max_bytes, limit=limit, cursor=cursor)


def _blobs(comparison: Comparison, observations: dict[str, dict]) -> dict[str, str]:
    """Check sizes before asking cat-file for bounded regular-file contents."""
    git = comparison.git
    objects = list(dict.fromkeys(item["object"] for item in observations.values() if item["state"] == "pending"))
    if not objects:
        return {}
    checks = git.read("cat-file", "--batch-check", data="".join(oid + "\n" for oid in objects).encode()).splitlines()
    if len(checks) != len(objects):
        raise ToolError("invalid-git-output", "Incomplete baseline blob metadata")
    sizes, states = {}, {}
    try:
        for oid, line in zip(objects, checks, strict=True):
            if line == f"{oid} missing".encode():
                sizes[oid], states[oid] = None, "unavailable"
                continue
            observed, kind, count = line.decode("ascii").split()
            if observed != oid or kind != "blob" or not count.isdecimal():
                raise ValueError("invalid blob metadata")
            sizes[oid] = int(count)
            states[oid] = "oversized" if sizes[oid] > git.limits.max_blob_bytes else "pending"
    except (ValueError, UnicodeError) as exc:
        raise ToolError("invalid-git-output", "Malformed baseline blob metadata") from exc
    selected = [oid for oid in objects if states[oid] == "pending"]
    # Include headers and delimiters in the prediction. The process adapter
    # independently bounds stdout plus stderr if Git emits extra diagnostics.
    if sum(sizes[oid] + len(oid) + len(str(sizes[oid])) + 8 for oid in selected) > git.remaining:
        raise ToolError("git-work-limit", "Baseline content exceeds the remaining Git byte budget; select fewer files")
    data = git.read("cat-file", "--batch", data="".join(oid + "\n" for oid in selected).encode()) if selected else b""
    texts, offset = {}, 0
    for oid in selected:
        header = f"{oid} blob {sizes[oid]}\n".encode()
        if data[offset:offset + len(header)] != header:
            raise ToolError("invalid-git-output", "Baseline blob changed availability during the read")
        offset += len(header)
        raw = data[offset:offset + sizes[oid]]
        offset += sizes[oid]
        if data[offset:offset + 1] != b"\n":
            raise ToolError("invalid-git-output", "Incomplete baseline blob payload")
        offset += 1
        if b"\0" in raw:
            states[oid] = "binary"
        else:
            try:
                texts[oid] = raw.decode("utf-8")
                states[oid] = "text"
            except UnicodeError:
                states[oid] = "non-utf8"
    if offset != len(data):
        raise ToolError("invalid-git-output", "Unexpected baseline blob payload")
    for item in observations.values():
        if item["state"] == "pending":
            item.update(size=sizes[item["object"]], state=states[item["object"]])
    return texts


def _segments(observations: dict[str, dict], texts: dict[str, str]):
    for item in observations.values():
        if item["state"] != "text":
            yield item
            continue
        text = texts[item["object"]]
        line, column = 1, 1
        # Stable segment boundaries let ordinary entry pagination deliver old
        # evidence without a second cursor protocol or temporary filesystem copy.
        for offset in range(0, max(1, len(text)), 512):
            part = text[offset:offset + 512]
            yield {**item, "start_line": line, "start_column": column,
                   "end_line": line + part[:-1].count("\n"), "text": part}
            if "\n" in part:
                line += part.count("\n")
                column = len(part) - part.rfind("\n")
            else:
                column += len(part)
