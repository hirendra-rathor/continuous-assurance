"""Project semantic-model viewer data into the shared review contract."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import PurePosixPath
from typing import Any

from continuous_assurance._tools.visualizers.core.contract import (
    ReviewDiagnostic,
    ReviewDocument,
    ReviewEdge,
    ReviewGraph,
    ReviewGroup,
    ReviewNode,
    ReviewSource,
)


def build_review_document(graph: Mapping[str, Any]) -> ReviewDocument:
    """Return a loss-preserving derived view of one semantic graph payload."""

    source_records: dict[str, ReviewSource] = {}

    def source_ids(record: Mapping[str, Any]) -> tuple[str, ...]:
        source = record.get("source")
        if not isinstance(source, Mapping):
            return ()
        path = str(source.get("path") or "")
        if not path:
            return ()
        line = source.get("line")
        locator = f"{path}#L{line}" if line is not None else path
        identifier = f"source:{locator}"
        if identifier not in source_records:
            label = PurePosixPath(path).name or path
            if line is not None:
                label = f"{label}:{line}"
            source_records[identifier] = ReviewSource(
                id=identifier,
                label=label,
                locator=locator,
            )
        return (identifier,)

    nodes = tuple(
        ReviewNode(
            occurrence_id=node["id"],
            semantic_id=node["id"],
            label=node["label"],
            role=node["kind"],
            source_ids=source_ids(node),
            data=_detail(node, {"id", "label", "kind", "source"}),
        )
        for node in graph["nodes"]
    )
    edges = tuple(
        ReviewEdge(
            occurrence_id=edge["id"],
            semantic_id=edge["relationship_id"],
            source_occurrence_id=edge["source_id"],
            target_occurrence_id=edge["target_id"],
            label=edge["predicate_label"],
            role=edge["predicate"],
            directed=edge["direction"] not in {"undirected", "symmetric"},
            source_ids=source_ids(edge),
            data=_detail(
                edge,
                {
                    "id",
                    "relationship_id",
                    "source_id",
                    "target_id",
                    "predicate",
                    "predicate_label",
                    "source",
                },
            ),
        )
        for edge in graph["edges"]
    )
    diagnostics = tuple(
        ReviewDiagnostic(
            id=diagnostic["id"],
            severity=_severity(diagnostic.get("severity")),
            message=diagnostic["message"],
            code=diagnostic.get("kind"),
            source_ids=source_ids(diagnostic),
            data=_detail(
                diagnostic,
                {"id", "severity", "message", "kind", "source"},
            ),
        )
        for diagnostic in graph["diagnostics"]
    )
    groups = tuple(
        ReviewGroup(
            id=area["id"],
            label=area["label"],
            node_occurrence_ids=tuple(area["node_ids"]),
            data=_detail(
                area,
                {"id", "label", "node_ids", "edge_ids"},
            ),
        )
        for area in graph["areas"]
    )

    document = ReviewDocument(
        id="semantic-model-review",
        label="Semantic model review",
        capabilities=(
            "diagnostics",
            "filter",
            "graph",
            "inspect",
            "pan-zoom",
            "search",
            "source-navigation",
        ),
        graph=ReviewGraph(
            id="semantic-model",
            nodes=nodes,
            edges=edges,
            groups=groups,
        ),
        sources=tuple(source_records.values()),
        diagnostics=diagnostics,
        data=_detail(
            graph,
            {"areas", "nodes", "edges", "diagnostics"},
        ),
    )
    return document


def _detail(
    record: Mapping[str, Any],
    excluded: set[str],
) -> dict[str, Any]:
    return {key: value for key, value in record.items() if key not in excluded}


def _severity(value: object) -> str:
    if isinstance(value, str) and value in {"info", "warning", "error"}:
        return value
    return "warning"
