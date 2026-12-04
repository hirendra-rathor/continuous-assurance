"""MCP graph presentation tests qualify labeled pages, completion, and rejection.

Synthetic contract examples exercise schema and topology checks, documented size
comparisons, and the MCP failure boundary. Independent retained graph fixtures
qualify completion states without fixing the published examples to test identities.
Shared units own individual topology faults; the real transport suite owns capture,
continuation, and evidence retrieval.
"""

from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
import asyncio
import json

import pytest

from corpus_mcp import mcp
from corpus_mcp.mcp_projection import validate_graph_result
from corpus_mcp.queries import decode_query
from continuous_assurance.graph_access.cache import QueryCache
from continuous_assurance.graph_access.index import GraphIndex
from tests.component.graph_access.context_support import access_fixture, P, A, C, D, E, PRED, LOCATION, SNAPSHOT
from continuous_assurance.yaml_loader import load_trusted_yaml
from tests.component.graph_access.test_file_evidence import queried, request as file_request


CONTRACT_ROOT = Path(__file__).resolve().parents[3] / "contracts/continuous-assurance"


@pytest.mark.parametrize("mode", ["complete", "truncated", "unsupported", "empty"])
def test_file_evidence_projection_preserves_support_qualifiers_and_completion(config, mode):
    def change(graph, reference):
        if mode == "unsupported":
            reference["content"] = {"title": "Remote", "uri": "https://example.test/x", "revision": "a" * 40}
    access = queried(change)
    base = file_request(limit=1, max_work=5 if mode == "truncated" else 10000).to_payload()
    base["source_files"][0]["revision"] = "a" * 40
    if mode == "empty":
        base["source_files"][0]["path"] = "missing.py"
    def query(request):
        return access.query(decode_query(request)).to_payload(), {}
    server = mcp.create_mcp(SimpleNamespace(config=config, query_with_context=query))
    async def check():
        request, kinds = base, set()
        while True:
            core, _ = query(request)
            answer = await server.call_tool("graph_query", {"request": request})
            assert not answer.is_error, answer
            page = answer.structured_content
            assert json.loads(answer.content[0].text) == page
            for field in ("source_files", "complete", "truncated", "total_records", "next_cursor"):
                assert page[field] == core[field]
            for original, projected in zip(core["records"], page["records"], strict=True):
                kinds.add(projected["consumer_kind"])
                assert projected["revision_status"] == "unverified"
                for field in ("source_file", "locator", "consumer_id", "consumer_kind", "evidence_index", "evidence_pointer"):
                    assert projected[field] == original[field]
                assert projected["source_reference"]["content"]["path"]["value"] == original["source_reference"]["content"]["path"]
                assert projected["source_reference"]["content"]["lines"]["fields"]["start"]["value"] == 2
                assert projected["support"]["category"] == original["support"]["category"]
                assert projected["source_reference_citation"] == {key: LOCATION[key] for key in ("repository", "path")}
            if not page["next_cursor"]:
                assert page["complete"] is (mode in {"complete", "empty"})
                if mode == "complete":
                    assert kinds == {"aspect", "relationship-claim"}
                break
            request = {**request, "cursor": page["next_cursor"]}
    asyncio.run(check())


@pytest.mark.parametrize("field,value", [("evidence_pointer", "/evidence/100"), ("consumer_id", C),
                                         ("locator", {"repository": "repo:source", "path": "other.py"})])
def test_mcp_validation_rejects_inconsistent_file_evidence(field, value, config):
    from corpus_mcp.mcp_projection import project_graph_result
    core = queried().query(file_request()).to_payload()
    page = project_graph_result(core, {})
    page["records"][0][field] = value
    with pytest.raises((ValueError, KeyError)):
        validate_graph_result(page, tooling_root=config.tooling_root)


