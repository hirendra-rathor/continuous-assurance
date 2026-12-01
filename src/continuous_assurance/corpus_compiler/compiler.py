"""Compose captured sources, shared declaration checks, and graph projection."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field, replace
from pathlib import Path

from continuous_assurance.contract_validation.schema_uris import schema_id
from ..corpus_preparation import PreparedCorpus, prepare_corpus
from ..contract_validation.schemas import payload_validation_scope, validate_payload
from ..corpus_markdown import parse_sources
from ..source_models import FileSelection
from ..corpus_sources import LoadedSources, SourceSelection, load_sources
from ..diagnostics import canonical_json, diagnostic, document_location, ordered_diagnostics
from .materialization import materialize
from .references import resolve_references
from .registries import UNIVERSAL_REGISTRY, project_registries
from .scopes import PerspectiveCompilation, ScopeIndex


@dataclass(frozen=True)
class CompilationResult:
    source_facts: dict
    # None means the boundary was unusable; a partial dict remains inspectable.
    graph_facts: dict | None
    diagnostics: tuple[dict, ...]
    scope_index: ScopeIndex = field(repr=False, compare=False)
    scopes: tuple[PerspectiveCompilation, ...] = ()


def compilation_selection(selection: SourceSelection) -> SourceSelection:
    """Request the universal registry through the existing loader interface."""
    return replace(
        selection, registries=tuple(sorted({*selection.registries, UNIVERSAL_REGISTRY}))
    )


@payload_validation_scope()
def compile_corpus(
    selection: SourceSelection, *, tooling_root: Path
) -> CompilationResult:
    """Convenience orchestration; compilation itself never acquires sources."""
    loaded = load_sources(compilation_selection(selection), tooling_root=tooling_root)
    facts, errors = parse_sources(loaded)
    result = compile_sources(loaded, facts, tooling_root=tooling_root, diagnostics=errors)
    loaded.verify_unchanged()
    return result


@payload_validation_scope()
def compile_sources(
    loaded: LoadedSources | PreparedCorpus,
    source_facts: dict | None = None,
    *,
    tooling_root: Path,
    diagnostics: list[dict] | tuple[dict, ...] = (),
) -> CompilationResult:
    """Compile supplied source facts and upstream area objects into graph facts.

    Callers supply values from load_sources/parse_sources, not independently
    assembled syntax. Captured text and bindings must agree. A malformed envelope
    or mixed capture stops dependent work. Other faults retain usable siblings.
    No semantic policy evaluation or validation pass is implied by completeness.
    Invalid governing schemas raise SchemaConfigurationError to the caller.
    """
    preparation = loaded if isinstance(loaded, PreparedCorpus) else prepare_corpus(
        loaded, source_facts, tooling_root=tooling_root, diagnostics=diagnostics,
    )
    loaded, facts = preparation.loaded, preparation.source_facts
    scope_index = ScopeIndex(loaded, tooling_root, contexts=preparation.declarations.contexts)
    errors = list(preparation.diagnostics)
    if not preparation.usable:
        return CompilationResult(facts, None, tuple(ordered_diagnostics(errors)), scope_index)
    captures = {item.source: item for item in loaded.documents}
    documents = {FileSelection(**d["source"]): d for d in facts["documents"]}
    prepared = preparation.declarations
    errors.extend(prepared.diagnostics)
    compilation_errors = []
    for binding in sorted(captures.keys() - documents.keys()):
        compilation_errors.append(
            diagnostic(
                "corpus.compilation-input-invalid",
                f"Captured Markdown {binding.repository}:{binding.path} has no usable source document.",
                location=document_location(binding),
            )
        )
    registries, faults, unavailable_scopes = project_registries(
        loaded, facts, tooling_root, definitions=preparation.definitions
    )
    compilation_errors.extend(faults)
    nodes, claims, edges, references, content_references, faults = materialize(
        loaded, facts, prepared, tooling_root
    )
    compilation_errors.extend(faults)
    compilation_errors.extend(
        resolve_references(
            nodes,
            claims,
            edges,
            registries,
            references,
            content_references,
            unavailable_registry_scopes=unavailable_scopes,
        )
    )

    def order(records, fields):
        # Canonical data breaks ties on invalid duplicate identities. A partial
        # projection must be deterministic too; no declaration wins the tie.
        return sorted(
            records, key=lambda r: (*[r[f] for f in fields], canonical_json(r))
        )

    graph = deepcopy(
        {
            "schema": schema_id("graph-facts"),
            "inputs": deepcopy(facts["inputs"]),
            "complete": loaded.complete
            and facts["complete"]
            and prepared.declarations_complete
            and not compilation_errors,
            "nodes": order(nodes, ("id",)),
            "claims": order(claims, ("id",)),
            "structural_edges": order(edges, ("predicate", "source", "target")),
            "content_references": order(content_references, ("source", "pointer", "target")),
            "registries": order(registries, ("category", "id")),
        }
    )
    invalid = validate_payload(tooling_root, "graph-facts", graph)
    errors.extend([*compilation_errors, *invalid])
    # An internal/exchange-shape failure cannot escape as consumer-ready facts.
    ordered_errors = tuple(ordered_diagnostics(errors))
    scopes = () if invalid else scope_index.compilation(
        loaded, facts, graph, ordered_errors, preparation.diagnostics,
    )
    return CompilationResult(facts, None if invalid else graph, ordered_errors, scope_index, scopes)
