"""Definition extent units check section selection against real Markdown facts.

Real model layout and synthetic declarations check matching and containment;
snapshot integration separately rejects altered retained extents and ownership.
"""

from copy import deepcopy
from pathlib import Path

import pytest

from continuous_assurance.semantic_areas.registry_context import definition_context_location
from continuous_assurance.semantic_areas.model_definitions import read_model_definition, model_registry_records
from continuous_assurance.source_markdown import parse_document
from continuous_assurance.source_markdown.positions import SourceCoordinates
from continuous_assurance.source_models import CapturedFile, FileSelection


def document(text):
    return parse_document(CapturedFile(FileSelection("repo:area", "model.md"), text.encode()))


def location(doc, text):
    source = SourceCoordinates(doc["text"])
    start = doc["text"].index(text)
    return {**doc["source"], "span": {"start": source.position(start), "end": source.position(start + len(text))}}


@pytest.mark.parametrize("newline", ["\n", "\r\n", "\r"])
def test_facet_and_aspect_context_follow_document_headings(newline):
    section = newline.join(["## Things", "Meaning λ", "### Aspect", "Aspect declaration",
                            "```markdown", "## Literal", "```", ""])
    doc = document("# Model" + newline + "Facet declaration" + newline + section + "## Next" + newline)
    for record in (
        {"category": "facet-kind", "label": "Things", "location": location(doc, "Facet declaration")},
        {"category": "aspect-kind", "location": location(doc, "Aspect declaration")},
    ):
        extent = definition_context_location(doc, record)
        assert SourceCoordinates(doc["text"]).slice(extent["span"]) == section
    duplicate = document(doc["text"] + "## Things" + newline)
    assert definition_context_location(duplicate, {"category": "facet-kind", "label": "Things",
                                                   "location": location(duplicate, "Facet declaration")}) is None


def test_multiple_endpoint_rows_require_one_bounded_section_including_eof():
    doc = document("# Registry\n## Predicates\nFirst pair\nSecond pair")
    record = {"category": "predicate", "location": location(doc, "First pair"),
              "endpoint_pairs": [{"location": location(doc, text)} for text in ("First pair", "Second pair")]}
    extent = definition_context_location(doc, record)
    assert SourceCoordinates(doc["text"]).slice(extent["span"]) == "## Predicates\nFirst pair\nSecond pair"
    for hazard in ("source", "earlier-section", "later-section"):
        altered = deepcopy(record)
        if hazard == "source": altered["endpoint_pairs"][1]["location"]["path"] = "other.md"
        elif hazard == "earlier-section": altered["endpoint_pairs"][1]["location"] = location(doc, "# Registry")
        else:
            doc = document(doc["text"].replace("Second pair", "## Next\nSecond pair"))
            altered["endpoint_pairs"][1]["location"] = location(doc, "Second pair")
        assert definition_context_location(doc, altered) is None


def test_single_declarations_keep_their_extent_without_exposing_the_whole_file():
    doc = document("# Registry\nDeclaration\nOther content\n")
    declaration = location(doc, "Declaration")
    for category in ("node-kind", "predicate", "value-set"):
        record = {"category": category, "location": declaration}
        assert definition_context_location(doc, record) == declaration
    assert definition_context_location(doc, {"category": "aspect-kind", "location": declaration}) is None
    assert definition_context_location(doc, {"category": "facet-kind", "label": "Absent", "location": declaration}) is None


def test_facet_alias_never_selects_an_unrelated_section_with_the_same_name():
    doc = document("# Model\n## Purpose and Scope\nArea overview\n## Facet Kinds\nDeclaration\n"
                   "## System purpose and scope\nFacet definition\n")
    facet = {"category": "facet-kind", "label": "Purpose and Scope", "section": "System purpose and scope",
             "location": location(doc, "Declaration")}
    extent = definition_context_location(doc, facet)
    assert SourceCoordinates(doc["text"]).slice(extent["span"]) == "## System purpose and scope\nFacet definition\n"
    assert definition_context_location(doc, {**facet, "section": "Missing section"}) is None


@pytest.mark.parametrize("label,heading", [("Queue-Handling", "Queue Handling"), ("QUEUE HANDLING", "queue-handling")])
def test_facet_context_uses_the_model_layout_heading_matcher(label, heading):
    doc = document(f"""# Model

## Facet Kinds

| Facet kind | Section | Modeling concern | Facet boundary |
| --- | --- | --- | --- |
| example:queue | {label} | Queued work | One queue |

## {heading}

| Aspect kind | Meaning | Multiplicity |
| --- | --- | --- |
| example:queue:policy | Handling rules. | Exactly one. |
""")
    model, errors = read_model_definition(doc, area_id="area:example", version="0.1.0",
                                          tooling_root=Path(__file__).resolve().parents[3])
    assert errors == []
    records = model_registry_records(doc, model)
    facet = next(r for r in records if r["category"] == "facet-kind")
    aspect = next(r for r in records if r["category"] == "aspect-kind")
    context = definition_context_location(doc, facet)
    assert context == definition_context_location(doc, aspect)
    assert SourceCoordinates(doc["text"]).slice(context["span"]).startswith(f"## {heading}\n")


def test_facet_context_does_not_fold_non_ascii_heading_names():
    doc = document("# Model\nFacet declaration\n## Straße\nFirst section\n## STRASSE\nSecond section\n")
    facet = {"category": "facet-kind", "label": "Straße", "location": location(doc, "Facet declaration")}
    context = definition_context_location(doc, facet)
    assert SourceCoordinates(doc["text"]).slice(context["span"]) == "## Straße\nFirst section\n"
    facet["label"] = "straße"
    assert definition_context_location(doc, facet) == context  # Only the ASCII S changes case.
    facet["label"] = "STRASSe"
    context = definition_context_location(doc, facet)
    assert SourceCoordinates(doc["text"]).slice(context["span"]) == "## STRASSE\nSecond section\n"


@pytest.mark.parametrize("declaration", ["Aspect row", "Intro\n# Appendix\nAspect row"])
def test_aspect_context_must_contain_the_complete_declaration(declaration):
    doc = document("# Model\n## Aspects\nIntro\n# Appendix\nAspect row\n")
    record = {"category": "aspect-kind", "location": location(doc, declaration)}
    assert definition_context_location(doc, record) is None
