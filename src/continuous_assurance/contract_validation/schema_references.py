"""Resolve references in JSON Schema keywords while ignoring instance annotations."""

from collections.abc import Iterator
from typing import Any
from urllib.parse import urljoin


SINGLE_SCHEMA_KEYWORDS = frozenset(
    {
        "additionalItems",
        "additionalProperties",
        "contains",
        "contentSchema",
        "else",
        "if",
        "items",
        "not",
        "propertyNames",
        "then",
        "unevaluatedItems",
        "unevaluatedProperties",
    }
)
MAPPING_SCHEMA_KEYWORDS = frozenset(
    {"$defs", "definitions", "dependentSchemas", "patternProperties", "properties"}
)
ARRAY_SCHEMA_KEYWORDS = frozenset({"allOf", "anyOf", "oneOf", "prefixItems"})


def iter_schema_refs(
    schema: Any,
    base_uri: str,
    path: tuple[str | int, ...] = (),
) -> Iterator[tuple[tuple[str | int, ...], str, str]]:
    """Yield references from schema-valued keywords, excluding instance annotations."""

    if not isinstance(schema, dict):
        return

    current_base = base_uri
    nested_id = schema.get("$id")
    if isinstance(nested_id, str):
        current_base = urljoin(base_uri, nested_id)

    ref = schema.get("$ref")
    if isinstance(ref, str):
        yield (*path, "$ref"), ref, current_base

    for keyword in SINGLE_SCHEMA_KEYWORDS:
        child = schema.get(keyword)
        if isinstance(child, (dict, bool)):
            yield from iter_schema_refs(child, current_base, (*path, keyword))
        elif keyword == "items" and isinstance(child, list):
            for index, item in enumerate(child):
                yield from iter_schema_refs(
                    item,
                    current_base,
                    (*path, keyword, index),
                )

    for keyword in MAPPING_SCHEMA_KEYWORDS:
        children = schema.get(keyword)
        if not isinstance(children, dict):
            continue
        for name, child in children.items():
            yield from iter_schema_refs(
                child,
                current_base,
                (*path, keyword, name),
            )

    for keyword in ARRAY_SCHEMA_KEYWORDS:
        children = schema.get(keyword)
        if not isinstance(children, list):
            continue
        for index, child in enumerate(children):
            yield from iter_schema_refs(
                child,
                current_base,
                (*path, keyword, index),
            )