@pytest.mark.parametrize("kind", ["kinds", "connections", "unconnected-facets"])
@pytest.mark.parametrize("max_work", [1000, 1])
def test_report_projection_preserves_measurements_and_completion(config, kind, max_work):
    access = access_fixture()
    access._results = QueryCache()
    def query(request):
        return access.query(decode_query(request)).to_payload(), {}
    server = mcp.create_mcp(SimpleNamespace(config=config, query_with_context=query))
    base = {"snapshot_id": SNAPSHOT, "operation": "report", "report_kind": kind,
            "limit": 1, "max_work": max_work}
    if kind != "kinds":
        base.update(identity=P, source_perspective=P, target_perspective=P)
    if kind == "unconnected-facets":
        base["categories"] = ["structural"]
    async def check():
        request = base
        while True:
            core, _ = query(request)
            answer = await server.call_tool("graph_query", {"request": request})
            assert not answer.is_error, answer
            page = answer.structured_content
            assert json.loads(answer.content[0].text) == page
            for field in ("report_scope", "denominators", "measurement_complete", "records",
                          "offset", "returned_count", "total_records", "next_cursor"):
                assert page[field] == core[field]
            assert page["nodes"] == {} and page["measurement_complete"] is (max_work == 1000)
            if page["next_cursor"] is None:
                assert page["complete"] is (max_work == 1000)
                break
            request = {**request, "cursor": page["next_cursor"]}
    asyncio.run(check())


@pytest.mark.parametrize("focus,argument", [
    ({"identity": A}, "/request/identity"),
    ({"selection": {"perspective": P, "aspect": A}}, "/request/selection/aspect"),
])
def test_absence_focus_rejection_identifies_the_supplied_argument(config, focus, argument):
    access = access_fixture()
    access._results = QueryCache()
    def query(request):
        return access.query(decode_query(request)).to_payload(), {}
    server = mcp.create_mcp(SimpleNamespace(config=config, query_with_context=query))
    answer = asyncio.run(server.call_tool("graph_query", {"request": {
        "snapshot_id": SNAPSHOT, "operation": "report", "report_kind": "unconnected-facets", **focus}}))
    assert answer.is_error
    error = answer.structured_content["error"]
    assert error["code"] == "invalid-selection" and error["argument"] == argument


def test_endpoint_scope_survives_mcp_pages_empty_results_and_work_bounds(config):
    access = access_fixture()
    access._results = QueryCache()
    def query(request):
        return access.query(decode_query(request)).to_payload(), {}
    server = mcp.create_mcp(SimpleNamespace(config=config, query_with_context=query))
    base = {"snapshot_id": SNAPSHOT, "operation": "connections", "identity": P,
            "source_perspective": P, "target_perspective": P, "direction": "both",
            "categories": ["relationship-claim"], "limit": 1}
    async def check():
        for options in ({}, {"identity": E}, {"max_work": 1}):
            request, returned = {**base, **options}, []
            while True:
                core, _ = query(request)
                answer = await server.call_tool("graph_query", {"request": request})
                assert not answer.is_error, answer
                page = answer.structured_content
                assert json.loads(answer.content[0].text) == page
                assert page["connection_scope"] == core["connection_scope"]
                assert page["total_records"] == core["total_records"]
                for original, projected in zip(core["records"], page["records"], strict=True):
                    assert projected == {"category": "relationship-claim", **{
                        key: value for key, value in original["claim"].items() if key != "location"}}
                returned.extend(page["records"])
                if page["next_cursor"] is None:
                    assert page["complete"] is ("max_work" not in options)
                    break
                request = {**request, "cursor": page["next_cursor"]}
            assert bool(returned) is (not options)
    asyncio.run(check())


@pytest.mark.parametrize("value,code", [("model:unknown", "identity-not-found"),
    (A, "invalid-selection"), (C, "invalid-selection"), ("perspective:missing", "scope-unavailable")])
def test_endpoint_scope_rejections_keep_identity_and_argument(config, value, code):
    access = access_fixture(unavailable=True)
    def query(request):
        return access.query(decode_query(request)).to_payload(), {}
    server = mcp.create_mcp(SimpleNamespace(config=config, query_with_context=query))
    answer = asyncio.run(server.call_tool("graph_query", {"request": {
        "snapshot_id": SNAPSHOT, "operation": "connections", "identity": P, "target_perspective": value}}))
    assert answer.is_error
    error = answer.structured_content["error"]
    assert error["code"] == code and error["argument"] == "/request/target_perspective"
    if code != "invalid-selection":
        assert value in error["message"]
    assert error["recovery"]["action"] == ("inspect-availability" if code == "scope-unavailable" else "discover-identity")


@pytest.fixture
def examples():
    return load_trusted_yaml(CONTRACT_ROOT / "examples/mcp-exchanges.yaml")["graph_calls"]


