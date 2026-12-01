"""Graph identity and reference checks for review-document projections."""

from __future__ import annotations

from typing import Any

from .validation_fields import (
    ReviewContractIssue,
    array,
    identifier,
    json_object,
    keys,
    nonempty_string,
    object_value,
    record_unique,
    references,
)


def validate_graph(
    value: Any,
    source_ids: set[str],
    issues: list[ReviewContractIssue],
) -> set[str]:
    graph = object_value(value, "$.graph", issues)
    if graph is None:
        return set()
    keys(
        graph,
        "$.graph",
        required={"id", "nodes", "edges", "groups", "data", "presentation"},
        issues=issues,
    )
    nonempty_string(graph.get("id"), "$.graph.id", issues)
    json_object(graph.get("data"), "$.graph.data", issues)
    json_object(graph.get("presentation"), "$.graph.presentation", issues)

    occurrences: set[str] = set()
    node_occurrences = _validate_nodes(
        graph.get("nodes"),
        source_ids,
        occurrences,
        issues,
    )
    _validate_edges(
        graph.get("edges"),
        source_ids,
        node_occurrences,
        occurrences,
        issues,
    )
    _validate_groups(graph.get("groups"), node_occurrences, issues)
    return occurrences


def _validate_nodes(
    value: Any,
    source_ids: set[str],
    occurrences: set[str],
    issues: list[ReviewContractIssue],
) -> set[str]:
    items = array(value, "$.graph.nodes", issues)
    node_occurrences: set[str] = set()
    required = {
        "occurrence_id",
        "semantic_id",
        "label",
        "role",
        "source_ids",
        "data",
        "presentation",
    }
    for index, value in enumerate(items):
        path = f"$.graph.nodes[{index}]"
        node = object_value(value, path, issues)
        if node is None:
            continue
        keys(node, path, required=required, issues=issues)
        occurrence = identifier(
            node.get("occurrence_id"),
            f"{path}.occurrence_id",
            issues,
        )
        record_unique(occurrence, occurrences, f"{path}.occurrence_id", issues)
        if occurrence is not None:
            node_occurrences.add(occurrence)
        identifier(node.get("semantic_id"), f"{path}.semantic_id", issues)
        nonempty_string(node.get("label"), f"{path}.label", issues)
        identifier(node.get("role"), f"{path}.role", issues)
        references(
            node.get("source_ids"),
            source_ids,
            f"{path}.source_ids",
            "source",
            issues,
        )
        json_object(node.get("data"), f"{path}.data", issues)
        json_object(node.get("presentation"), f"{path}.presentation", issues)
    return node_occurrences


def _validate_edges(
    value: Any,
    source_ids: set[str],
    node_occurrences: set[str],
    occurrences: set[str],
    issues: list[ReviewContractIssue],
) -> None:
    items = array(value, "$.graph.edges", issues)
    required = {
        "occurrence_id",
        "semantic_id",
        "source_occurrence_id",
        "target_occurrence_id",
        "label",
        "role",
        "directed",
        "source_ids",
        "data",
        "presentation",
    }
    for index, value in enumerate(items):
        path = f"$.graph.edges[{index}]"
        edge = object_value(value, path, issues)
        if edge is None:
            continue
        keys(edge, path, required=required, issues=issues)
        occurrence = identifier(
            edge.get("occurrence_id"),
            f"{path}.occurrence_id",
            issues,
        )
        record_unique(occurrence, occurrences, f"{path}.occurrence_id", issues)
        identifier(edge.get("semantic_id"), f"{path}.semantic_id", issues)
        nonempty_string(edge.get("label"), f"{path}.label", issues)
        identifier(edge.get("role"), f"{path}.role", issues)
        for field in ("source_occurrence_id", "target_occurrence_id"):
            endpoint = identifier(edge.get(field), f"{path}.{field}", issues)
            if endpoint is not None and endpoint not in node_occurrences:
                issues.append(
                    ReviewContractIssue(
                        f"{path}.{field}",
                        f"unknown node occurrence ID {endpoint!r}",
                    )
                )
        if not isinstance(edge.get("directed"), bool):
            issues.append(
                ReviewContractIssue(f"{path}.directed", "must be a boolean")
            )
        references(
            edge.get("source_ids"),
            source_ids,
            f"{path}.source_ids",
            "source",
            issues,
        )
        json_object(edge.get("data"), f"{path}.data", issues)
        json_object(edge.get("presentation"), f"{path}.presentation", issues)


def _validate_groups(
    value: Any,
    node_occurrences: set[str],
    issues: list[ReviewContractIssue],
) -> None:
    items = array(value, "$.graph.groups", issues)
    group_ids: set[str] = set()
    for index, value in enumerate(items):
        path = f"$.graph.groups[{index}]"
        group = object_value(value, path, issues)
        if group is None:
            continue
        keys(
            group,
            path,
            required={
                "id",
                "label",
                "node_occurrence_ids",
                "data",
                "presentation",
            },
            issues=issues,
        )
        group_id = identifier(group.get("id"), f"{path}.id", issues)
        record_unique(group_id, group_ids, f"{path}.id", issues)
        nonempty_string(group.get("label"), f"{path}.label", issues)
        references(
            group.get("node_occurrence_ids"),
            node_occurrences,
            f"{path}.node_occurrence_ids",
            "node occurrence",
            issues,
        )
        json_object(group.get("data"), f"{path}.data", issues)
        json_object(group.get("presentation"), f"{path}.presentation", issues)


def validate_diagnostics(
    value: Any,
    source_ids: set[str],
    occurrence_ids: set[str],
    issues: list[ReviewContractIssue],
) -> None:
    items = array(value, "$.diagnostics", issues)
    diagnostic_ids: set[str] = set()
    for index, value in enumerate(items):
        path = f"$.diagnostics[{index}]"
        diagnostic = object_value(value, path, issues)
        if diagnostic is None:
            continue
        keys(
            diagnostic,
            path,
            required={
                "id",
                "severity",
                "message",
                "code",
                "source_ids",
                "occurrence_ids",
                "data",
            },
            issues=issues,
        )
        diagnostic_id = identifier(
            diagnostic.get("id"),
            f"{path}.id",
            issues,
        )
        record_unique(
            diagnostic_id,
            diagnostic_ids,
            f"{path}.id",
            issues,
        )
        if diagnostic.get("severity") not in {"info", "warning", "error"}:
            issues.append(
                ReviewContractIssue(
                    f"{path}.severity",
                    "must be one of 'info', 'warning', or 'error'",
                )
            )
        nonempty_string(diagnostic.get("message"), f"{path}.message", issues)
        code = diagnostic.get("code")
        if code is not None:
            identifier(code, f"{path}.code", issues)
        references(
            diagnostic.get("source_ids"),
            source_ids,
            f"{path}.source_ids",
            "source",
            issues,
        )
        references(
            diagnostic.get("occurrence_ids"),
            occurrence_ids,
            f"{path}.occurrence_ids",
            "occurrence",
            issues,
        )
        json_object(diagnostic.get("data"), f"{path}.data", issues)
