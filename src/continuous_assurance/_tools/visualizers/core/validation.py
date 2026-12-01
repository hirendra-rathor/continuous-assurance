"""Public validation boundary for the derived review-document contract."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from .contract import (
    REVIEW_DOCUMENT_KIND,
    ReviewDocument,
)
from .graph_validation import validate_diagnostics, validate_graph
from .validation_fields import (
    ReviewContractError,
    ReviewContractIssue,
    array,
    constant,
    identifier,
    json_object,
    keys,
    nonempty_string,
    object_value,
    record_unique,
    unique_strings,
)


def validate_review_document(
    document: ReviewDocument | Mapping[str, Any],
) -> None:
    """Validate one serialized review projection.

    Unknown contract fields are rejected. Adapter-specific information belongs
    under ``data`` and renderer-only hints belong under ``presentation``.
    Semantic identifiers may repeat; occurrence identifiers may not.
    """

    payload = (
        document.to_dict()
        if isinstance(document, ReviewDocument)
        else document
    )
    issues: list[ReviewContractIssue] = []
    root = object_value(payload, "$", issues)
    if root is None:
        raise ReviewContractError(issues)

    keys(
        root,
        "$",
        required={
            "kind",
            "id",
            "label",
            "capabilities",
            "graph",
            "sources",
            "diagnostics",
            "data",
            "presentation",
        },
        issues=issues,
    )
    constant(root.get("kind"), REVIEW_DOCUMENT_KIND, "$.kind", issues)
    nonempty_string(root.get("id"), "$.id", issues)
    nonempty_string(root.get("label"), "$.label", issues)
    unique_strings(root.get("capabilities"), "$.capabilities", issues)
    json_object(root.get("data"), "$.data", issues)
    json_object(root.get("presentation"), "$.presentation", issues)

    source_ids = _validate_sources(root.get("sources"), issues)
    occurrence_ids = validate_graph(root.get("graph"), source_ids, issues)
    validate_diagnostics(
        root.get("diagnostics"),
        source_ids,
        occurrence_ids,
        issues,
    )

    if issues:
        raise ReviewContractError(issues)


def _validate_sources(
    value: Any,
    issues: list[ReviewContractIssue],
) -> set[str]:
    items = array(value, "$.sources", issues)
    identifiers: set[str] = set()
    for index, value in enumerate(items):
        path = f"$.sources[{index}]"
        source = object_value(value, path, issues)
        if source is None:
            continue
        keys(
            source,
            path,
            required={"id", "label", "locator", "data"},
            issues=issues,
        )
        source_id = identifier(source.get("id"), f"{path}.id", issues)
        record_unique(source_id, identifiers, f"{path}.id", issues)
        nonempty_string(source.get("label"), f"{path}.label", issues)
        nonempty_string(source.get("locator"), f"{path}.locator", issues)
        json_object(source.get("data"), f"{path}.data", issues)
    return identifiers


__all__ = [
    "ReviewContractError",
    "ReviewContractIssue",
    "validate_review_document",
]
