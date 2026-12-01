"""Pure MCP conversion of authored knowledge into named, typed fields.

Only Aspect sections have compiler metadata. Context nodes carry ordinary JSON;
their authored keys, including underscore names and ``span``, remain content.
"""

from copy import deepcopy
import math


ITEM_TYPES = {"strings": "string", "booleans": "boolean", "references": "reference"}


def _kind(value):
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, (int, float)):
        if isinstance(value, float) and not math.isfinite(value):
            raise ValueError("Knowledge numbers must be finite.")
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "list"
    if isinstance(value, dict):
        return "reference" if set(value) == {"$ref"} else "object"
    raise ValueError("Knowledge must contain JSON values.")


def _atom(value):
    if _kind(value) in {"list", "object"}:
        raise ValueError("Table cells and declared list items must be scalars or references.")
    if _kind(value) == "reference" and (not isinstance(value["$ref"], str) or not value["$ref"]):
        raise ValueError("A typed reference requires a nonempty identity.")
    return deepcopy(value)


def _list(items, item_type=None):
    if not isinstance(items, list):
        raise ValueError("A collection requires an ordered list.")
    types = {_kind(item) for item in items}
    if item_type is not None and types - {item_type}:
        raise ValueError("List values disagree with their declared type.")
    return {"type": "list", "item_type": item_type or (next(iter(types)) if len(types) == 1 else "mixed"),
            "items": [_json_field(item) if _kind(item) in {"list", "object"} else _atom(item) for item in items]}


def _table(rows, columns):
    if not columns or len(set(columns)) != len(columns):
        raise ValueError("A table requires distinct captured or declared columns.")
    if not isinstance(rows, list) or any(not isinstance(row, dict) or set(row) != set(columns) for row in rows):
        raise ValueError("Table row fields must agree with the captured columns.")
    return {"type": "table", "columns": list(columns),
            "rows": [{name: _atom(row[name]) for name in columns} for row in rows]}


def _json_field(value):
    kind = _kind(value)
    if kind == "list":
        return _list(value)
    if kind == "object":
        return {"type": "object", "fields": {name: _json_field(item) for name, item in value.items()}}
    return {"type": kind, "value": _atom(value)}


def _section(name, section, metadata):
    kind = section["_type"]
    if metadata["type"] != kind or section["_name"] != name:
        raise ValueError("The section and its interpretation metadata disagree.")
    if kind in {"string", "boolean", "reference"}:
        result = _json_field(section["_text" if kind == "string" else "_value"])
        if result["type"] != kind:
            raise ValueError("A section value disagrees with its declared type.")
    elif kind in ITEM_TYPES:
        result = _list(section["_items"], ITEM_TYPES[kind])
    elif kind == "records":
        result = _table(section["_rows"], metadata["columns"])
    elif kind == "object":
        result = {"type": "object", "fields": {
            key: _section(key, child, metadata["fields"][key])
            for key, child in section["_sections"].items()}}
        if "_text" in section:
            result["text"] = section["_text"]
        if "_items" in section:
            result["collection"] = _list(section["_items"], ITEM_TYPES[metadata["content_type"]])
        if "_rows" in section:
            if "_items" in section or metadata["content_type"] != "records":
                raise ValueError("An object can contain one declared collection.")
            result["collection"] = _table(section["_rows"], metadata["columns"])
    else:
        raise ValueError("The section has an unsupported content type.")
    if section["_heading"] != name:
        result["label"] = section["_heading"]
    return result


def project_content(node: dict, context: dict) -> dict:
    """Preserve full node content; callers supply bounded context for Aspects."""
    if node["node_kind"] == "aspect":
        fields = context[node["id"]]
        return {name: _section(name, section, fields[name]) for name, section in node["content"].items()}
    return {name: _json_field(value) for name, value in node["content"].items()}
