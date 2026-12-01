"""Declare native graph checks and the findings that block dependent work."""

from collections.abc import Callable
from dataclasses import dataclass

from ..contract_validation.corpus.facet_files import validate_facet_files
from ..contract_validation.corpus.content_references import content_reference_errors
from .bindings import area_dependencies, graph_locations


@dataclass(frozen=True)
class NativeCheck:
    name: str
    evaluate: Callable
    prerequisite_codes: tuple[str, ...]


GRAPH_CHECKS = (
    NativeCheck(
        "content-references",
        lambda root, facts, plan: content_reference_errors(facts),
        ("corpus.graph-structure-invalid",),
    ),
    NativeCheck(
        "facet-ownership",
        lambda root, facts, plan: validate_facet_files(root, facts),
        ("corpus.node-identity-duplicate", "corpus.facet-owner-invalid"),
    ),
    NativeCheck(
        "area-dependencies",
        lambda root, facts, plan: area_dependencies(facts, plan),
        ("corpus.graph-structure-invalid", "corpus.policy-selection-invalid"),
    ),
    NativeCheck(
        "source-locations",
        lambda root, facts, plan: graph_locations(facts, plan),
        ("corpus.graph-location-invalid",),
    ),
)
