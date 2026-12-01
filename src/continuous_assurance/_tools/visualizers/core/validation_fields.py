"""Reusable field checks and deterministic contract issue reporting."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class ReviewContractIssue:
    path: str
    message: str

    def __str__(self) -> str:
        return f"{self.path}: {self.message}"


class ReviewContractError(ValueError):
    """One or more structural or reference-integrity failures."""

    def __init__(self, issues: Sequence[ReviewContractIssue]) -> None:
        self.issues = tuple(issues)
        super().__init__(
            "invalid review document:\n"
            + "\n".join(f"- {issue}" for issue in self.issues)
        )


def keys(
    value: Mapping[str, Any],
    path: str,
    *,
    required: set[str],
    issues: list[ReviewContractIssue],
) -> None:
    actual = set(value)
    for key in sorted(required - actual):
        issues.append(ReviewContractIssue(path, f"missing required field {key!r}"))
    for key in sorted(actual - required):
        issues.append(ReviewContractIssue(path, f"unknown field {key!r}"))


def object_value(
    value: Any,
    path: str,
    issues: list[ReviewContractIssue],
) -> Mapping[str, Any] | None:
    if isinstance(value, Mapping) and all(
        isinstance(key, str) for key in value
    ):
        return value
    issues.append(ReviewContractIssue(path, "must be an object with string keys"))
    return None


def array(
    value: Any,
    path: str,
    issues: list[ReviewContractIssue],
) -> Sequence[Any]:
    if isinstance(value, list):
        return value
    issues.append(ReviewContractIssue(path, "must be an array"))
    return ()


def nonempty_string(
    value: Any,
    path: str,
    issues: list[ReviewContractIssue],
) -> str | None:
    if isinstance(value, str) and value.strip():
        return value
    issues.append(ReviewContractIssue(path, "must be a non-empty string"))
    return None


def identifier(
    value: Any,
    path: str,
    issues: list[ReviewContractIssue],
) -> str | None:
    return nonempty_string(value, path, issues)


def constant(
    value: Any,
    expected: str,
    path: str,
    issues: list[ReviewContractIssue],
) -> None:
    if value != expected:
        issues.append(ReviewContractIssue(path, f"must equal {expected!r}"))


def unique_strings(
    value: Any,
    path: str,
    issues: list[ReviewContractIssue],
) -> set[str]:
    items = array(value, path, issues)
    identifiers: set[str] = set()
    for index, item in enumerate(items):
        item_id = identifier(item, f"{path}[{index}]", issues)
        record_unique(item_id, identifiers, f"{path}[{index}]", issues)
    return identifiers


def references(
    value: Any,
    known: set[str],
    path: str,
    label: str,
    issues: list[ReviewContractIssue],
) -> None:
    found = unique_strings(value, path, issues)
    for reference in sorted(found - known):
        issues.append(
            ReviewContractIssue(path, f"unknown {label} ID {reference!r}")
        )


def record_unique(
    value: str | None,
    seen: set[str],
    path: str,
    issues: list[ReviewContractIssue],
) -> None:
    if value is None:
        return
    if value in seen:
        issues.append(ReviewContractIssue(path, f"duplicate ID {value!r}"))
    seen.add(value)


def json_object(
    value: Any,
    path: str,
    issues: list[ReviewContractIssue],
) -> None:
    if not isinstance(value, Mapping) or not all(
        isinstance(key, str) for key in value
    ):
        issues.append(ReviewContractIssue(path, "must be a JSON object"))
        return
    _json_value(value, path, issues)


def _json_value(
    value: Any,
    path: str,
    issues: list[ReviewContractIssue],
) -> None:
    if value is None or isinstance(value, (str, bool, int)):
        return
    if isinstance(value, float):
        if not math.isfinite(value):
            issues.append(ReviewContractIssue(path, "must contain finite numbers"))
        return
    if isinstance(value, list):
        for index, item in enumerate(value):
            _json_value(item, f"{path}[{index}]", issues)
        return
    if isinstance(value, Mapping) and all(
        isinstance(key, str) for key in value
    ):
        for key, item in value.items():
            _json_value(item, f"{path}.{key}", issues)
        return
    issues.append(ReviewContractIssue(path, "must contain only JSON values"))
