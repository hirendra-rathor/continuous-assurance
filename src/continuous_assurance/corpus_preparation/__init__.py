"""Bind captured input, normalized facts and shared declarations for one build.

Preparation validates the capture boundary before decoding. Compilation and
source policies retain independent checks and consume the same prepared facts.
This object is build-local; consumer snapshots never retain acquisition state.
"""

from collections import Counter
from copy import deepcopy
from dataclasses import dataclass

from ..corpus_markdown import parse_sources
from ..corpus_sources import LoadedSources
from ..contract_validation.corpus import source_facts as fact_contract
from .declarations import PreparedSources, prepare_checked_sources
from .contexts import read_context_inventory
from ..diagnostics import diagnostic, document_location, ordered_diagnostics
from ..semantic_areas.resolution import CapturedDefinitions
from ..source_models import FileSelection

__all__ = ["PreparedCorpus", "prepare_corpus"]


@dataclass(frozen=True)
class PreparedCorpus:
    loaded: LoadedSources
    source_facts: dict
    declarations: PreparedSources
    definitions: CapturedDefinitions
    diagnostics: tuple[dict, ...]
    usable: bool


def prepare_corpus(loaded, source_facts=None, *, tooling_root, diagnostics=()):
    loaded = deepcopy(loaded)
    if source_facts is None:
        source_facts, parsed = parse_sources(loaded)
        diagnostics = (*diagnostics, *parsed)
    faults = fact_contract.validate_source_facts(tooling_root, source_facts)
    facts = source_facts if faults else deepcopy(source_facts)
    documents = {} if faults else {FileSelection(**d["source"]): d for d in facts["documents"]}
    if not faults:
        faults = _capture_errors(loaded, facts, {f.source: f for f in loaded.documents}, documents)
    definitions = CapturedDefinitions(
        loaded.areas, {(b.repository, b.path): d for b, d in documents.items()},
        tooling_root=tooling_root,
    )
    contexts = read_context_inventory(
        tooling_root, {capture.source: capture for capture in loaded.files},
        loaded.systems, layouts=dict(loaded.layouts),
    )
    declarations = PreparedSources((), (), False, False, contexts.contexts) if faults else prepare_checked_sources(
        tooling_root, facts, corpus_files=loaded.corpus_files,
        area_bindings={a.id: a for a in loaded.areas},
        area_models={a.id: a.model for a in loaded.areas if a.model is not None},
        definitions=definitions,
        context_inventory=contexts,
    )
    return PreparedCorpus(loaded, facts, declarations, definitions,
                          tuple(ordered_diagnostics([*loaded.diagnostics, *diagnostics, *faults])), not faults)


def _capture_errors(loaded, facts, captures, documents) -> list[dict]:
    errors = []
    if facts["inputs"] != loaded.inputs:
        errors.append(
            diagnostic(
                "corpus.compilation-input-invalid",
                "Source-fact input bindings disagree with the captured input selection.",
                pointer="/inputs",
            )
        )
    for binding, count in Counter(item.source for item in loaded.documents).items():
        if count > 1:
            errors.append(
                diagnostic(
                    "corpus.compilation-input-invalid",
                    f"Markdown {binding.repository}:{binding.path} has {count} captured entries; one capture is required.",
                    location=document_location(binding),
                )
            )
    for binding, document in documents.items():
        if binding not in captures:
            reason = "has no captured Markdown bytes"
        else:
            try:
                content = document["text"].encode("utf-8")
            except UnicodeError:
                reason = "cannot be encoded as UTF-8"
            else:
                if content == captures[binding].content:
                    continue
                reason = "differs from the captured Markdown bytes"
        errors.append(
            diagnostic(
                "corpus.compilation-input-invalid",
                f"Source document {binding.repository}:{binding.path} {reason}.",
                location=document_location(binding),
                pointer="/text",
            )
        )
    metadata_captures = {item.source: item for item in loaded.files}
    for item in facts.get("metadata", []):
        binding = FileSelection(**item["source"])
        capture = metadata_captures.get(binding)
        try:
            matches = (
                capture is not None and item["text"].encode("utf-8") == capture.content
            )
        except UnicodeError:
            matches = False
        if not matches:
            errors.append(
                diagnostic(
                    "corpus.compilation-input-invalid",
                    f"Context metadata {binding.repository}:{binding.path} differs from its captured bytes.",
                    location=document_location(binding),
                    pointer="/text",
                )
            )
    return errors
