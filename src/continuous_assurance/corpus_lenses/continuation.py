"""Bind lens continuations to the request, captured policy, and graph cursor."""

from base64 import urlsafe_b64decode, urlsafe_b64encode
from hashlib import sha256
import json

from ..diagnostics import canonical_json
from .models import LensError


def _binding(query, definition):
    request = query.to_payload()
    request.pop("cursor", None)
    return sha256(canonical_json([request, definition.to_payload()]).encode()).hexdigest()


def encode(query, definition, cursor):
    if cursor is None:
        return None
    data = {"request": _binding(query, definition), "graph_cursor": cursor}
    return urlsafe_b64encode(canonical_json(data).encode()).decode().rstrip("=")


def decode(query, definition):
    if query.cursor is None:
        return None
    try:
        value = json.loads(urlsafe_b64decode(query.cursor + "=" * (-len(query.cursor) % 4)))
        if (not isinstance(value, dict) or set(value) != {"request", "graph_cursor"}
                or value["request"] != _binding(query, definition)
                or not isinstance(value["graph_cursor"], str) or not value["graph_cursor"]
                or encode(query, definition, value["graph_cursor"]) != query.cursor):
            raise ValueError("invalid binding")
        return value["graph_cursor"]
    except (ValueError, TypeError, KeyError, UnicodeError) as exc:
        raise LensError("invalid-cursor", "The cursor belongs to another lens, policy, focus, or snapshot.") from exc
