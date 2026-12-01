"""MCP reading adapters expose authored text to content and structured-result clients.

Controlled query results qualify transport shaping and shared-error forwarding
without compilation. The real MCP integration checks shared-core agreement.
"""

import asyncio
import json
from types import SimpleNamespace

from continuous_assurance.contract_validation.schemas import validate_payload
from continuous_assurance.graph_access import GraphAccessError
from corpus_mcp.mcp import create_mcp


def test_reading_tools_expose_identical_text_in_both_result_representations(config):
    calls = []
    text = "## Authored λ 🐈\r\n\r\n[Evidence](corpus:demo:source)  \r\n"
    snapshot = "00000000-0000-4000-8000-000000000000"
    location = {"repository": "repo:example", "path": "facet.md", "span": {
        "start": {"line": 2, "column": 1}, "end": {"line": 9, "column": 1}}}
    def query(request):
        calls.append(request)
        return {"snapshot_id": snapshot, "complete": "cursor" in request,
            "next_cursor": None if "cursor" in request else "continue",
            "records": [{"category": "markdown", "identity": request["identity"],
                         "location": location, "text": text, "offset": 0, "total_characters": len(text) * 2}]}
    mcp = create_mcp(SimpleNamespace(config=config, query=query))
    async def exercise():
        tools = {tool.name: tool for tool in await mcp.list_tools()}
        for name, parameter, kind in (("read_facet", "facet_id", "facet"), ("read_aspect", "aspect_id", "aspect")):
            tool = tools[name]
            assert set(tool.input_schema["properties"]) == {"snapshot_id", parameter, "cursor"}
            assert set(tool.input_schema["required"]) == {"snapshot_id", parameter}
            assert tool.annotations.read_only_hint and not tool.annotations.destructive_hint
            assert not tool.annotations.open_world_hint
            arguments = {"snapshot_id": snapshot, parameter: "demo:identity"}
            for cursor in (None, "continue"):
                if cursor:
                    arguments["cursor"] = cursor
                result = await mcp.call_tool(name, arguments)
                assert not result.is_error
                assert result.content[0].text == text
                metadata = result.structured_content
                assert not validate_payload(config.tooling_root, "graph-result", metadata, definition="markdownReadResult")
                assert set(metadata) == {"snapshot_id", "identity", "text", "offset", "total_characters", "complete", "next_cursor"}
                assert metadata["text"] == text
                assert metadata["complete"] == bool(cursor)
                assert result.content[1].text == "Corpus read metadata: " + json.dumps({key: value for key, value in metadata.items() if key != "text"})
                assert text not in result.content[1].text
                assert calls[-1] == {"snapshot_id": snapshot, "operation": "markdown", "identity": "demo:identity",
                                     "selection": {"node_kind": kind}, **({"cursor": cursor} if cursor else {})}
    asyncio.run(exercise())


def test_reading_tools_forward_shared_rejections(config):
    def reject(request):
        raise GraphAccessError("invalid-selection", "Expected a Facet identity.")
    mcp = create_mcp(SimpleNamespace(config=config, query=reject))
    async def exercise():
        result = await mcp.call_tool("read_facet", {"snapshot_id": "active", "facet_id": "demo:aspect"})
        assert result.is_error and result.structured_content["error"]["code"] == "invalid-selection"
        assert len(result.content) == 1 and '"error"' in result.content[0].text
    asyncio.run(exercise())
