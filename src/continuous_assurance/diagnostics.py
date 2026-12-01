"""Shared corpus diagnostics and their canonical ordering."""

from __future__ import annotations

import json
from typing import Any, Iterable


def document_location(binding) -> dict:
    """Locate a document-level finding at the start of its captured source."""
    return {
        **binding.binding(),
        "span": {"start": {"line": 1, "column": 1}, "end": {"line": 1, "column": 1}},
    }


def diagnostic(
    code: str,
    message: str,
    *,
    pointer: str = "",
    location: dict | None = None,
    subject: str | None = None,
) -> dict[str, Any]:
    value: dict[str, Any] = {
        "code": code,
        "severity": "warning" if code == "corpus.checkout-unverified" else "error",
        "owner": "corpus",
        "message": message,
        "pointer": pointer,
    }
    if location is not None:
        value["location"] = location
    if subject is not None:
        value["subject"] = subject
    return value


def canonical_json(value: Any) -> str:
    return (
        json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        )
        + "\n"
    )


def ordered_diagnostics(values: Iterable[dict]) -> list[dict]:
    def key(value: dict) -> tuple:
        location = value.get("location", {})
        start = location.get("span", {}).get("start", {})
        return (
            value["owner"],
            value["code"],
            value.get("subject", ""),
            location.get("repository", ""),
            location.get("path", ""),
            start.get("line", 0),
            start.get("column", 0),
            value.get("pointer", ""),
            value["message"],
            canonical_json(value),
        )

    unique = {canonical_json(value): value for value in values}
    return sorted(unique.values(), key=key)
