"""Graph Access capture and cursor units reject invalid continuations and spans.

Synthetic bytes exercise Unicode positions and cache retirement without Markdown
parsing. Public snapshot binding and query availability are covered by integration tests.
"""

from base64 import b64decode, urlsafe_b64encode
from types import SimpleNamespace
from weakref import ref
import gc

import pytest

from continuous_assurance.source_models import CapturedFile, FileSelection
from continuous_assurance.graph_access import GraphAccessError
from continuous_assurance.graph_access.content import CapturedContent
from continuous_assurance.graph_access.pagination import decode_cursor, encode_cursor


def test_excerpt_coordinates_preserve_unicode_and_original_line_endings():
    source = FileSelection("repo:example", "source.md")
    text = "\u03bb one\r\nCaf\u00e9\n"
    capture = CapturedContent(SimpleNamespace(
        content_locations={},
        content=(CapturedFile(source, text.encode()),),
        documents=[{"source": source.binding(), "text": text}],
    ))
    location = {**source.binding(), "span": {
        "start": {"line": 1, "column": 3}, "end": {"line": 2, "column": 5},
    }}
    item, next_offset = capture.read(source, location, 0, 50)
    assert b64decode(item["bytes"]).decode() == "one\r\nCaf\u00e9"
    assert next_offset is None
    location["span"]["end"]["column"] = 6
    with pytest.raises(GraphAccessError) as error:
        capture.excerpt(location)
    assert error.value.code == "invalid-snapshot"
    with pytest.raises(GraphAccessError) as error:
        capture.read(source, None, 100, 5)
    assert error.value.code == "invalid-cursor"


def test_cursors_bind_every_query_option_and_reject_noncanonical_payloads():
    request = {"snapshot_id": "one", "selection": {"facet": "f"}, "direction": "outgoing", "limit": 2}
    cursor = encode_cursor(request, 2)
    assert decode_cursor({**request, "cursor": cursor}) == 2
    for key, value in (("snapshot_id", "two"), ("selection", {}), ("direction", "incoming"), ("limit", 3)):
        with pytest.raises(GraphAccessError) as error:
            decode_cursor({**request, key: value, "cursor": cursor})
        assert error.value.code == "invalid-cursor"
    for malformed in (cursor + "=", "-", "!", urlsafe_b64encode(b"[]").decode(),
                      encode_cursor(request, 0), encode_cursor(request, True)):
        with pytest.raises(GraphAccessError) as error:
            decode_cursor({**request, "cursor": malformed})
        assert error.value.code == "invalid-cursor"


@pytest.mark.parametrize("newline", ["\n", "\r\n", "\r"])
def test_source_span_pages_reuse_byte_bounds_and_lazy_lightweight_coordinates(monkeypatch, newline):
    from continuous_assurance.graph_access import content as module

    source = FileSelection("repo:example", "manifest.yaml")
    text = newline.join(["title: Café", "description: " + "λ" * 1000, ""])
    built, coordinates = [], module.SourceCoordinates

    def counted(value):
        built.append(value)
        result = coordinates(value)
        assert not hasattr(result, "offsets") and not hasattr(result, "normalized")
        return result

    monkeypatch.setattr(module, "SourceCoordinates", counted)
    capture = CapturedContent(SimpleNamespace(
        content_locations={},
        content=(CapturedFile(source, text.encode(), frozenset({"manifest"})),), documents=[],
    ))
    assert built == []
    capture.read(source, None, 0, 3)
    assert built == []
    location = {**source.binding(), "span": {
        "start": {"line": 1, "column": 8}, "end": {"line": 3, "column": 1},
    }}
    chunks, offset = [], 0
    while offset is not None:
        page, offset = capture.read(source, location, offset, 3)
        chunks.append(b64decode(page["bytes"]))
    assert b"".join(chunks) == text[7:].encode()
    assert built == [text]
    assert capture._span_offsets.cache_info().misses == 1
    assert capture._source_index.cache_info().misses == 1


def test_populated_content_caches_release_without_cyclic_collection():
    source = FileSelection("repo:example", "source.md")
    enabled = gc.isenabled()
    gc.disable()
    try:
        capture = CapturedContent(SimpleNamespace(
            content_locations={}, documents=[],
            content=(CapturedFile(source, "Café\r\n".encode()),),
        ))
        location = {**source.binding(), "span": {
            "start": {"line": 1, "column": 1}, "end": {"line": 2, "column": 1},
        }}
        assert capture.excerpt(location) == "Café\r\n"
        retained = (ref(capture), ref(capture._source_index(source)[0]))
        assert capture._span_offsets.cache_info().currsize == 1
        del capture
        assert all(reference() is None for reference in retained)
    finally:
        if enabled:
            gc.enable()


@pytest.mark.parametrize("content,first,last", [(b"\xff\n", (1, 1), (2, 1)), (b"abc", (1, 3), (1, 1))])
def test_content_span_rejects_reversed_and_non_utf8_locations(content, first, last):
    source = FileSelection("repo:example", "binary.bin")
    capture = CapturedContent(SimpleNamespace(content_locations={}, content=(CapturedFile(source, content),), documents=[]))
    page, _ = capture.read(source, None, 0, 10)
    assert b64decode(page["bytes"]) == content
    with pytest.raises(GraphAccessError) as error:
        capture.excerpt({**source.binding(), "span": {
            "start": {"line": first[0], "column": first[1]}, "end": {"line": last[0], "column": last[1]},
        }})
    assert error.value.code == "invalid-snapshot"