@pytest.mark.parametrize("predicates,complete", [([], False), ([PRED], True)])
def test_empty_path_completion_preserves_predicate_scope(config, predicates, complete):
    access = access_fixture()
    # d can reach a through a reference; only a and b have outgoing claims.
    access._snapshot.graph["content_references"].append({
        "source": D, "target": A, "pointer": "/content/follow-up", "location": LOCATION})
    access._index = GraphIndex(access._snapshot)
    access._results = QueryCache()
    def query(request):
        return access.query(decode_query(request)).to_payload(), {}
    server = mcp.create_mcp(SimpleNamespace(config=config, query_with_context=query))
    request = {"snapshot_id": SNAPSHOT, "operation": "paths", "identity": D, "target": P,
               "selection": {"perspective": P}, "predicates": predicates, "max_depth": 1, "max_work": 100}
    answer = asyncio.run(server.call_tool("graph_query", {"request": request}))
    assert not answer.is_error, answer
    page = answer.structured_content
    assert json.loads(answer.content[0].text) == page
    assert page["snapshot_id"] == SNAPSHOT and page["selection"] == {"perspective": P}
    assert page["perspectives"] == [P] and page["unavailable_perspectives"] == []
    assert page["records"] == [] and page["nodes"] == {}
    assert page["complete"] is complete and page["truncated"] is (not complete)
    assert page["limit_reasons"] == ([] if complete else ["max-depth"])
    assert not page["has_more"] and page["next_cursor"] is None
    assert page["total_records"] == (0 if complete else None)


def test_work_limit_survives_last_page_and_larger_page_size(config):
    access = access_fixture()
    access._results = QueryCache()
    def query(request):
        return access.query(decode_query(request)).to_payload(), {}
    server = mcp.create_mcp(SimpleNamespace(config=config, query_with_context=query))
    base = {"snapshot_id": SNAPSHOT, "operation": "select", "limit": 1, "max_work": 2}
    async def check():
        request, records = base, []
        for more in (True, False):
            answer = await server.call_tool("graph_query", {"request": request})
            assert not answer.is_error, answer
            page = answer.structured_content
            assert json.loads(answer.content[0].text) == page
            assert page["has_more"] is more and bool(page["next_cursor"]) is more
            assert not page["complete"] and page["truncated"]
            assert page["limit_reasons"] == ["max-work"] and page["total_records"] is None
            assert page["returned_count"] == 1 and page["offset"] == len(records)
            records.extend(page["records"])
            if more:
                request = {**base, "cursor": page["next_cursor"]}
        # A larger page returns the same bounded discovery, not a complete inventory.
        answer = await server.call_tool("graph_query", {"request": {**base, "limit": 2}})
        assert not answer.is_error, answer
        page = answer.structured_content
        assert page["records"] == records
        assert not page["has_more"] and page["next_cursor"] is None
        assert not page["complete"] and page["truncated"]
        assert page["limit_reasons"] == ["max-work"] and page["total_records"] is None
    asyncio.run(check())


def test_complete_selection_retains_validation_warning(config):
    access = access_fixture()
    warning = {"code": "example.review-warning", "severity": "warning", "owner": "area:example", "subject": P,
               "message": "Review the authored design assumptions."}
    access._snapshot.availability[0]["diagnostics"] = [{**warning, "location": LOCATION}]
    access._results = QueryCache()
    def query(request):
        return access.query(decode_query(request)).to_payload(), {}
    server = mcp.create_mcp(SimpleNamespace(config=config, query_with_context=query))
    answer = asyncio.run(server.call_tool("graph_query", {"request": {
        "snapshot_id": SNAPSHOT, "operation": "select", "selection": {"perspective": P}}}))
    assert not answer.is_error, answer
    page = answer.structured_content
    assert json.loads(answer.content[0].text) == page
    assert page["complete"] and not page["truncated"] and not page["has_more"]
    assert page["next_cursor"] is None and page["limit_reasons"] == []
    assert page["perspectives"] == [P] and page["unavailable_perspectives"] == []
    assert page["total_records"] == len(page["records"]) > 0
    assert page["diagnostics"] == [{**warning, "citation": {"repository": "repo:corpus", "path": "model.md"}}]


