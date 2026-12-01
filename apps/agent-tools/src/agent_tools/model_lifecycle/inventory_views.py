"""Group expanded inventory members into bounded pages without storing a file ledger."""
from copy import deepcopy
import json

from ..errors import ToolError
from ..files import _cursor, _position, _size, encoded


def group_files(entries: list[dict]) -> list[dict]:
    """Group only identical facts and judgments, without inferring classifications."""
    groups = {}
    for entry in sorted(entries, key=lambda item: item["path"]):
        shared = {key: value for key, value in entry.items() if key != "path"}
        key = json.dumps(shared, sort_keys=True)
        if key not in groups:
            groups[key] = {"paths": [], **deepcopy(shared)}
        groups[key]["paths"].append(entry["path"])
    return list(groups.values())

def page_groups(groups: list[dict], *, query: object, max_bytes: int, limit: int,
                cursor: str | None, operation="lifecycle.inventory.query", context=None) -> dict:
    """Page explicit members, repeating a group's shared fields once per slice."""
    total = sum(len(group["paths"]) for group in groups)
    start = _position(cursor, query, 0)
    if type(start) is not int or not 0 <= start <= total:
        raise ToolError("invalid-cursor", "Invalid group member position")
    result = {**(context or {}), "operation": operation, "view": "groups", "entries": [],
              "total_files": total, "total_groups": len(groups), "returned_files": 0,
              "complete": start == total, "next_cursor": None}
    if _size(result) > max_bytes:
        raise ToolError("response-budget-too-small", "Response context exceeds max-bytes")
    offset, entry_bytes = 0, 0
    for group in groups:
        size = len(group["paths"])
        first = max(0, start - offset)
        offset += size
        if first >= size:
            continue
        item = {**group, "paths": [], "paths_total": size, "paths_offset": first}
        for path in group["paths"][first:]:
            returned = result["returned_files"] + 1
            done = start + returned == total
            envelope = {**result, "entries": [], "returned_files": returned, "complete": done,
                        "next_cursor": None if done else _cursor(query, start + returned)}
            # Count each path once, including separators and the full envelope.
            added = len(encoded(path).encode()) + bool(item["paths"])
            if not item["paths"]:
                added += len(encoded(item).encode()) + bool(result["entries"])
            if returned > limit or _size(envelope) + entry_bytes + added > max_bytes:
                if not result["entries"]:
                    raise ToolError("response-budget-too-small", "One path and its shared fields exceed max-bytes")
                return result
            if not item["paths"]:
                result["entries"].append(item)
            item["paths"].append(path)
            entry_bytes += added
            result.update(returned_files=returned, complete=done, next_cursor=envelope["next_cursor"])
    return result
