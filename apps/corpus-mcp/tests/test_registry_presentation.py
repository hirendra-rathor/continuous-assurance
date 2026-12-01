"""MCP registry projection preserves authored definitions from bounded core results.

Controlled results cover category meaning, endpoint pairings, optional constraints,
text pages, completion evidence, adapter isolation, and worker-thread execution.
Real capture/transport agreement belongs to the single-build MCP integration case.
"""

import asyncio
from copy import deepcopy
import json
from threading import get_ident
from types import SimpleNamespace

import pytest

from continuous_assurance.contract_validation.schemas import validate_payload
from continuous_assurance.graph_access import GraphAccessError
from corpus_mcp import mcp as mcp_module
from corpus_mcp import mcp_projection as projection_module
from corpus_mcp.mcp import create_mcp
from corpus_mcp.mcp_projection import project_graph_result
from corpus_mcp.registry_presentation import project_registry_record


LOCATION = {"repository": "repo:area", "path": "model.md", "span": {
    "start": {"line": 10, "column": 1}, "end": {"line": 12, "column": 1}}}
CITATION = {key: LOCATION[key] for key in ("repository", "path")}


def record(category, **fields):
    return {"category": "registry", "definition": {"category": category, "id": "example:kind",
            "location": deepcopy(LOCATION), "context_location": deepcopy(LOCATION), **fields}}


def result(records):
    progress = {} if any("context" in record for record in records) else {
        "offset": 0, "returned_count": len(records), "total_records": len(records)}
    return {"schema": "internal", "snapshot_id": "snapshot",
            "operation": "registry", "selection": {}, "records": records, "nodes": {}, "perspectives": [],
            "unavailable_perspectives": [], "diagnostics": [], "complete": True,
            "truncated": False, "limit_reasons": [], "has_more": False, "next_cursor": None, **progress}


@pytest.mark.parametrize("category,fields", [
    ("facet-kind", {"area": "area:example", "label": "Component", "concern": "Which unit owns the work?",
                    "boundary": "One component and its responsibilities."}),
    ("aspect-kind", {"area": "area:example", "facet_kind": "example:component", "description": "Responsibility allocated to this component.",
                     "field_types": {"account": "string", "enabled": "boolean"}}),
    ("node-kind", {"description": "One modeled system."}),
    ("value-set", {"area": "area:example", "values": ["proposed", "adopted"]}),
])
def test_definition_categories_preserve_authored_knowledge(config, category, fields):
    core = record(category, **fields)
    original = deepcopy(core)
    projected = project_registry_record(core)
    assert not validate_payload(config.tooling_root, "mcp-graph-result", projected, definition="registry")
    assert projected["registry_category"] == category and projected["id"] == core["definition"]["id"]
    assert "citation" not in projected
    for key, value in fields.items():
        if key != "field_types": assert projected[key] == value
    if category == "aspect-kind":
        assert projected["fields"] == [{"name": "account", "type": "string"}, {"name": "enabled", "type": "boolean"}]
    assert core == original
    assert "location" not in projected and "context_location" not in projected
    assert "context" not in projected and "outgoing_count" not in projected


@pytest.mark.parametrize("source,target", [("facet", "facet"), ("facet", "aspect"), ("aspect", "facet"), ("aspect", "aspect")])
def test_area_predicates_preserve_direction_constraints_and_optional_absence(config, source, target):
    core = record("predicate", area="area:example", description="Source supports target when adopted.",
        source_kinds=[source], target_kinds=[target], cross_perspective=False, cross_repository=False,
        cycles="forbidden", outgoing_count="One or more when applicable.",
        **{f"source_{source}_kinds": ["example:source"], f"target_{target}_kinds": ["example:target"]})
    projected = project_registry_record(core)
    assert projected["endpoint_pairs"] == [{"source": {"node_kind": source, f"{source}_kinds": ["example:source"]},
                                            "target": {"node_kind": target, f"{target}_kinds": ["example:target"]}}]
    assert projected["description"] == "Source supports target when adopted."
    assert projected["outgoing_count"] == "One or more when applicable."
    assert projected["cross_perspective"] is False and projected["cross_repository"] is False
    assert not validate_payload(config.tooling_root, "mcp-graph-result", projected, definition="registry")
    del core["definition"]["outgoing_count"]
    assert "outgoing_count" not in project_registry_record(core)
    projected["endpoint_pairs"][0]["source"][f"{source}_kinds"].clear()
    assert core["definition"][f"source_{source}_kinds"] == ["example:source"]


def test_universal_predicate_keeps_each_meaning_with_its_original_pair(config):
    core = record("predicate", id="contains", endpoint_pairs=[
        {"source_kind": "perspective", "target_kind": "facet", "description": "Owns the Facet.", "location": LOCATION},
        {"source_kind": "facet", "target_kind": "aspect", "description": "Owns the Aspect.", "location": LOCATION}])
    projected = project_registry_record(core)
    assert projected["endpoint_pairs"] == [
        {"source": {"node_kind": "perspective"}, "target": {"node_kind": "facet"}, "description": "Owns the Facet."},
        {"source": {"node_kind": "facet"}, "target": {"node_kind": "aspect"}, "description": "Owns the Aspect."}]
    assert not validate_payload(config.tooling_root, "mcp-graph-result", projected, definition="registry")
    assert not {"description", "area", "cross_perspective", "cross_repository", "cycles", "outgoing_count"} & projected.keys()


