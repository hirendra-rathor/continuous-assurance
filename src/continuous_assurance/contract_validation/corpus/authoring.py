"""Run source selection, normalization, and universal authoring checks together."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from continuous_assurance.contract_validation.schema_uris import schema_id
from ...corpus_markdown import parse_sources
from ...corpus_sources import SourceSelection, load_sources
from ...diagnostics import ordered_diagnostics
from .structural import decode_corpus
from ...corpus_markdown.structural_declarations import LocatedDeclaration


@dataclass(frozen=True)
class AuthoringResult:
    source_facts: dict
    validation_result: dict
    declarations: tuple[LocatedDeclaration, ...]


def check_corpus(selection: SourceSelection, *, tooling_root: Path) -> AuthoringResult:
    """Return captured source facts and a report with partial coverage.

    Independent usable files are checked after selection or parsing faults.
    An unusable source-fact envelope stops source-dependent checks. Invalid
    governing schemas raise SchemaConfigurationError; they are a tool setup
    failure, not a diagnosis of authored content.
    """
    loaded = load_sources(selection, tooling_root=tooling_root)
    facts, errors = parse_sources(loaded)
    declarations, failures = decode_corpus(
        tooling_root,
        facts,
        corpus_files=loaded.corpus_files,
        area_bindings={area.id: area for area in loaded.areas},
        area_models={
            area.id: area.model for area in loaded.areas if area.model is not None
        },
    )
    errors.extend(failures)
    diagnostics = ordered_diagnostics(errors)
    report = {
        "schema": schema_id("validation-result"),
        "inputs": facts["inputs"],
        "scope": {
            "perspectives": sorted(
                d.value["id"]
                for d in declarations
                if d.value.get("node_kind") == "perspective"
            ),
            "files": [source.binding() for source in loaded.corpus_files],
        },
        "coverage": "partial",
        # The source phase includes Semantic Area policies, which this bounded
        # authoring command does not run. No whole phase is claimed complete.
        "phases": [],
        "outcome": "fail" if diagnostics else "incomplete",
        "diagnostics": diagnostics,
    }
    loaded.verify_unchanged()
    return AuthoringResult(facts, report, tuple(declarations))
