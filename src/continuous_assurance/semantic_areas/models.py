"""Reusable kind, field, and predicate definitions consumed by corpus readers."""

from __future__ import annotations

from dataclasses import dataclass, field
from .names import endpoint_node_kind


@dataclass(frozen=True)
class FieldDefinition:
    type: str
    required: bool = True
    target: str | None = None
    values: tuple[str, ...] = ()
    minimum: int = 0
    fields: dict[str, FieldDefinition] = field(default_factory=dict)
    description: str = ""
    # Profile fields retain their declaration and constrain heading children.
    heading: str = ""
    location: dict = field(default_factory=dict)
    content_type: str | None = None
    columns: dict[str, FieldDefinition] = field(default_factory=dict)
    strict: bool = False


@dataclass(frozen=True)
class AspectDefinition:
    fields: dict[str, FieldDefinition]
    required: bool = False
    allow_empty_evidence: bool = False
    description: str = ""
    location: dict = field(default_factory=dict)
    multiplicity: str = ""
    heading: str = ""


@dataclass(frozen=True)
class PredicateDefinition:
    source_kinds: tuple[str, ...]
    target_kinds: tuple[str, ...]
    meaning: str
    outgoing_count: str
    cross_perspective: bool
    cross_repository: bool
    cycles: str
    location: dict = field(default_factory=dict)
    label: str | None = None

    def registry_record(self, identity: str) -> dict:
        record = {
            "id": identity,
            "category": "predicate",
            "location": self.location,
            "description": self.meaning,
            "outgoing_count": self.outgoing_count,
            "cross_perspective": self.cross_perspective,
            "cross_repository": self.cross_repository,
            "cycles": self.cycles,
        }
        if self.label is not None:
            record["label"] = self.label
        for side, kinds in (("source", self.source_kinds), ("target", self.target_kinds)):
            node_kind = endpoint_node_kind(kinds[0])
            record[f"{side}_kinds"] = [node_kind]
            record[f"{side}_{node_kind}_kinds"] = list(kinds)
        return record


@dataclass(frozen=True)
class FacetKindDefinition:
    label: str
    concern: str
    boundary: str
    location: dict = field(default_factory=dict)
    section: str = ""


@dataclass(frozen=True)
class ModelDefinition:
    id: str
    version: str
    facets: dict[str, dict[str, AspectDefinition]]
    predicates: dict[str, PredicateDefinition] = field(default_factory=dict)
    facet_kinds: dict[str, FacetKindDefinition] = field(default_factory=dict)
    layout: dict = field(default_factory=dict, compare=False)
