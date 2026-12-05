"""Common MCP projection units verify allowlists, meaning, and result boundaries.

Synthetic core responses exercise all shared record shapes and real output
schemas. Family enrichment and live transport have their own owning suites.
"""

from copy import deepcopy
import asyncio
import threading
from types import SimpleNamespace

import pytest

from continuous_assurance.graph_access import GraphAccessError
from continuous_assurance.contract_validation.schemas import validate_payload
from corpus_mcp.mcp import create_mcp
from corpus_mcp.mcp_projection import project_graph_error, project_graph_result, validate_graph_result


LOCATION = {"repository": "repo:corpus", "path": "facet.md", "span": {
    "start": {"line": 1, "column": 1}, "end": {"line": 10, "column": 1}}}
CITATION = {"repository": "repo:corpus", "path": "facet.md"}


def result(records, **options):
    total = None if options.get("truncated") or options.get("unavailable_perspectives") else len(records)
    return {"snapshot_id": "retained", "operation": "select", "selection": {"facet": "model:facet"},
            "records": records, "nodes": {}, "perspectives": ["perspective:example"], "unavailable_perspectives": [],
            "diagnostics": [], "complete": True, "truncated": False, "limit_reasons": [],
            "has_more": False, "next_cursor": None, "internal": {"span": LOCATION["span"]},
            "offset": 0, "returned_count": len(records), "total_records": total, **options}


def node(**options):
    return {"id": "model:facet", "node_kind": "facet", "owner": "perspective:example", "facet_kind": "area:facet",
            "heading": {"text": "Authored heading", "location": LOCATION}, "location": LOCATION,
            "label": "Authored heading", "internal": "omit", **options}


def test_navigation_full_content_and_completion_are_separate_and_detached(config):
    payload = result([{"category": "node", "node": node()}], complete=False, has_more=True, next_cursor="continue",
                     diagnostics=[{"code": "partial", "message": "Retained diagnostic", "location": LOCATION,
                                   "subject": "model:facet", "internal": "omit"}])
    before = deepcopy(payload)
    projected = project_graph_result(payload, {})
    validate_graph_result(projected, tooling_root=config.tooling_root)
    assert projected["records"] == [{"category": "node", "id": "model:facet", "node_kind": "facet",
        "owner": "perspective:example", "facet_kind": "area:facet", "label": "Authored heading"}]
    assert projected["diagnostics"] == [{"code": "partial", "message": "Retained diagnostic",
                                        "subject": "model:facet", "citation": CITATION}]
    assert not projected["complete"] and projected["next_cursor"] == "continue"
    assert payload == before
    projected["records"][0]["label"] = "Changed label"
    assert payload == before
    full = project_graph_result(result([{"category": "node", "node": node(content={
        "title": "Meaning", "span": None, "citation": "Authored citation", "location": "Deployment region"})}]), {})
    validate_graph_result(full, tooling_root=config.tooling_root)
    assert full["records"][0]["content"]["span"] == {"type": "null", "value": None}
    assert full["records"][0]["content"]["citation"] == {"type": "string", "value": "Authored citation"}
    assert full["records"][0]["content"]["location"] == {"type": "string", "value": "Deployment region"}
    assert "evidence" not in full["records"][0]
    aspect = node(id="model:aspect", node_kind="aspect", aspect_kind="area:facet:aspect", content={}, evidence=[])
    del aspect["facet_kind"]
    full = project_graph_result(result([{"category": "node", "node": aspect}]), {"model:aspect": {}})
    assert full["records"][0]["evidence"] == []
    validate_graph_result(full, tooling_root=config.tooling_root)