@pytest.mark.parametrize("name", [
    "connections", "labeled-path", "perspective-dependencies", "rollup",
    "empty-depth-cutoff", "empty-predicate-scope", "truncated-first-page", "truncated-continuation",
    "complete-with-validation-warning",
])
def test_documented_graph_pages_satisfy_runtime_invariants(config, examples, name):
    validate_graph_result(examples[name]["result"], tooling_root=config.tooling_root)


@pytest.mark.parametrize("hazard", ["missing-endpoint", "missing-owner", "owner-label", "facet-owner-label", "direction", "support-count"])
def test_graph_inconsistency_returns_only_controlled_error(config, examples, monkeypatch, hazard):
    case = examples["rollup" if hazard == "support-count" else "labeled-path"]
    payload = deepcopy(case["result"])
    identity = next(key for key, node in payload["nodes"].items() if node["node_kind"] == "aspect")
    if hazard == "missing-endpoint":
        del payload["nodes"][identity]
    elif hazard == "missing-owner":
        del payload["nodes"][payload["nodes"][identity]["owner"]]
    elif hazard == "owner-label":
        payload["nodes"][identity]["owner_label"] = "Unrelated facet"
    elif hazard == "facet-owner-label":
        payload["nodes"][payload["nodes"][identity]["owner"]]["owner_label"] = "Unverified Perspective"
    elif hazard == "direction":
        payload["records"][0]["directions"] = ["outgoing"]
    else:
        payload["records"][0]["count"] = 2
    monkeypatch.setattr(mcp, "project_graph_result", lambda *_: payload)
    server = mcp.create_mcp(SimpleNamespace(config=config, query_with_context=lambda _: ({}, {})))
    answer = asyncio.run(server.call_tool("graph_query", case["arguments"]))
    assert answer.is_error
    assert answer.structured_content["error"]["code"] == "query-failed"
    assert set(answer.structured_content) == {"error"}
    assert json.loads(answer.content[0].text) == answer.structured_content
    assert "Admission" not in answer.content[0].text


@pytest.mark.parametrize("name,table_label", [
    ("connections", "Three connections"),
    ("labeled-path", "Three alternative one-edge paths"),
    ("rollup", "One rollup with three supports"),
])
def test_node_dictionary_avoids_repeating_equivalent_endpoint_metadata(config, examples, name, table_label):
    page = deepcopy(examples[name]["result"])
    claim = deepcopy(examples["connections"]["result"]["records"][0])
    supports = [{**deepcopy(claim), "id": claim["id"] + f"-{number}",
                 "context": f"Independent support {number}; applies only after approval."} for number in range(3)]
    if name == "connections":
        page["records"] = supports
    elif name == "labeled-path":
        page["records"] = [{**deepcopy(page["records"][0]), "connections": [support]} for support in supports]
    else:
        page["records"][0].update(supports=supports, count=3, total_supports=3)
        page.update(complete=True, has_more=False, next_cursor=None)
    page.update(returned_count=len(page["records"]), total_records=len(page["records"]))
    validate_graph_result(page, tooling_root=config.tooling_root)

    def expanded_node(identity):
        value = {"id": identity, **page["nodes"][identity]}
        if value["node_kind"] == "aspect":
            value["owning_facet"] = expanded_node(value["owner"])
        return value

    def inline_record(record):
        value = deepcopy(record)
        for endpoint in ("source", "target"):
            if endpoint in value:
                value[endpoint] = expanded_node(value[endpoint])
        if value["category"] == "path":
            value["nodes"] = [expanded_node(identity) for identity in value["nodes"]]
        for nested in ("connections", "supports"):
            if nested in value:
                value[nested] = [inline_record(item) for item in value[nested]]
        return value

    inline = {key: value for key, value in page.items() if key != "nodes"}
    inline["records"] = [inline_record(record) for record in page["records"]]
    # Same default JSON serialization as the sole MCP text block. This compares
    # equivalent knowledge with repeated metadata, not an unlabeled baseline.
    compact_size, inline_size = len(json.dumps(page)), len(json.dumps(inline))
    assert compact_size < inline_size
    assert len(page["nodes"]) == 4
    row = f"| {table_label} | {compact_size:,} | {inline_size:,} |"
    documented = (CONTRACT_ROOT / "corpus-mcp-query.md").read_text(encoding="utf-8")
    assert row in documented.splitlines(), f"Document the measured comparison: {row}"
    print(json.dumps({"case": name, "compact_characters": compact_size,
                      "repeated_metadata_characters": inline_size}, sort_keys=True))
