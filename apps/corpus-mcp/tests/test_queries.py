"""Query decoder units retain argument conversion and rejection diagnostics.

These tests call the shared decoder directly, independently of MCP schema
preflight. Graph Access suites own semantic query validation and execution.
"""

import pytest

from continuous_assurance.graph_access import GraphAccessError
from corpus_mcp.queries import decode_query


NULL_FILTER_MESSAGE = "Query filters and context options cannot be null."
SOURCE_FILES_MESSAGE = "Source files require a list of file selections with non-null fields when supplied."


def test_decoder_preserves_endpoint_selections_and_defaults():
    request = {"snapshot_id": "active", "operation": "connections"}
    default = decode_query(request)
    assert default.source_perspective is None and default.target_perspective is None
    selected = decode_query({**request, "source_perspective": "model:source",
                             "target_perspective": "model:target", "selection": {"facet": "model:facet"}})
    assert selected.source_perspective == "model:source"
    assert selected.target_perspective == "model:target" and selected.selection.facet == "model:facet"


def test_decoder_preserves_source_file_fields_and_optional_revision():
    files = [{"repository": "repo:source", "path": "first.py"},
             {"repository": "repo:source", "path": "second.py", "revision": "a" * 40}]
    query = decode_query({"snapshot_id": "active", "operation": "file-evidence", "source_files": files})
    assert query.to_payload()["source_files"] == files


@pytest.mark.parametrize("name", [
    "limit", "max_work", "max_depth", "content_limit", "markdown_limit",
    "support_limit", "excerpt_limit", "max_response_bytes",
])
def test_decoder_normalizes_schema_integers_without_rounding_other_values(name):
    request = {"snapshot_id": "active", "operation": "select", name: 5.0}
    query = decode_query(request)
    assert type(getattr(query, name)) is int and getattr(query, name) == 5
    assert request[name] == 5.0 and type(request[name]) is float
    for invalid in (5.5, True, "5", float("inf")):
        query = decode_query({**request, name: invalid})
        assert getattr(query, name) == invalid and type(getattr(query, name)) is type(invalid)


@pytest.mark.parametrize("field", [
    "direction", "categories", "predicates", "identities", "include_provenance",
    "max_response_bytes", "search_fields", "source_perspective", "target_perspective",
])
def test_decoder_rejects_explicit_null_filters(field):
    with pytest.raises(GraphAccessError) as failure:
        decode_query({"snapshot_id": "active", "operation": "connections", field: None})
    assert failure.value.code == "invalid-query" and str(failure.value) == NULL_FILTER_MESSAGE


@pytest.mark.parametrize("source_files", [None, {}, "first.py", [None]])
def test_decoder_rejects_nonlist_or_nonobject_source_files(source_files):
    with pytest.raises(GraphAccessError) as failure:
        decode_query({"snapshot_id": "active", "operation": "file-evidence", "source_files": source_files})
    assert failure.value.code == "invalid-query" and str(failure.value) == SOURCE_FILES_MESSAGE


@pytest.mark.parametrize("source", [
    {"repository": "repo:source"},
    {"repository": "repo:source", "path": "first.py", "unexpected": True},
])
def test_decoder_rejects_missing_or_unknown_source_file_fields(source):
    with pytest.raises(GraphAccessError) as failure:
        decode_query({"snapshot_id": "active", "operation": "file-evidence", "source_files": [source]})
    assert failure.value.code == "invalid-query"


@pytest.mark.parametrize("field", ["repository", "path", "revision"])
def test_decoder_rejects_explicit_null_source_file_fields(field):
    source = {"repository": "repo:source", "path": "first.py", field: None}
    with pytest.raises(GraphAccessError) as failure:
        decode_query({"snapshot_id": "active", "operation": "file-evidence", "source_files": [source]})
    assert failure.value.code == "invalid-query" and str(failure.value) == SOURCE_FILES_MESSAGE
