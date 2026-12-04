"""MCP context units verify selection, complete support and response byte bounds.

Real Graph Access indices and service decoding feed the MCP adapter without a
compiler or HTTP server. The transport suite covers one real qualified capture.
"""

import asyncio
from copy import deepcopy
import json
from types import SimpleNamespace

import pytest

from corpus_mcp.mcp import create_mcp
from corpus_mcp.mcp_projection import validate_graph_result
from corpus_mcp.queries import SnapshotQueries
from continuous_assurance.contract_validation.schemas import schema_validator
from continuous_assurance.graph_access import GraphAccessError, GraphQuery
from continuous_assurance.graph_access.context import ContextAssembly
from tests.component.graph_access.context_support import A, B, C, D, E, F, PRED, SNAPSHOT, access_fixture


class QueryService(SnapshotQueries):
    def __init__(self, config):
        self.config = config

    def _access(self, snapshot_id):
        raise AssertionError("Supply controlled query access in this unit test")


def client(config, monkeypatch, **options):
    access = access_fixture(**options)
    service = QueryService(config)
    acquisitions = []

    def acquire(snapshot_id):
        acquisitions.append(snapshot_id)
        return SimpleNamespace(graph=access, selection_context=None)

    monkeypatch.setattr(service, "_access", acquire)
    server = create_mcp(service)

    def call(**options):
        return asyncio.run(server.call_tool("graph_query", {"request": {
            "snapshot_id": SNAPSHOT, "operation": "context", "identities": [A], **options}}))

    return call, access, acquisitions


def test_context_projects_complete_content_and_support_from_one_handle(config, monkeypatch):
    call, access, acquisitions = client(config, monkeypatch)
    answer = call(include_provenance=True)
    assert not answer.is_error, answer
    page = answer.structured_content
    assert acquisitions == [SNAPSHOT]
    assert json.loads(answer.content[0].text) == page
    assert page["complete"] and page["requested_identities"] == [A]
    assert set(page["nodes"]) == {A, B, C, F} and D not in page["nodes"]
    assert "content" not in page["nodes"][F]
    for identity in (A, B, C):
        node = page["nodes"][identity]
        original = access._index.nodes[identity]
        assert node["content"] == {name: {"type": "string", "value": field["_text"]}
                                   for name, field in original["content"].items()}
        assert node["evidence"] == [E] and node["owner_label"] == F
    assert set(page["predicates"]) == {PRED} and set(page["evidence"]) == {E}
    assert page["predicates"][PRED]["description"] == "Relates the supplied subjects."
    assert page["evidence"][E]["content"]["revision"]["value"] == "a" * 40
    assert set(page["provenance"]) == {A, B, C, E, *(r["id"] for r in page["records"])}
    assert all(value == {"repository": "repo:corpus", "path": "model.md"}
               for value in page["provenance"].values())
    assert "provenance" not in call().structured_content


def test_claim_context_keeps_full_actual_facet_endpoints(config, monkeypatch):
    call, _, _ = client(config, monkeypatch, facet_endpoint=True)
    identity = f"{F}:relationships/claim-1"
    answer = call(identities=[identity])
    assert not answer.is_error
    page = answer.structured_content
    assert [record["id"] for record in page["records"]] == [identity]
    assert set(page["nodes"]) == {A, B, C, D, F}
    assert all("content" in value for value in page["nodes"].values())
    serialized = GraphQuery(SNAPSHOT, "context", identities=(identity,)).to_payload()
    assert not {"direction", "categories", "predicates"} & serialized.keys()
    assert not call(**serialized).is_error
    # A client may materialize every applicable advertised default. Those
    # defaults must still leave claim-only filters omitted.
    schema = schema_validator(config.tooling_root, "mcp-graph-query").schema["$defs"]["query"]
    rule = next(rule for rule in schema["allOf"]
                if rule["if"].get("properties", {}).get("operation") == {"const": "context"})
    defaults = {name: definition["default"]
                for properties in (schema["properties"], rule["then"]["properties"])
                for name, definition in properties.items()
                if isinstance(definition, dict) and "default" in definition}
    assert not call(identities=[identity], **defaults).is_error


def test_mcp_bytes_page_whole_units_and_bind_the_cursor(config, monkeypatch):
    call, _, acquisitions = client(config, monkeypatch, text_size=300)
    first = call(limit=1)
    bound = len(first.content[0].text.encode("utf-8"))
    whole = call()
    assert len(whole.content[0].text.encode("utf-8")) > bound
    first = call(max_response_bytes=bound)
    assert not first.is_error and first.structured_content["has_more"]
    second = call(max_response_bytes=bound, cursor=first.structured_content["next_cursor"])
    assert not second.is_error and second.structured_content["complete"]
    assert len(acquisitions) == 4
    for page in (first, second):
        assert len(page.content[0].text.encode("utf-8")) <= bound
        assert page.structured_content["nodes"][A] == whole.structured_content["nodes"][A]
        assert set(page.structured_content["predicates"]) == {PRED}
        assert set(page.structured_content["evidence"]) == {E}
    assert first.structured_content["records"] + second.structured_content["records"] == whole.structured_content["records"]
    changed = call(max_response_bytes=bound + 1, cursor=first.structured_content["next_cursor"])
    assert changed.is_error and changed.structured_content["error"]["code"] == "invalid-cursor"


