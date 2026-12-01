"""Materialize declared records and the convention's explicit structural fields."""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path

from ..corpus_preparation.declarations import PreparedSources
from ..contract_validation.schemas import validate_payload
from ..source_markdown.positions import SourceText
from ..source_markdown.headings import document_headings
from ..source_models import FileSelection
from ..corpus_sources import LoadedSources
from ..diagnostics import diagnostic
from .structural import StructuralEdges
from .references import project_content_references


def materialize(
    loaded: LoadedSources, facts: dict, prepared: PreparedSources, tooling_root: Path
):
    nodes, claims, errors, content_references = [], [], [], []
    structural = StructuralEdges(tooling_root)
    for declaration in prepared.declarations:
        value = deepcopy(declaration.value)
        form = value.pop("form")
        value["location"] = deepcopy(declaration.location)
        if form == "relationship":
            claims.append(value)
        else:
            if form in ("facet", "aspect"):
                value["node_kind"] = form
            nodes.append(value)
            content_references.extend(project_content_references(declaration))

    documents = {FileSelection(**d["source"]): d for d in facts["documents"]}
    captures = {item.source: item for item in loaded.files}
    for area in loaded.areas:
        binding = area.manifest
        document = documents.get(area.model)
        titles = (
            []
            if document is None
            else [
                f
                for f in document_headings(document)
                if f["level"] == 1
            ]
        )
        if document is None or len(titles) != 1 or binding not in captures:
            errors.append(
                diagnostic(
                    "corpus.registry-input-invalid",
                    "An area requires its captured manifest and a parsed model with one title.",
                    subject=area.id,
                )
            )
            continue
        source = SourceText(captures[binding].content.decode("utf-8"))
        location = {**binding.binding(), "span": source.span(0, len(source.normalized))}
        definition = area.definition
        invalid = validate_payload(tooling_root, "semantic-area", definition)
        if (
            invalid
            or definition.get("id") != area.id
            or definition.get("version") != area.version
        ):
            errors.append(
                diagnostic(
                    "corpus.compilation-input-invalid",
                    "The supplied area definition must agree with its selected identity and version.",
                    subject=area.id,
                    location=location,
                )
            )
            continue
        nodes.append(
            {
                "id": area.id,
                "node_kind": "semantic-area",
                "content": {"title": titles[0]["text"]},
                "location": location,
            }
        )
        structural.dependencies(nodes[-1], definition["dependencies"], "/dependencies")

    for node in nodes:
        structural.from_node(node)
    return (
        nodes,
        claims,
        structural.edges,
        structural.references,
        content_references,
        [*errors, *structural.errors],
    )