def test_nested_graph_records_preserve_direction_qualifications_and_support_bounds(config):
    claim = {"category": "relationship-claim", "claim": {"id": "model:claim", "source": "model:a", "target": "model:b",
        "predicate": "area:depends", "context": "Only after approval.", "conditions": ["ready"], "evidence": [], "location": LOCATION}}
    reference = {"category": "content-reference", "reference": {"source": "model:b", "target": "model:a",
        "pointer": "/content/account/_sections/target/_value", "location": LOCATION}, "context": "[Target](corpus:model:a)"}
    records = [claim, reference, {"category": "structural", "edge": {"source": "area:a", "target": "area:b",
        "predicate": "depends-on", "accepts": ">=1.0.0 <2.0.0", "origin": LOCATION}},
        {"category": "path", "nodes": ["model:b", "model:a"], "connections": [claim], "directions": ["incoming"]},
        {"category": "derived", "derivation": "facet-connections", "source": "model:facet-a", "target": "model:facet-b",
         "connection_category": "relationship-claim", "predicate": "area:depends", "count": 1,
         "support_offset": 2, "total_supports": 5, "supports": [claim]}]
    nodes = {identity: {"id": identity, "node_kind": "semantic-area", "label": identity}
             for identity in ("area:a", "area:b")}
    for suffix in ("a", "b"):
        nodes["model:" + suffix] = {"id": "model:" + suffix, "node_kind": "aspect", "label": "Aspect " + suffix,
            "owner": "model:facet-" + suffix, "aspect_kind": "area:facet:aspect"}
        nodes["model:facet-" + suffix] = {"id": "model:facet-" + suffix, "node_kind": "facet", "label": "Facet " + suffix,
            "owner": "perspective:example", "facet_kind": "area:facet"}
    payload = result(records, nodes=nodes, operation="connections", complete=False, truncated=True, limit_reasons=["max-work"],
        connection_scope={"focus": "model:a", "source_perspective": None, "target_perspective": None,
                          "direction": "both", "categories": ["relationship-claim", "content-reference", "structural"],
                          "predicates": []})
    projected = project_graph_result(payload, {})
    validate_graph_result(projected, tooling_root=config.tooling_root)
    assert projected["records"][0] == {"category": "relationship-claim", "id": "model:claim", "source": "model:a", "target": "model:b",
        "predicate": "area:depends", "context": "Only after approval.", "conditions": ["ready"], "evidence": []}
    assert projected["records"][1]["pointer"] == reference["reference"]["pointer"]
    assert projected["records"][3]["directions"] == ["incoming"]
    assert projected["records"][4]["support_offset"] == 2
    assert projected["records"][4]["total_supports"] == 5
    assert projected["truncated"] and projected["limit_reasons"] == ["max-work"]
    assert projected["connection_scope"] == payload["connection_scope"]
    projected["connection_scope"]["categories"].clear()
    assert len(payload["connection_scope"]["categories"]) == 3
    assert set(projected["nodes"]) == set(nodes)
    assert projected["nodes"]["model:a"]["owner_label"] == "Facet a"
    for record in projected["records"]:
        for item in [record, *record.get("connections", []), *record.get("supports", [])]:
            assert not {"citation", "location", "origin"} & item.keys()


def test_captured_records_cite_only_explicit_provenance_and_preserve_content_units(config):
    records = [
        {"category": "content", "source": CITATION, "location": LOCATION, "encoding": "base64", "bytes": "eA==", "offset": 0, "total_bytes": 1, "roles": ["supporting"]},
        {"category": "markdown", "identity": "model:facet", "location": LOCATION, "text": "λ\r\n", "offset": 0, "total_characters": 3},
        {"category": "provenance", "identity": "model:facet", "location": LOCATION, "evidence": []},
    ]
    projected = project_graph_result(result(records), {})
    validate_graph_result(projected, tooling_root=config.tooling_root)
    assert all("source" not in r and "location" not in r for r in projected["records"])
    assert "citation" not in projected["records"][0] and "citation" not in projected["records"][1]
    assert projected["records"][0]["bytes"] == "eA==" and projected["records"][0]["total_bytes"] == 1
    assert projected["records"][1]["text"] == "λ\r\n"
    assert projected["records"][2]["evidence"] == []
    assert projected["records"][2]["citation"] == CITATION