@pytest.mark.parametrize("options,code,argument", [
    ({"identities": [A, A]}, "invalid-query", "/request/identities"),
    ({"identities": [F]}, "invalid-selection", "/request/identities/0"),
    ({"identities": ["model:absent"]}, "identity-not-found", "/request/identities/0"),
    ({"identities": [A, f"{F}:relationships/claim-0"]}, "invalid-selection", "/request/identities"),
    ({"identities": [f"{F}:relationships/claim-0"], "direction": "both"}, "invalid-query", "/request/direction"),
    ({"max_response_bytes": 1024}, "response-too-large", "/request/max_response_bytes"),
    ({"snapshot_id": "00000000-0000-4000-8000-000000000002"}, "snapshot-mismatch", "/request/snapshot_id"),
])
def test_context_errors_remain_actionable(config, monkeypatch, options, code, argument):
    call, _, _ = client(config, monkeypatch)
    answer = call(**options)
    assert answer.is_error
    error = answer.structured_content["error"]
    assert error["code"] == code and error["argument"] == argument
    if code == "response-too-large":
        assert error["recovery"]["action"] == "revise-query"
        assert error["diagnostics"][0]["subject"]
        assert set(answer.structured_content) == {"error"}


def test_context_exposes_availability_and_work_gaps(config, monkeypatch):
    call, _, _ = client(config, monkeypatch, unavailable=True)
    page = call().structured_content
    assert not page["complete"] and page["total_records"] is None
    assert page["unavailable_perspectives"] == ["perspective:missing"]
    assert C not in page["nodes"]
    page = call(max_work=1).structured_content
    assert page["truncated"] and page["limit_reasons"] == ["max-work"]
    assert page["nodes"] == page["predicates"] == page["evidence"] == {}
    assert page["diagnostics"][0]["code"] == "corpus.context-selection-incomplete"


def test_ambiguous_predicate_uses_availability_recovery_without_a_registry_argument(config, monkeypatch):
    call, access, _ = client(config, monkeypatch)
    access._registry.by_key["predicate", PRED] *= 2
    answer = call()
    assert answer.is_error
    error = answer.structured_content["error"]
    assert error["code"] == "scope-unavailable" and "argument" not in error
    assert error["recovery"]["action"] == "inspect-availability"


def test_query_boundary_rejects_context_with_missing_support(config, monkeypatch):
    access = access_fixture()
    service = QueryService(config)
    monkeypatch.setattr(service, "_access", lambda _: SimpleNamespace(graph=access, selection_context=None))
    assemble = ContextAssembly.unit

    def missing_definitions(self, *args, **kwargs):
        unit = assemble(self, *args, **kwargs)
        unit.predicates.clear()
        return unit

    monkeypatch.setattr(ContextAssembly, "unit", missing_definitions)
    with pytest.raises(GraphAccessError) as error:
        service.query({"snapshot_id": SNAPSHOT, "operation": "context", "identities": [A]})
    assert error.value.code == "invalid-snapshot"


def test_service_rejects_measurement_for_operations_without_a_byte_bound(config, monkeypatch):
    service = QueryService(config)
    monkeypatch.setattr(service, "_access", lambda _: SimpleNamespace(graph=access_fixture(), selection_context=None))
    with pytest.raises(GraphAccessError) as error:
        service.query_with_context({"snapshot_id": SNAPSHOT, "operation": "connections", "identity": A},
                                   measure=lambda *_: 0)
    assert error.value.code == "invalid-query" and error.value.argument == "/operation"


@pytest.mark.parametrize("fault", ["content", "owner-label", "definition", "evidence", "provenance", "extra-node"])
def test_context_response_validation_rejects_lost_or_unrelated_support(config, monkeypatch, fault):
    call, _, _ = client(config, monkeypatch)
    page = deepcopy(call(include_provenance=True).structured_content)
    if fault == "content":
        del page["nodes"][B]["content"]
    elif fault == "owner-label":
        page["nodes"][A]["owner_label"] = "Unrelated label"
    elif fault in {"definition", "evidence", "provenance"}:
        page[{"definition": "predicates"}.get(fault, fault)].clear()
    else:
        page["nodes"]["model:unrelated"] = {"node_kind": "perspective", "label": "Unrelated"}
    with pytest.raises(ValueError):
        validate_graph_result(page, tooling_root=config.tooling_root)
