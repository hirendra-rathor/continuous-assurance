"""Deterministic continuation addresses bound to a snapshot and complete request.

Cursors are bookmarks, not authorization tokens. Decoding validates the request
binding and range; each page reuses or replays the same bounded computation.
"""

from base64 import urlsafe_b64decode, urlsafe_b64encode
from bisect import bisect_right
from hashlib import sha256
import json

from ..diagnostics import canonical_json
from .models import GraphAccessError


def binding(payload):
    return sha256(canonical_json({k: v for k, v in payload.items() if k != "cursor"}).encode()).hexdigest()


def encode_cursor(request, offset):
    return urlsafe_b64encode(canonical_json({"request": binding(request), "offset": offset}).encode()).decode().rstrip("=")


def decode_cursor(request):
    cursor = request.get("cursor")
    if cursor is None:
        return 0
    try:
        value = json.loads(urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4)))
        if (not isinstance(value, dict) or set(value) != {"request", "offset"}
                or value["request"] != binding(request)
                or type(value["offset"]) is not int or value["offset"] < 1
                or encode_cursor(request, value["offset"]) != cursor):
            raise ValueError("invalid continuation")
        return value["offset"]
    except (ValueError, TypeError, KeyError, UnicodeError) as exc:
        raise GraphAccessError("invalid-cursor", "The cursor does not identify a continuation of this snapshot and query.") from exc


def record_position(evaluation, offset):
    """Translate a support bookmark to its outer record index for consumer progress."""
    return bisect_right(evaluation.summary_offsets, offset) - 1 if evaluation.summary_offsets else offset


def record_page(evaluation, offset, limit, support_limit):
    """Page records and, for summaries, a shared budget of nested supports.

    Summary offsets count supporting contributions, or one unit for an authored
    record. Prefix counts allow seeking without scanning or copying all supports.
    """
    records, offsets = evaluation.records, evaluation.summary_offsets
    size = offsets[-1] if offsets else len(records)
    if offset and offset >= size:
        raise GraphAccessError("invalid-cursor", "The continuation is outside this query's bounded result.")
    if not offsets:
        stop = min(offset + limit, size)
        return records[offset:stop], stop if stop < size else None
    position, used, page = record_position(evaluation, offset), 0, []
    while position < len(records) and len(page) < limit:
        record = records[position]
        if record["category"] == "derived":
            if used == support_limit:
                break
            start = offset - offsets[position]
            supports = record["supports"][start:start + support_limit - used]
            page.append({**record, "supports": supports, "count": len(supports),
                         "support_offset": start, "total_supports": len(record["supports"])})
            used += len(supports)
            offset += len(supports)
            if offset < offsets[position + 1]:
                break
        else:
            page.append(record)
            offset += 1
        position += 1
    return tuple(page), offset if offset < size else None
