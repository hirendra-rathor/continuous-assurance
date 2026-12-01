"""MCP knowledge conversion units preserve authored values and collection meaning.

Synthetic core records exercise the pure converter against real MCP schemas;
snapshot metadata acquisition and transport wiring have separate suites.
"""

from copy import deepcopy

import pytest

from continuous_assurance.contract_validation.schemas import validate_payload
from corpus_mcp.mcp_knowledge import project_content


def section(name, kind, **values):
    return {"_name": name, "_type": kind, "_heading": name.title(), "_level": 3,
            "_location": {"span": {"start": {"line": 4}}}, **values}


def aspect(content, metadata):
    return {"id": "model:aspect", "node_kind": "aspect", "content": content}, {"model:aspect": metadata}


def test_nested_sections_keep_qualifications_references_order_and_empty_values(config):
    children = {
        "decision": section("decision", "boolean", _value=False),
        "target": section("target", "reference", _value={"$ref": "model:target"}),
        "empty": section("empty", "references", _items=[]),
        "names": section("names", "strings", _items=["λ", "β"]),
        "switches": section("switches", "booleans", _items=[True, False]),
        "table": section("table", "records", _rows=[{"second": False, "first": {"$ref": "model:target"}}]),
        "qualification": section("qualification", "string", _text="Only when **approved**.\nNo inference."),
        "empty-table": section("empty-table", "records", _rows=[]),
    }
    fields = {name: {"type": item["_type"]} for name, item in children.items()}
    fields["table"]["columns"] = ["second", "first"]
    fields["empty-table"]["columns"] = ["declared"]
    node, context = aspect({"account": section("account", "object", _text="", _items=[], _sections=children)},
        {"account": {"type": "object", "content_type": "references", "fields": fields}})
    before = deepcopy((node, context))
    result = project_content(node, context)
    assert not validate_payload(config.tooling_root, "mcp-knowledge", result)
    account = result["account"]
    assert account["text"] == "" and account["label"] == "Account"
    assert account["collection"] == {"type": "list", "item_type": "reference", "items": []}
    assert account["fields"]["decision"]["value"] is False
    assert account["fields"]["target"]["value"] == {"$ref": "model:target"}
    assert account["fields"]["names"]["items"] == ["λ", "β"]
    assert account["fields"]["switches"]["items"] == [True, False]
    assert account["fields"]["qualification"]["value"] == children["qualification"]["_text"]
    assert account["fields"]["table"]["columns"] == ["second", "first"]
    assert list(account["fields"]["table"]["rows"][0]) == ["second", "first"]
    assert account["fields"]["empty-table"]["rows"] == []
    assert "absent" not in account["fields"]
    assert (node, context) == before
    account["fields"]["target"]["value"].clear()
    assert (node, context) == before


def test_context_json_preserves_dynamic_names_and_nested_container_types(config):
    node = {"node_kind": "modeled-system", "content": {"span": None, "_name": "authored",
        "_type": {"span": 3.5}, "empty": [], "mixed": [False, 1, None, {"$ref": "model:target"}, [1], {"key": "value"}],
        "objects": [{"a": True}], "nulls": [None], "numbers": [1, 2.5]}}
    result = project_content(node, {})
    assert not validate_payload(config.tooling_root, "mcp-knowledge", result)
    assert result["span"] == {"type": "null", "value": None}
    assert result["_name"]["value"] == "authored"
    assert result["_type"]["fields"]["span"]["value"] == 3.5
    assert result["empty"] == {"type": "list", "items": [], "item_type": "mixed"}
    assert result["mixed"]["item_type"] == "mixed"
    assert result["mixed"]["items"][:4] == [False, 1, None, {"$ref": "model:target"}]
    assert result["objects"]["item_type"] == "object"
    assert result["nulls"]["item_type"] == "null"
    assert result["numbers"]["item_type"] == "number"


@pytest.mark.parametrize("value,metadata,message", [
    (section("field", "records", _rows=[{"unknown": "value"}]), {"type": "records", "columns": ["known"]}, "row fields"),
    (section("field", "records", _rows=[]), {"type": "records", "columns": ["same", "same"]}, "distinct"),
    (section("field", "records", _rows=[{"known": []}]), {"type": "records", "columns": ["known"]}, "scalars"),
    (section("field", "references", _items=["not a reference"]), {"type": "references"}, "declared type"),
    (section("field", "boolean", _value="false"), {"type": "boolean"}, "declared type"),
    (section("field", "unknown"), {"type": "unknown"}, "unsupported"),
    (section("field", "string", _text="value"), {"type": "boolean"}, "disagree"),
    (section("field", "reference", _value={"$ref": ""}), {"type": "reference"}, "nonempty"),
    (section("field", "object", _sections={}, _items=[], _rows=[]),
     {"type": "object", "fields": {}, "content_type": "references", "columns": ["known"]}, "one declared collection"),
])
def test_invalid_knowledge_fails_without_omitting_meaning(value, metadata, message):
    node, context = aspect({"field": value}, {"field": metadata})
    with pytest.raises(ValueError, match=message):
        project_content(node, context)


@pytest.mark.parametrize("value", [float("nan"), float("inf"), set()])
def test_context_rejects_values_outside_json(value):
    with pytest.raises(ValueError):
        project_content({"node_kind": "repository", "content": {"value": value}}, {})
