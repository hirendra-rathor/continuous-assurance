"""CapturedContent units verify span preparation and lossless Unicode paging.

Synthetic captures isolate text paging from declaration decoding and policy builds.
Facet and definition reads share text paging. Public identity, availability, and
snapshot binding belong to integration tests.
Snapshot qualification verifies UTF-8 bytes against the retained document text;
these units exercise the already qualified text and its prepared ranges.
"""

from types import SimpleNamespace

import pytest

from continuous_assurance.graph_access import GraphAccessError, GraphQuery
from continuous_assurance.graph_access.content import CapturedContent
from continuous_assurance.source_markdown.positions import SourceCoordinates
from continuous_assurance.source_models import CapturedFile, FileSelection


def snapshot(text, *, start=0, end=None):
    source = FileSelection("repo:example", "facet.md")
    coordinates = SourceCoordinates(text)
    location = {**source.binding(), "span": {"start": coordinates.position(start),
                "end": coordinates.position(len(text) if end is None else end)}}
    return SimpleNamespace(content=(CapturedFile(source, text.encode()),),
        documents=[{"source": source.binding(), "text": text}], content_locations={"example:facet": location})


def captured(text, *, start=0, end=None):
    return CapturedContent(snapshot(text, start=start, end=end))


@pytest.mark.parametrize("newline", ["\n", "\r\n", "\r"])
@pytest.mark.parametrize("limit", [1, 2, 7, 200000])
def test_chunks_reproduce_selected_text_with_unicode_and_line_endings(newline, limit):
    section = newline.join(["## Aspect λ 🐈", "", "### Account", "Café  ", "", "#### Nested",
        "[link](corpus:example:target)", "", "| A | B |", "| --- | --- |", "| X | Y |",
        "", "```mermaid", "graph LR", " A --> B", "```", "", "```markdown", "## Literal", "```", ""])
    prefix, suffix = "# Facet" + newline, "## Relationships" + newline
    capture = captured(prefix + section + suffix, start=len(prefix), end=len(prefix + section))
    chunks, offset = [], 0
    while offset is not None:
        page, offset = capture.markdown("example:facet", offset, limit)
        definition_page, definition_offset = capture.definition(
            {"context_location": capture.content_locations["example:facet"]}, page["offset"], limit)
        assert definition_page == {key: page[key] for key in ("text", "offset", "total_characters")}
        assert definition_offset == offset
        assert page["offset"] == sum(map(len, chunks))
        assert page["total_characters"] == len(section)
        assert 0 < len(page["text"]) <= limit
        page["text"].encode("utf-8")  # Every page is independently encodable, even at one code point.
        chunks.append(page["text"])
    assert "".join(chunks) == section
    assert len(chunks) == 1 if limit >= len(section) else len(chunks) > 1


def test_large_text_continues_at_default_size_and_rejects_invalid_offsets():
    text = "# Facet\n" + "λ" * 200000 + "🐈\r\n"
    capture = captured(text)
    limit = GraphQuery("00000000-0000-4000-8000-000000000000", "markdown").markdown_limit
    first, offset = capture.markdown("example:facet", 0, limit)
    assert offset == 200000 and len(first["text"]) == 200000
    last, done = capture.markdown("example:facet", offset, limit)
    assert done is None and first["text"] + last["text"] == text
    for offset in (len(text), len(text) + 1):
        with pytest.raises(GraphAccessError) as failure:
            capture.markdown("example:facet", offset, 1)
        assert failure.value.code == "invalid-cursor"
    for missing in ("extent", "document", "bytes"):
        capture = captured(text)
        {"extent": capture.content_locations, "document": capture.documents, "bytes": capture.files}[missing].clear()
        with pytest.raises(GraphAccessError) as failure:
            capture.markdown("example:facet", 0, 200000)
        assert failure.value.code == "content-unavailable"


@pytest.mark.parametrize("hazard", ["outside", "reversed", "missing-position"])
@pytest.mark.parametrize("prepared", [False, True], ids=["construction", "reading"])
def test_invalid_retained_extents_raise_shared_snapshot_errors(hazard, prepared):
    retained = snapshot("# Facet\n\n## Aspect\n")
    capture = CapturedContent(retained) if prepared else None
    span = retained.content_locations["example:facet"]["span"]
    if hazard == "outside":
        span["end"]["line"] = 9999
    elif hazard == "reversed":
        span["start"]["line"] = 3
        span["end"] = {"line": 1, "column": 1}
    elif hazard == "missing-position":
        del span["end"]
    with pytest.raises(GraphAccessError) as failure:
        if prepared:
            capture.markdown("example:facet", 0, 200000)
        else:
            CapturedContent(retained)
    assert failure.value.code == "invalid-snapshot"
    assert str(failure.value) == "A source location cannot be resolved in the captured text."
