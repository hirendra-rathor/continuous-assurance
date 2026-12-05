"""Search presentation units verify ownership, citations, offsets, and original excerpts.

Controlled core records isolate conversion, mutation safety, and search dispatch
through the common MCP envelope. Graph Access owns matching and budgets; the
stdio integration qualifies one real capture through MCP and direct calls.
"""

from copy import deepcopy
import asyncio
import json
import threading
from types import SimpleNamespace

import pytest

from continuous_assurance.contract_validation.schemas import validate_payload
from corpus_mcp import mcp as mcp_module
from corpus_mcp.search_presentation import project_search_record


@pytest.mark.parametrize("field,excerpt,complete", [
    ("title", "Straße admission", True),
    ("heading", "Cafe\u0301", False),
    ("content", "Café deadline", False),
    ("markdown", "queued batch\r\n  [evidence](corpus:demo:source) 🐈", False),
])
def test_projection_preserves_original_text_and_selected_participations(config, field, excerpt, complete):
    record = {
        "category": "match", "identity": "perspective:architecture:component/admission:rules", "label": "Admission",
        "facet_id": "perspective:architecture:component/admission", "excerpt_offset": 0 if complete else 7,
        "node_kind": "aspect", "perspectives": ["perspective:architecture", "perspective:domain"],
        "location": {"repository": "repo:example", "path": "admission.md", "span": {
            "start": {"line": 5, "column": 1}, "end": {"line": 20, "column": 1}}},
        **({"content_field": "failures"} if field == "content" else {}),
        "field": field, "excerpt": excerpt, "excerpt_complete": complete,
    }
    assert not validate_payload(config.tooling_root, "graph-result", record, definition="match")
    original = deepcopy(record)
    projected = project_search_record(record)
    assert not validate_payload(config.tooling_root, "mcp-graph-result", projected, definition="match")
    assert projected == {**{key: value for key, value in original.items() if key != "location"},
                         "citation": {"repository": "repo:example", "path": "admission.md"}}
    assert record == original
    projected["perspectives"].clear()
    assert record == original


def test_projection_uses_an_explicit_field_set_as_core_records_evolve():
    record = {
        "category": "match", "identity": "perspective:architecture:component/admission", "label": "Admission", "node_kind": "facet",
        "perspectives": ["perspective:architecture"], "facet_id": "perspective:architecture:component/admission", "excerpt_offset": 0,
        "location": {"repository": "repo:example", "path": "admission.md", "span": {}, "future": "internal"},
        "field": "title", "excerpt": "Admission", "excerpt_complete": True,
        "future": {"internal_capture": "not part of a compact match"},
    }
    projected = project_search_record(record)
    assert set(projected) == {"category", "identity", "label", "node_kind", "perspectives",
                              "field", "excerpt", "excerpt_complete", "facet_id", "excerpt_offset", "citation"}


def test_search_dispatch_preserves_bounds_and_finishes_response_off_the_event_loop(config, monkeypatch):
    excerpt = "queued batch\r\nCafe\u0301 Straße 🐈"
    record = {"category": "match", "identity": "perspective:architecture:component/admission", "label": "Admission", "node_kind": "facet",
              "perspectives": ["perspective:architecture"], "field": "markdown", "excerpt": excerpt,
              "excerpt_complete": False, "facet_id": "perspective:architecture:component/admission", "excerpt_offset": 5, "location": {"repository": "repo:example", "path": "admission.md",
                  "span": {"start": {"line": 1, "column": 1}, "end": {"line": 8, "column": 1}}}}
    core = {"snapshot_id": "retained", "operation": "search", "selection": {"node_kind": "facet"},
            "records": [record], "nodes": {}, "perspectives": ["perspective:architecture"], "unavailable_perspectives": ["perspective:domain"],
            "diagnostics": [], "complete": False, "truncated": True, "limit_reasons": ["max-work"],
            "has_more": True, "next_cursor": "continue"}
    core.update(offset=0, returned_count=1, total_records=None, total_facets=None, search_fields=["title", "heading", "markdown"])
    calls, threads = [], []
    def query_with_context(request):
        calls.append(request)
        threads.append(threading.get_ident())
        return deepcopy(core), {}
    project, validate, respond = mcp_module.project_graph_result, mcp_module.validate_graph_result, mcp_module._response
    def project_in_worker(payload, context):
        threads.append(threading.get_ident())
        assert context == {}
        return project(payload, context)
    def validate_in_worker(payload, **kwargs):
        threads.append(threading.get_ident())
        return validate(payload, **kwargs)
    def respond_in_worker(payload, **kwargs):
        threads.append(threading.get_ident())
        return respond(payload, **kwargs)
    monkeypatch.setattr(mcp_module, "project_graph_result", project_in_worker)
    monkeypatch.setattr(mcp_module, "validate_graph_result", validate_in_worker)
    monkeypatch.setattr(mcp_module, "_response", respond_in_worker)
    mcp = mcp_module.create_mcp(SimpleNamespace(config=config, query_with_context=query_with_context))
    async def exercise():
        request = {"snapshot_id": "retained", "operation": "search", "text": "queued batch"}
        answer = await mcp.call_tool("graph_query", {"request": request})
        assert not answer.is_error and calls == [request]
        assert len(threads) == 4 and len(set(threads)) == 1
        assert threading.get_ident() not in threads
        payload = answer.structured_content
        assert json.loads(answer.content[0].text) == payload
        assert not validate_payload(config.tooling_root, "mcp-graph-result", payload)
        assert payload == {**core, "nodes": {}, "records": [
            {**{key: value for key, value in record.items() if key != "location"},
             "citation": {"repository": "repo:example", "path": "admission.md"}}]}
        for fault in ("missing-excerpt", "empty-perspectives", "missing-facet"):
            core["records"] = [deepcopy(record)]
            core["records"][0]["label"] = "private-label"
            if fault == "missing-excerpt":
                del core["records"][0]["excerpt"]
            elif fault == "empty-perspectives":
                core["records"][0]["perspectives"] = []
            else:
                del core["records"][0]["facet_id"]
            rejected = await mcp.call_tool("graph_query", {"request": request})
            assert rejected.is_error and rejected.structured_content["error"]["code"] == "query-failed"
            assert "private-label" not in rejected.content[0].text
            assert "records" not in rejected.structured_content
            assert threading.get_ident() not in threads
    asyncio.run(exercise())
