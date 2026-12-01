"""MCP request/error units verify actionable rejection without corpus compilation.

Real schemas guard controlled service calls. Core units and the transport suite
own identity resolution, snapshot lifecycle, and client delivery respectively.
"""

import asyncio
import json
from types import SimpleNamespace

import pytest

from continuous_assurance.contract_validation.schemas import schema_validator
from continuous_assurance.graph_access import GraphAccessError
from corpus_mcp.mcp import create_mcp
from corpus_mcp.mcp_projection import project_graph_error


@pytest.mark.parametrize("query,argument,explanation", [
    ({}, "/request/snapshot_id", "required snapshot_id"),
    ({"snapshot_id": "s"}, "/request/operation", "required operation"),
    ({"operation": "lookup"}, "/request", "concrete selection"),
    ({"operation": "paths", "identity": "demo:a"}, "/request/target", "required target"),
    ({"limit": 0}, "/request/limit", "at least 1"),
    ({"limit": True}, "/request/limit", "integer"),
    ({"limit": 5.5}, "/request/limit", "integer"),
    ({"limit": "5"}, "/request/limit", "integer"),
    ({"limit": 201}, "/request/limit", "at most 200"),
    ({"operation": "registry", "identity": "demo:a"}, "/request/identity", "not accepted"),
    ({"operation": "registry", "selection": {"repository": "repo:a"}}, "/request/selection/repository", "only area"),
    ({"operation": "registry", "registry_id": "facet"}, "/request/registry_category", "registry_category"),
    ({"operation": "search", "text": " "}, "/request/text", "non-whitespace"),
    ({"operation": "document", "identity": "demo:a"}, "/request/operation", "one of"),
    ({"operation": "content"}, "/request", "concrete selection"),
    ({"operation": "content", "identity": "demo:a", "source": {"repository": "repo:a", "path": "private.md"}},
     "/request/source", "not supported"),
    ({"operation": "content", "selection": {"perspective": "demo:p"},
      "source": {"repository": "repo:a", "path": "private.md"}}, "/request/source", "not supported"),
    ({"selection": {"repository": 42}}, "/request/selection/repository", "string"),
    ({"operation": "connections", "identity": "demo:p", "source_perspective": None},
     "/request/source_perspective", "string"),
    ({"operation": "connections", "identity": "demo:p", "target_perspective": []},
     "/request/target_perspective", "string"),
    ({"source_perspective": "demo:p"}, "/request/source_perspective", "not accepted"),
    ({"operation": "summaries", "identity": "demo:p", "target_perspective": "demo:q"},
     "/request/target_perspective", "not accepted"),
    ({"unknown~/": "private"}, "/request/unknown~0~1", "not supported"),
])
def test_client_rejection_precedes_service_and_explains_repair(config, query, argument, explanation):
    # Empty/missing-operation cases intentionally omit the ordinary base fields.
    request = query if not query or set(query) == {"snapshot_id"} else {
        "snapshot_id": "s", "operation": "select", **query}
    def unexpected(_):
        pytest.fail("A rejected client request must not enter the service")
    mcp = create_mcp(SimpleNamespace(config=config, query_with_context=unexpected))
    answer = asyncio.run(mcp.call_tool("graph_query", {"request": request}))
    error = answer.structured_content["error"]
    assert answer.is_error and error["code"] == "invalid-query"
    assert error["argument"] == argument and explanation in error["message"]
    assert error["recovery"]["action"] == "revise-query"
    assert json.loads(answer.content[0].text) == answer.structured_content
    schema_validator(config.tooling_root, "mcp-graph-result").validate(answer.structured_content)
    assert "private" not in answer.content[0].text


@pytest.mark.parametrize("code,action,argument", [
    ("invalid-selection", "discover-identity", "/request/identity"),
    ("identity-not-found", "discover-identity", "/request/identity"),
    ("scope-unavailable", "inspect-availability", "/request/identity"),
    ("content-unavailable", "read-captured-source", "/request/identity"),
    ("snapshot-mismatch", "restart-investigation", "/request/snapshot_id"),
    ("invalid-cursor", "revise-query", "/request/cursor"),
    ("invalid-snapshot", "contact-operator", None),
    ("query-failed", "contact-operator", None),
])
def test_shared_rejections_keep_codes_and_offer_supported_recovery(config, code, action, argument):
    shared = GraphAccessError(code, "Rejected capture", argument="/identity" if argument == "/request/identity" else None)
    before = shared.to_payload()
    payload = project_graph_error(shared)
    schema_validator(config.tooling_root, "mcp-graph-result").validate(payload)
    error = payload["error"]
    assert error["code"] == code and error["recovery"]["action"] == action
    assert error.get("argument") == argument and shared.to_payload() == before


def test_reading_rejections_use_the_callers_argument_names():
    wrong_kind = GraphAccessError("invalid-selection", "Expected a Facet identity.", argument="/identity")
    assert project_graph_error(wrong_kind, prefix="", identity_parameter="facet_id")["error"]["argument"] == "/facet_id"


@pytest.mark.parametrize("tool,arguments", [
    ("graph_query", {"request": {"snapshot_id": "retained", "operation": "select"}}),
    ("read_facet", {"snapshot_id": "retained", "facet_id": "demo:facet"}),
    ("read_aspect", {"snapshot_id": "retained", "aspect_id": "demo:aspect"}),
    ("corpus_snapshot", {}),
])
@pytest.mark.parametrize("code", ["invalid-snapshot", "query-failed"])
def test_sanitized_failures_retain_original_diagnostics_in_server_log(config, caplog, tool, arguments, code):
    failures = []
    def reject(*args, **kwargs):
        try:
            raise ValueError("Private underlying cause")
        except ValueError as cause:
            failure = GraphAccessError(code, "Private retained result detail")
            failures.append(failure)
            raise failure from cause
    server = create_mcp(SimpleNamespace(config=config, query=reject, query_with_context=reject, describe=reject))
    result = asyncio.run(server.call_tool(tool, arguments))
    assert result.is_error and result.structured_content["error"]["code"] == code
    assert "Private" not in result.content[0].text
    assert len(caplog.records) == 1
    record = caplog.records[0]
    assert code in record.message and "Private retained result detail" in record.message
    assert record.exc_info[1] is failures[0]
    assert "Private underlying cause" in caplog.text



@pytest.mark.parametrize("kind", ["facet", "aspect"])
@pytest.mark.parametrize("code,core_argument,client_field", [
    ("invalid-selection", "/selection/node_kind", None),
    ("invalid-query", "/operation", None),
    ("invalid-selection", "/identity", "identity"),
    ("snapshot-mismatch", None, "snapshot_id"),
    ("invalid-cursor", None, "cursor"),
])
def test_reading_rejections_only_address_reading_parameters(config, kind, code, core_argument, client_field):
    shared = GraphAccessError(code, "Rejected captured reading", argument=core_argument)
    before = shared.to_payload()
    def reject(request):
        assert request["selection"] == {"node_kind": kind}
        raise shared
    server = create_mcp(SimpleNamespace(config=config, query=reject))
    parameter = f"{kind}_id"
    arguments = {"snapshot_id": "retained", parameter: "demo:identity", "cursor": "returned-cursor"}
    result = asyncio.run(server.call_tool(f"read_{kind}", arguments))
    error = result.structured_content["error"]
    assert result.is_error and error["code"] == code and error["recovery"]["message"]
    if client_field is None:
        assert "argument" not in error
    else:
        field = parameter if client_field == "identity" else client_field
        assert error["argument"] == "/" + field and field in arguments
    assert shared.to_payload() == before and shared.argument == core_argument
