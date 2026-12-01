"""Project validated lexical matches without reading or interpreting corpus text."""


def project_search_record(record: dict) -> dict:
    """Return the compact match family; the common MCP projector owns its envelope."""
    return {
        "category": "match",
        "identity": record["identity"],
        "facet_id": record["facet_id"],
        "label": record["label"],
        "node_kind": record["node_kind"],
        "perspectives": list(record["perspectives"]),
        "field": record["field"],
        **({"content_field": record["content_field"]} if record["field"] == "content" else {}),
        "excerpt": record["excerpt"],
        "excerpt_offset": record["excerpt_offset"],
        "excerpt_complete": record["excerpt_complete"],
        "citation": {key: record["location"][key] for key in ("repository", "path")},
    }
