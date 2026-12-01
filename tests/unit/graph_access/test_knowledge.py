"""KnowledgeIndex units qualify bounded, detached interpretation metadata.

Synthetic retained definitions and syntax isolate empty collections and authored
table order. Real compilation and service snapshot reuse belong to integration.
"""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from continuous_assurance.graph_access import GraphAccess, GraphAccessError
from continuous_assurance.graph_access.knowledge import KnowledgeIndex
from continuous_assurance.graph_access.models import GraphQueryResult
from continuous_assurance.semantic_areas.names import VARIABLE_TITLE


LOCATION = {"repository": "repo:corpus", "path": "facet.md", "span": {
    "start": {"line": 3, "column": 1}, "end": {"line": 3, "column": 12}}}


def retained(*, rows=None, headers=None):
    definition = {"name": "account", "type": "object", "content_type": "records",
                  "columns": [{"name": "first"}, {"name": "second"}, {"name": "optional"}],
                  "fields": [{"name": VARIABLE_TITLE, "type": "object", "content_type": "references", "fields": []}]}
    section = {"_type": "object", "_location": deepcopy(LOCATION), "_rows": rows or [],
               "_sections": {"authored-title": {"_type": "object", "_items": [], "_sections": {}}}}
    definitions = {"definitions": [{"facet_kinds": [{"aspects": [
        {"id": "area:facet:aspect", "fields": [definition]}]}]}]}
    facts = [{"kind": "heading", "id": "h1", "span": LOCATION["span"]}]
    if headers is not None:
        facts.append({"kind": "table", "heading_path": ["h1"], "columns": [{"text": h} for h in headers]})
    documents = [{"source": {"repository": "repo:corpus", "path": "facet.md"}, "facts": facts}]
    record = {"category": "node", "node": {"id": "model:aspect", "node_kind": "aspect",
        "aspect_kind": "area:facet:aspect", "content": {"account": section}}}
    return definitions, documents, record


@pytest.mark.parametrize("hazard", ["definitions", "table", "header-value", "header-index"])
def test_metadata_preparation_reports_controlled_snapshot_failure(hazard, monkeypatch):
    definitions, documents, _ = retained(headers=["First", "Second"])
    if hazard == "definitions":
        definitions["definitions"] = None
    elif hazard == "table":
        del documents[0]["facts"][1]["columns"]
    else:
        failure = ValueError if hazard == "header-value" else IndexError
        def reject_header(_):
            raise failure("Header normalization failed")
        monkeypatch.setattr("continuous_assurance.graph_access.knowledge.column_name", reject_header)
    with pytest.raises(GraphAccessError, match="Retained knowledge metadata could not be prepared") as caught:
        KnowledgeIndex(definitions, documents)
    assert caught.value.code == "invalid-snapshot"
    assert isinstance(caught.value.__cause__, (KeyError, TypeError, ValueError, IndexError))


@pytest.mark.parametrize("headers,rows,expected", [
    (None, [], ["first", "second", "optional"]),
    (["`Second`", "First"], [], ["second", "first"]),
    (["Second", "First"], [{"second": False, "first": "value"}], ["second", "first"]),
])
def test_empty_and_populated_tables_use_retained_columns_and_variable_fields(headers, rows, expected, monkeypatch):
    definitions, documents, record = retained(rows=rows, headers=headers)
    index = KnowledgeIndex(definitions, documents)
    def forbidden(*args, **kwargs):
        raise AssertionError("Query interpretation must not parse source again")
    from markdown_it import MarkdownIt
    monkeypatch.setattr(MarkdownIt, "parse", forbidden)
    monkeypatch.setattr(MarkdownIt, "parseInline", forbidden)
    expected_metadata = {"type": "object", "content_type": "records", "columns": expected,
        "fields": {"authored-title": {"type": "object", "content_type": "references", "fields": {}}}}
    before = deepcopy(record)
    assert index.for_records([record]) == {"model:aspect": {"account": expected_metadata}}
    detached = index.for_records([record])
    detached["model:aspect"]["account"]["columns"].clear()
    assert index.for_records([record])["model:aspect"]["account"] == expected_metadata
    assert record == before
    summary = deepcopy(record)
    del summary["node"]["content"]
    assert index.for_records([summary, {"category": "registry"}]) == {}


@pytest.mark.parametrize("hazard", ["missing-definition", "wrong-type", "missing-heading", "missing-columns", "multiple-tables", "missing-table"])
def test_unusable_retained_metadata_fails_instead_of_guessing(hazard):
    definitions, documents, record = retained()
    field = definitions["definitions"][0]["facet_kinds"][0]["aspects"][0]["fields"][0]
    if hazard == "missing-definition":
        definitions["definitions"] = []
    elif hazard == "wrong-type":
        field["type"] = "string"
    elif hazard == "missing-heading":
        documents = []
    elif hazard == "missing-columns":
        field["columns"] = []
    elif hazard == "multiple-tables":
        documents[0]["facts"].extend([{"kind": "table", "heading_path": ["h1"], "columns": []}] * 2)
    else:
        record["node"]["content"]["account"]["_rows"] = [{"first": "value"}]
    index = KnowledgeIndex(definitions, documents)
    with pytest.raises(GraphAccessError, match="Retained definitions or table metadata") as failure:
        index.for_records([record])
    assert failure.value.code == "invalid-snapshot"


def test_context_is_bound_to_the_result_snapshot_and_returned_records():
    definitions, documents, record = retained()
    access = object.__new__(GraphAccess)
    access._snapshot = SimpleNamespace(id="retained")
    access._knowledge = KnowledgeIndex(definitions, documents)
    result = GraphQueryResult("retained", "lookup", {}, (record,), (), (), (), True, False, (), None)
    assert set(access.knowledge_context(result)) == {"model:aspect"}
    for invalid in (result.to_payload(), GraphQueryResult("other", "lookup", {}, (), (), (), (), True, False, (), None)):
        with pytest.raises(GraphAccessError) as failure:
            access.knowledge_context(invalid)
        assert failure.value.code == "snapshot-mismatch"
