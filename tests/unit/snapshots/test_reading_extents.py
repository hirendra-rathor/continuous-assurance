"""Snapshot reading-extent units check retained syntax without policy execution.

Real Markdown parsing supplies heading facts; synthetic graph nodes isolate
qualification of section boundaries from structural decoding and corpus builds.
"""

from copy import deepcopy

import pytest

from continuous_assurance.corpus_snapshots.validation import _content_location_errors
from continuous_assurance.source_markdown import parse_document
from continuous_assurance.source_markdown.positions import SourceCoordinates
from continuous_assurance.source_models import CapturedFile, FileSelection


def reading_payload(text):
    source = FileSelection("repo:example", "facet.md")
    document = dict(parse_document(CapturedFile(source, text.encode())))
    coordinates = SourceCoordinates(text)
    nodes, locations = [], {}
    for title, kind, identity in (("Facet", "facet", "example:facet"),
                                  ("First", "aspect", "example:facet:first"),
                                  ("Last", "aspect", "example:facet:last")):
        heading = next(f for f in document["facts"] if f["kind"] == "heading" and f["text"] == title)
        location = {**source.binding(), "span": heading["span"]}
        nodes.append({"id": identity, "node_kind": kind, "owner": "example:facet", "location": location})
        start = 0 if kind == "facet" else text.index("  ## " + title)
        end = (text.index("  ## Last") if title == "First" else
               text.index("## Relationships") if title == "Last" and "## Relationships" in text else len(text))
        if kind == "facet":
            end = len(text)
        locations[identity] = {**source.binding(), "span": {
            "start": coordinates.position(start), "end": coordinates.position(end)}}
    return {"graph": {"nodes": nodes}, "documents": [document], "content_locations": locations}


@pytest.mark.parametrize("newline", ["\n", "\r\n", "\r"])
@pytest.mark.parametrize("relationships", [False, True])
def test_only_next_document_h2_or_eof_can_end_an_aspect(newline, relationships, monkeypatch):
    text = newline.join(["# Facet", "", "  ## First", "", "### Explanation", "λ 🐈",
        "", "> ## Quoted", "", "- ## Listed", "", "```markdown", "## Fenced", "```",
        "", "  ## Last", "", "### Explanation", "Final text.", ""])
    if relationships:
        text += newline.join(["## Relationships", "", "Separate section.", ""])
    payload = reading_payload(text)
    coordinates = SourceCoordinates(text)
    indexes = {FileSelection(**payload["documents"][0]["source"]): coordinates}
    def forbidden(*args, **kwargs):
        raise AssertionError("Snapshot qualification must not parse Markdown")
    monkeypatch.setattr("continuous_assurance.source_markdown.parser.MarkdownIt.parse", forbidden)
    assert _content_location_errors(payload, indexes) == []
    for marker in ("> ## Quoted", "- ## Listed", "## Fenced", "### Explanation", None):
        corrupted = deepcopy(payload)
        end = len(text) if marker is None else text.index(marker)
        corrupted["content_locations"]["example:facet:first"]["span"]["end"] = coordinates.position(end)
        errors = _content_location_errors(corrupted, indexes)
        assert any(e["code"] == "corpus.snapshot-input-invalid" and
                   e["pointer"] == "/content_locations/example:facet:first" for e in errors), marker
    if relationships:
        payload["content_locations"]["example:facet:last"]["span"]["end"] = coordinates.position(len(text))
        assert _content_location_errors(payload, indexes)


def test_each_document_indexes_section_boundaries_once_for_many_aspects():
    class CountedFacts(list):
        iterations = 0

        def __iter__(self):
            self.iterations += 1
            return super().__iter__()

    text = "# Facet\n\n  ## First\n\n  ## Last\n"
    payload = reading_payload(text)
    # Additional identities exercise work per Aspect without a policy build.
    aspect = payload["graph"]["nodes"][1]
    for number in range(100):
        identity = f"example:facet:copy-{number}"
        payload["graph"]["nodes"].append({**aspect, "id": identity})
        payload["content_locations"][identity] = payload["content_locations"][aspect["id"]]
    document = payload["documents"][0]
    document["facts"] = facts = CountedFacts(document["facts"])
    assert _content_location_errors(payload, {FileSelection(**document["source"]): SourceCoordinates(text)}) == []
    assert facts.iterations == 1


def test_invalid_section_coordinates_stop_only_that_documents_extent_checks():
    text = "# Facet\n\n  ## First\n\n  ## Last\n"
    payload = reading_payload(text)
    document = payload["documents"][0]
    first = next(f for f in document["facts"] if f.get("text") == "First")
    first["span"]["start"]["line"] = 9999
    payload["content_locations"]["example:absent"] = payload["content_locations"]["example:facet"]
    errors = _content_location_errors(payload, {FileSelection(**document["source"]): SourceCoordinates(text)})
    assert {e["code"] for e in errors} == {"corpus.snapshot-input-invalid"}
    assert {e["pointer"] for e in errors} == {"/documents/0/facts", "/content_locations"}
