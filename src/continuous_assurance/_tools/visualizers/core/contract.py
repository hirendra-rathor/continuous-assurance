"""Typed builders for the derived visualizer transport contract.

The contract carries a deterministic review projection. Domain artifacts remain
authoritative; ``data`` holds adapter-owned derived detail while
``presentation`` holds renderer hints. Both are intentionally opaque to the
shared core.
Producers and consumers ship together; the payload has no separate compatibility version.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping, TypeAlias


REVIEW_DOCUMENT_KIND = "review-document"

JsonObject: TypeAlias = Mapping[str, Any]


def _object(value: JsonObject) -> dict[str, Any]:
    return dict(value)


@dataclass(frozen=True, slots=True)
class ReviewSource:
    id: str
    label: str
    locator: str
    data: JsonObject = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "label": self.label,
            "locator": self.locator,
            "data": _object(self.data),
        }


@dataclass(frozen=True, slots=True)
class ReviewNode:
    occurrence_id: str
    semantic_id: str
    label: str
    role: str = "default"
    source_ids: tuple[str, ...] = ()
    data: JsonObject = field(default_factory=dict)
    presentation: JsonObject = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "occurrence_id": self.occurrence_id,
            "semantic_id": self.semantic_id,
            "label": self.label,
            "role": self.role,
            "source_ids": list(self.source_ids),
            "data": _object(self.data),
            "presentation": _object(self.presentation),
        }


@dataclass(frozen=True, slots=True)
class ReviewEdge:
    occurrence_id: str
    semantic_id: str
    source_occurrence_id: str
    target_occurrence_id: str
    label: str
    role: str = "default"
    directed: bool = True
    source_ids: tuple[str, ...] = ()
    data: JsonObject = field(default_factory=dict)
    presentation: JsonObject = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "occurrence_id": self.occurrence_id,
            "semantic_id": self.semantic_id,
            "source_occurrence_id": self.source_occurrence_id,
            "target_occurrence_id": self.target_occurrence_id,
            "label": self.label,
            "role": self.role,
            "directed": self.directed,
            "source_ids": list(self.source_ids),
            "data": _object(self.data),
            "presentation": _object(self.presentation),
        }


@dataclass(frozen=True, slots=True)
class ReviewGroup:
    id: str
    label: str
    node_occurrence_ids: tuple[str, ...] = ()
    data: JsonObject = field(default_factory=dict)
    presentation: JsonObject = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "label": self.label,
            "node_occurrence_ids": list(self.node_occurrence_ids),
            "data": _object(self.data),
            "presentation": _object(self.presentation),
        }


@dataclass(frozen=True, slots=True)
class ReviewGraph:
    id: str
    nodes: tuple[ReviewNode, ...] = ()
    edges: tuple[ReviewEdge, ...] = ()
    groups: tuple[ReviewGroup, ...] = ()
    data: JsonObject = field(default_factory=dict)
    presentation: JsonObject = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "nodes": [node.to_dict() for node in self.nodes],
            "edges": [edge.to_dict() for edge in self.edges],
            "groups": [group.to_dict() for group in self.groups],
            "data": _object(self.data),
            "presentation": _object(self.presentation),
        }


@dataclass(frozen=True, slots=True)
class ReviewDiagnostic:
    id: str
    severity: str
    message: str
    code: str | None = None
    source_ids: tuple[str, ...] = ()
    occurrence_ids: tuple[str, ...] = ()
    data: JsonObject = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "severity": self.severity,
            "message": self.message,
            "code": self.code,
            "source_ids": list(self.source_ids),
            "occurrence_ids": list(self.occurrence_ids),
            "data": _object(self.data),
        }


@dataclass(frozen=True, slots=True)
class ReviewDocument:
    id: str
    label: str
    graph: ReviewGraph
    capabilities: tuple[str, ...] = ()
    sources: tuple[ReviewSource, ...] = ()
    diagnostics: tuple[ReviewDiagnostic, ...] = ()
    data: JsonObject = field(default_factory=dict)
    presentation: JsonObject = field(default_factory=dict)
    kind: str = REVIEW_DOCUMENT_KIND

    def to_dict(self) -> dict[str, Any]:
        """Return the stable JSON-ready representation.

        Call :func:`validate_review_document` before exchange. Keeping
        validation explicit lets adapters accumulate a document before checking
        reference integrity once at their output boundary.
        """

        return {
            "kind": self.kind,
            "id": self.id,
            "label": self.label,
            "capabilities": list(self.capabilities),
            "graph": self.graph.to_dict(),
            "sources": [source.to_dict() for source in self.sources],
            "diagnostics": [
                diagnostic.to_dict() for diagnostic in self.diagnostics
            ],
            "data": _object(self.data),
            "presentation": _object(self.presentation),
        }