def test_error_diagnostics_omit_coordinates_without_changing_the_error_code():
    error = GraphAccessError("scope-unavailable", "Unavailable scope", [
        {"code": "coverage", "message": "Missing input", "location": LOCATION, "pointer": "/content/name"}])
    assert {"error": {k: v for k, v in project_graph_error(error)["error"].items() if k != "recovery"}} == {"error": {"code": "scope-unavailable", "message": "Unavailable scope",
        "diagnostics": [{"code": "coverage", "message": "Missing input", "citation": CITATION, "pointer": "/content/name"}]}}


@pytest.mark.parametrize("change", [{"complete": True, "has_more": True}, {"records": [{}]},
                                   {"diagnostics": [{"code": "missing-message"}]}])
def test_validation_rejects_missing_meaning_and_invalid_completion(config, change):
    payload = {**project_graph_result(result([]), {}), **change}
    with pytest.raises(ValueError, match="response contract"):
        validate_graph_result(payload, tooling_root=config.tooling_root)


@pytest.mark.parametrize("category", ["new-internal-record", "document-fact"])
def test_unknown_core_record_types_fail_instead_of_leaking_the_input(category):
    with pytest.raises(ValueError, match="Unsupported core result"):
        project_graph_result(result([{"category": category, "span": LOCATION["span"]}]), {})


def test_registry_projection_requires_authored_meaning_from_qualified_snapshots(config):
    definitions = [
        {"category": "node-kind", "id": "facet"},
        {"category": "facet-kind", "id": "area:facet"},
        {"category": "aspect-kind", "id": "area:facet:aspect", "facet_kind": "area:facet", "field_types": {"account": "object"}},
        {"category": "predicate", "id": "owns", "endpoint_pairs": [{"source_kind": "facet", "target_kind": "aspect", "location": LOCATION}]},
        {"category": "predicate", "id": "area:depends", "source_kinds": ["aspect"], "source_aspect_kinds": ["area:facet:aspect"],
         "target_kinds": ["facet"], "target_facet_kinds": ["area:facet"], "cross_perspective": True, "cross_repository": False, "cycles": "forbidden"},
        {"category": "value-set", "id": "area:states", "values": ["ready", "held"]},
    ]
    payload = result([{"category": "registry", "definition": {**definition, "location": LOCATION, "internal": "omit"}}
                      for definition in definitions], operation="registry")
    baseline = project_graph_result(payload, {})
    with pytest.raises(ValueError, match="response contract"):
        validate_graph_result(baseline, tooling_root=config.tooling_root)
    assert all("citation" not in r and "internal" not in r for r in baseline["records"])
    assert "description" not in baseline["records"][0]
    assert baseline["records"][2]["fields"] == [{"name": "account", "type": "object"}]
    assert baseline["records"][3]["endpoint_pairs"] == [{"source": {"node_kind": "facet"}, "target": {"node_kind": "aspect"}}]
    assert baseline["records"][4]["endpoint_pairs"][0]["source"]["aspect_kinds"] == ["area:facet:aspect"]
    assert validate_payload(config.tooling_root, "mcp-graph-result", baseline)  # Projection never invents meaning.
    enriched = deepcopy(payload)
    enriched["records"][0]["definition"]["description"] = "An owned concern."
    enriched["records"][1]["definition"].update(label="Facet", concern="Concern", boundary="Boundary")
    enriched["records"][2]["definition"]["description"] = "Authored aspect meaning."
    enriched["records"][3]["definition"]["endpoint_pairs"][0]["description"] = "Facet owns Aspect."
    enriched["records"][4]["definition"].update(description="Requires another facet.", outgoing_count="One or more when ready.")
    enriched["records"][1]["context"] = {"text": "Authored λ", "offset": 0, "total_characters": 10}
    for key in ("offset", "returned_count", "total_records"):
        del enriched[key]
    projected = project_graph_result(enriched, {})
    validate_graph_result(projected, tooling_root=config.tooling_root)
    assert not validate_payload(config.tooling_root, "mcp-graph-result", projected)
    assert projected["records"][1]["context"] == enriched["records"][1]["context"]
    assert projected["records"][1]["citation"] == CITATION
    assert projected["records"][4]["outgoing_count"] == "One or more when ready."


