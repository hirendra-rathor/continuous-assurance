"""MCP integration retains nested typed content and authored source text.

Two fictional queue subjects use an independent profile extension and real
compiler/Rego validation. The real MCP adapter serves discovery, lookup, and
reading; transport and lifecycle remain covered by the stdio process tests.
"""

import asyncio
from types import SimpleNamespace

from continuous_assurance.corpus_snapshots import build_corpus
from continuous_assurance.graph_access import GraphAccess
from corpus_mcp.mcp import create_mcp
from corpus_mcp.queries import decode_query
from tests.integration.corpus_cli.profile_support import profile_inputs, structured_inputs
from tests.integration.runtime.support import repository, compilation_inputs


def test_structured_profile_content_survives_mcp_retrieval(structured_inputs):
    inputs = structured_inputs
    result = build_corpus(inputs.selection, tooling_root=inputs.tooling)
    assert result.validation_result["outcome"] == "pass", result.validation_result["diagnostics"]
    asyncio.run(_assert_profile_mcp(result.snapshot, inputs))


async def _assert_profile_mcp(snapshot, inputs):
    access = GraphAccess(snapshot, tooling_root=inputs.tooling)

    def query_with_context(request):
        result = access.query(decode_query(request))
        return result.to_payload(), access.knowledge_context(result)

    server = create_mcp(SimpleNamespace(
        config=SimpleNamespace(tooling_root=inputs.tooling),
        describe=lambda snapshot_id=None: access.describe(),
        query=lambda request: query_with_context(request)[0],
        query_with_context=query_with_context,
    ))
    description = await server.call_tool("corpus_snapshot", {})
    assert not description.is_error
    snapshot_id = description.structured_content["snapshot_id"]
    selected = await server.call_tool("graph_query", {"request": {
        "snapshot_id": snapshot_id, "operation": "select", "detail": "full",
        "selection": {"aspect_kind": "architecture:subsystem:boundary"},
    }})
    assert not selected.is_error and selected.structured_content["complete"]
    records = selected.structured_content["records"]
    assert len(records) == 2
    core_nodes = {node["id"]: node for node in snapshot.graph["nodes"]}
    for record in records:
        identity = record["id"]
        original = core_nodes[identity]["content"]["details"]
        projected = record["content"]["details"]
        assert projected["text"] == original["_text"]
        fields = projected["fields"]
        assert fields["check-results"]["collection"]["columns"] == ["label", "enabled", "target"]
        assert fields["check-results"]["collection"]["rows"] == original["_sections"]["check-results"]["_rows"]
        assert fields["check-results"]["collection"]["rows"][0]["enabled"] is False
        assert fields["check-results"]["collection"]["rows"][0]["target"] == {"$ref": "queue-system:architecture:subsystem/queue:boundary"}
        retry = fields["failure-and-recovery"]["fields"]["retry-policy"]
        assert retry["fields"]["enabled"]["value"] is False
        assert record["evidence"] == ["demo:evidence/design"]
        looked_up = await server.call_tool("graph_query", {"request": {
            "snapshot_id": snapshot_id, "operation": "lookup", "identity": identity,
        }})
        assert not looked_up.is_error and looked_up.structured_content["records"] == [record]
        reading = await server.call_tool("read_aspect", {"snapshot_id": snapshot_id, "aspect_id": identity})
        assert not reading.is_error and reading.structured_content["complete"]
        subject = record["owner"].rsplit("/", 1)[1]
        authored = (inputs.corpus / f"architecture/subsystem/{subject}.md").read_text()
        assert reading.content[0].text == authored[authored.index("## Boundary"):authored.index("## Responsibility Allocation")]
