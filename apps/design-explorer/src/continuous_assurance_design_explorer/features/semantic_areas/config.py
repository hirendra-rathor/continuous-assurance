"""Typed semantic-area inputs supplied by Design Explorer."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AreaSource:
    """One navigation selection with display fallback for unavailable definitions."""

    id: str
    label: str