def test_runtime_validation_checks_recursive_knowledge_and_registry_structure(config):
    payload = project_graph_result(result([{"category": "node", "node": node(content={"title": "value"})}]), {})
    payload["records"][0]["content"]["title"]["value"] = False
    with pytest.raises(ValueError, match="knowledge contract"):
        validate_graph_result(payload, tooling_root=config.tooling_root)
    payload["records"] = [{"category": "registry", "registry_category": "predicate", "id": "owns", "citation": CITATION}]
    with pytest.raises(ValueError, match="response contract"):
        validate_graph_result(payload, tooling_root=config.tooling_root)


def test_graph_tool_uses_context_and_reports_controlled_projection_failures(config):
    requests = []
    rejecting = []
    core = result([{"category": "node", "node": node()}])
    def query_with_context(request):
        requests.append(request)
        if rejecting:
            raise GraphAccessError("scope-unavailable", "Scope unavailable", [
                {"code": "coverage", "message": "Unqualified", "location": LOCATION}])
        return core, {}
    mcp = create_mcp(SimpleNamespace(config=config, query_with_context=query_with_context))
    async def exercise():
        request = {"snapshot_id": "retained", "operation": "select"}
        answer = await mcp.call_tool("graph_query", {"request": request})
        assert not answer.is_error and requests == [request]
        assert "citation" not in answer.structured_content["records"][0]
        assert "span" not in answer.content[0].text
        rejecting.append(True)
        rejected = await mcp.call_tool("graph_query", {"request": request})
        rejecting.clear()
        assert rejected.is_error and rejected.structured_content["error"]["code"] == "scope-unavailable"
        assert "span" not in rejected.content[0].text
        for bad in ({"category": "private-shape", "private": "never expose this"},
                    {"category": "document-fact", "fact": {"text": "private syntax"}},
                    {"category": "node", "node": {"id": "private-data"}},
                    {"category": "node", "node": node(id="private-aspect", node_kind="aspect",
                        aspect_kind="area:aspect", content={"account": {"_type": "object"}}, evidence=[])}):
            core["records"] = [{"category": "node", "node": node(label="Valid neighbor")}, bad]
            failed = await mcp.call_tool("graph_query", {"request": request})
            assert failed.is_error and failed.structured_content["error"]["code"] == "query-failed"
            assert set(failed.structured_content) == {"error"}
            assert "Valid neighbor" not in failed.content[0].text
            assert "private" not in failed.content[0].text
    asyncio.run(exercise())


def test_graph_response_finishes_in_worker_and_controls_error_projection(config, monkeypatch):
    from corpus_mcp import mcp as adapter

    calls = []
    caller = threading.get_ident()
    def observe(name, function):
        def run(*args, **kwargs):
            calls.append((name, threading.get_ident()))
            return function(*args, **kwargs)
        return run
    for name in ("project_graph_result", "validate_graph_result", "project_graph_error", "_response"):
        monkeypatch.setattr(adapter, name, observe(name, getattr(adapter, name)))
    failures = []
    def query(request):
        if failures:
            location = LOCATION if failures[0] == "valid" else {"path": "private-diagnostic"}
            raise GraphAccessError("scope-unavailable", "Unavailable scope", [
                {"code": "coverage", "message": "Unqualified", "location": location}])
        return result([{"category": "node", "node": node()}]), {}
    mcp = create_mcp(SimpleNamespace(config=config, query_with_context=observe("query", query)))
    async def exercise():
        for failure in (None, "valid", "malformed"):
            failures[:] = [failure] if failure else []
            answer = await mcp.call_tool("graph_query", {"request": {"snapshot_id": "retained", "operation": "select"}})
            assert answer.is_error == bool(failure)
            if failure:
                error = answer.structured_content["error"]
                assert error["code"] == ("scope-unavailable" if failure == "valid" else "query-failed")
                assert "private-diagnostic" not in answer.content[0].text
                if failure == "malformed":
                    assert error["diagnostics"] == []
    asyncio.run(exercise())
    assert {name for name, _ in calls} == {
        "query", "project_graph_result", "validate_graph_result", "project_graph_error", "_response"}
    assert all(identity != caller for _, identity in calls)
