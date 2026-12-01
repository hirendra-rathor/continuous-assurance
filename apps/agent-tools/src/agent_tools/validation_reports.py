"""Read retained validation reports through lossless bounded diagnostic pages.

The report remains the audit source. Summaries preserve whole actionable
diagnostics; explicit JSON fragments let the reader retrieve an oversized one.
"""

from hashlib import sha256
import json
from pathlib import Path

from .errors import ToolError
from continuous_assurance.repository_files import bounded_file_read

from .paths import directory, open_member
from .files import _budget, _cursor, _position, _size, encoded


def diagnostics(report):
    """Return errors before warnings without changing the saved diagnostics."""
    return sorted(report["diagnostics"], key=lambda item: item["severity"] != "error")


def read_report(path: Path):
    with open_member(directory(path.parent), path.name) as stream:
        raw = bounded_file_read(stream)
    try:
        value = json.loads(raw)
        check_report(value, path)
        return value
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise ToolError("invalid-validation-report", f"{path}: {exc}") from exc


def diagnostic_page(path: Path, *, max_bytes=12000, limit=25, cursor=None):
    """Page errors then warnings; concatenate oversized diagnostic JSON fragments."""
    _budget(max_bytes)
    if type(limit) is not int or limit < 1:
        raise ToolError("invalid-limit", "limit must be a positive integer")
    report = read_report(path)
    items = diagnostics(report)
    query = sha256(encoded([str(path.resolve()), report]).encode()).hexdigest()
    position = _position(cursor, query, [0, 0])
    if (not isinstance(position, list) or len(position) != 2
            or any(type(v) is not int or v < 0 for v in position)
            or position[0] > len(items) or (position[0] == len(items) and position[1])):
        raise ToolError("invalid-cursor", "Invalid diagnostic position")
    index, offset = position
    entries = []

    def envelope(next_index, next_offset=0, fragments=None, *, include_entries=True):
        done = next_index == len(items)
        return {"operation": "validation.diagnostics", "report": str(path),
                "diagnostics": entries if include_entries else [], "fragments": fragments or [], "total": len(items),
                "complete": done, "next_cursor": None if done else _cursor(query, [next_index, next_offset])}

    if _size(envelope(index, offset)) > max_bytes:
        raise ToolError("response-budget-too-small", "Diagnostic page metadata exceeds max-bytes")
    size = 0
    for _ in range(limit):
        if index == len(items):
            return envelope(index)
        text = encoded(items[index])
        if offset >= len(text):
            raise ToolError("invalid-cursor", "Diagnostic position exceeds its length")
        added = len(text.encode()) + bool(entries)
        # The envelope already includes accumulated entries, so calculate its
        # fixed portion only once per candidate instead of encoding those entries.
        base = _size(envelope(index + 1, include_entries=False))
        if offset == 0 and base + size + added <= max_bytes:
            entries.append(items[index])
            size += added
            index += 1
            continue
        if entries:
            return envelope(index)

        # Fragments are evaluated synchronously for this iteration's diagnostic.
        def fragment(end):
            done = end == len(text)  # noqa: B023
            return envelope(index + 1 if done else index, 0 if done else end, [{  # noqa: B023
                "diagnostic_index": index, "offset": offset, "text": text[offset:end], "complete": done}])  # noqa: B023

        low, high = offset, min(len(text), offset + max_bytes)
        while low < high:
            middle = (low + high + 1) // 2
            if _size(fragment(middle)) <= max_bytes:
                low = middle
            else:
                high = middle - 1
        if low == offset:
            raise ToolError("response-budget-too-small", "Diagnostic fragment metadata exceeds max-bytes")
        return fragment(low)
    return envelope(index)


def check_report(report, path):
    """Check the shared report envelope without reading or following its path.

    Readers validate any additional fields they consume after this fail-fast
    check.
    """
    if (not isinstance(report, dict) or report.get("outcome") not in ("pass", "fail", "incomplete")
            or report.get("coverage") not in ("complete", "partial")
            or not isinstance(report.get("diagnostics"), list)):
        raise ToolError("invalid-validation-report", f"{path}: Expected a validation report")
    for item in report["diagnostics"]:
        if (not isinstance(item, dict) or not isinstance(item.get("code"), str)
                or item.get("severity") not in ("error", "warning")
                or not isinstance(item.get("message"), str)):
            raise ToolError("invalid-validation-report", f"{path}: Invalid diagnostic")