def test_bounded_result_preserves_text_completion_and_diagnostics_without_spans(config):
    definition = record("aspect-kind", facet_kind="example:component", description="An authored account.")
    text = "## Definition λ 🐈\r\nAuthored **Markdown**.\r\n"
    definition["context"] = {"text": text, "offset": 7, "total_characters": 999}
    core = result([definition])
    core.update(complete=False, truncated=True, limit_reasons=["max-work"], has_more=True, next_cursor="bound-cursor",
                diagnostics=[{"code": "corpus.example", "message": "Retained finding.", "location": LOCATION}])
    projected = project_graph_result(core, {})
    assert not validate_payload(config.tooling_root, "mcp-graph-result", projected)
    assert projected["records"][0]["context"] == definition["context"]
    assert projected["records"][0]["citation"] == CITATION
    assert projected["nodes"] == {} and projected["diagnostics"][0]["citation"] == CITATION
    for key in ("selection", "perspectives", "unavailable_perspectives", "complete", "truncated", "limit_reasons", "has_more", "next_cursor"):
        assert projected[key] == core[key]
    assert all(key not in json.dumps(projected) for key in ('"span"', '"location"', '"schema"', '"tooling_version"'))
    # Count serialized UTF-8 JSON bytes with identical separators, not model tokens.
    size = lambda value: len(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode())
    assert size(projected) < size(core)
    projected["records"][0]["context"]["text"] = "mutated"
    assert definition["context"]["text"] == text


def test_adapter_projects_registry_through_the_common_boundary_and_forwards_errors(config):
    core = result([record("node-kind", description="A system.")])
    calls = []
    def query_with_context(request):
        calls.append(request)
        if request.get("registry_id") == "absent":
            raise GraphAccessError("identity-not-found", "Discover a captured definition ID.")
        return deepcopy(core), {}
    mcp = create_mcp(SimpleNamespace(query_with_context=query_with_context, config=config))
    async def exercise():
        listed = {tool.name: tool for tool in await mcp.list_tools()}
        tool = listed["graph_query"]
        assert "registry_id" in tool.description and "selection.area" in tool.description
        assert tool.annotations.read_only_hint and tool.output_schema is not None
        request = {"snapshot_id": "snapshot", "operation": "registry"}
        response = await mcp.call_tool("graph_query", {"request": request})
        assert not response.is_error
        expected = project_graph_result(core, {})
        assert response.structured_content == expected == json.loads(response.content[0].text)
        assert calls[-1] == request
        rejected = await mcp.call_tool("graph_query", {"request": {"snapshot_id": "snapshot", "operation": "registry",
                                               "registry_category": "node-kind", "registry_id": "absent"}})
        assert rejected.is_error and rejected.structured_content["error"]["code"] == "identity-not-found"
        del core["records"][0]["definition"]["description"]
        invalid = await mcp.call_tool("graph_query", {"request": {"snapshot_id": "snapshot", "operation": "registry"}})
        assert invalid.is_error and invalid.structured_content["error"]["code"] == "query-failed"
    asyncio.run(exercise())


def test_adapter_rejects_aspect_kind_without_owning_facet_kind(config):
    core = result([record("aspect-kind", description="An authored account.")])
    mcp = create_mcp(SimpleNamespace(config=config, query_with_context=lambda _: (core, {})))
    response = asyncio.run(mcp.call_tool("graph_query", {"request": {
        "snapshot_id": "snapshot", "operation": "registry", "registry_category": "aspect-kind"}}))
    assert response.is_error and response.structured_content["error"]["code"] == "query-failed"
    assert "records" not in response.structured_content


def test_adapter_queries_projects_and_validates_in_one_worker(config, monkeypatch):
    events = []
    core = result([record("node-kind", description="A system.")])
    real_projector = mcp_module.project_graph_result
    real_validator = projection_module.schema_validator

    def query(request):
        events.append(("query", get_ident()))
        return core, {}

    def project(payload, context):
        events.append(("projection", get_ident()))
        return real_projector(payload, context)

    def validator(tooling_root, schema, **kwargs):
        events.append(("schema", get_ident()))
        loaded = real_validator(tooling_root, schema, **kwargs)

        def iter_errors(payload):
            events.append(("validation", get_ident()))
            return loaded.iter_errors(payload)

        return SimpleNamespace(iter_errors=iter_errors)

    monkeypatch.setattr(mcp_module, "project_graph_result", project)
    monkeypatch.setattr(projection_module, "schema_validator", validator)
    mcp = create_mcp(SimpleNamespace(query_with_context=query, config=config))

    async def exercise():
        event_loop_thread = get_ident()
        response = await mcp.call_tool("graph_query", {"request": {
            "snapshot_id": "snapshot", "operation": "registry"}})
        assert not response.is_error
        assert response.structured_content == real_projector(core, {})
        assert {stage for stage, _ in events} == {"query", "projection", "schema", "validation"}
        workers = {thread for _, thread in events}
        assert len(workers) == 1 and event_loop_thread not in workers

    asyncio.run(exercise())
