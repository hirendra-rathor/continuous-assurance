"""Discover available corpus nodes in captured text, retaining compact matches."""

from .lexical import first_match, normalize_phrase
from .models import GraphAccessError
from .presentation import node_summary
from .selection import selected_nodes


def validate_search_fields(query, definitions):
    """Resolve named fields against declarations, including kinds with no instances."""
    for position, selector in enumerate(query.search_fields or ()):
        if isinstance(selector, dict):
            kind = query.selection.aspect_kind
            fields = definitions.get(kind)
            if fields is None:
                raise GraphAccessError("invalid-snapshot", f"Retained field definitions are missing for Aspect Kind {kind}.")
            names = {field["name"] for field in fields}
            if selector["content_field"] not in names:
                raise GraphAccessError("invalid-selection",
                    "Select a declared top-level field from the aspect-kind registry field_types inventory (fields in MCP).",
                    argument=f"/search_fields/{position}/content_field")


def field_extent(content, node, field, content_field=None):
    if field == "content":
        return content.field_extent(node["id"], content_field)
    if field == "markdown":
        return content.markdown_extent(node["id"])
    value = node.get("content", {}).get("title") if field == "title" else node.get("heading", {}).get("text")
    return (value, 0, len(value)) if isinstance(value, str) else ("", 0, 0)


def search(index, content, query, selection, work):
    phrase = normalize_phrase(query.text)
    records = []
    for identity in selected_nodes(index, selection, work):
        node = index.nodes[identity]
        for selector in query.search_fields if query.search_fields is not None else ("title", "heading", "markdown"):
            field = "content" if isinstance(selector, dict) else selector
            content_field = selector["content_field"] if field == "content" else None
            if field == "markdown" and identity not in content.content_locations:
                continue
            extent = field_extent(content, node, field, content_field)
            offset = first_match(*extent, phrase, work)
            if offset is not None:
                record = {"category": "match", "identity": identity, "field": field, "offset": offset}
                if content_field is not None:
                    record["content_field"] = content_field
                records.append(record)
                break
            if work.reasons:
                return records
    return records


def match_record(record, index, content, selection, excerpt_limit):
    """Materialize only a returned page; cached descriptors contain no excerpts."""
    identity, field, offset = record["identity"], record["field"], record["offset"]
    node = index.nodes[identity]
    text, start, end = field_extent(content, node, field, record.get("content_field"))
    stop = min(start + offset + excerpt_limit, end)
    location = (content.field_locations[(identity, record["content_field"])] if field == "content" else
                content.content_locations[identity] if field == "markdown" else node["location"])
    return {"category": "match", "identity": identity, "label": node_summary(node)["label"],
            "facet_id": index.facet(identity), "excerpt_offset": offset,
            "node_kind": node["node_kind"], "perspectives": list(index.matching_perspectives(identity, selection)),
            "location": location,
            **({"content_field": record["content_field"]} if field == "content" else {}),
            "field": field, "excerpt": text[start + offset:stop],
            "excerpt_complete": offset == 0 and stop == end}
