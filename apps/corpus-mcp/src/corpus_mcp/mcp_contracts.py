"""Publish MCP tool schemas without expanding unrelated implementation contracts.

Graph contracts are already compact. Other outputs reuse only the referenced
status, snapshot, or reading definitions; references become local to tools/list.
Prepared schemas are fixed for the server process, like other tooling resources.
"""

from copy import deepcopy
from functools import lru_cache
from urllib.parse import urljoin

from jsonschema import Draft202012Validator

from continuous_assurance.contract_validation.schemas import schema_validator
from continuous_assurance.contract_validation.schema_uris import local_schema_resolver, schema_id
from continuous_assurance.contract_validation.schema_references import ARRAY_SCHEMA_KEYWORDS, MAPPING_SCHEMA_KEYWORDS, SINGLE_SCHEMA_KEYWORDS


OUTPUTS = {
    "open_workspace": ("mcp-workspace", "open"),
    "close_workspace": ("mcp-workspace", "close"),
    "corpus_status": ("workspace-service-status", None),
    "corpus_snapshot": ("snapshot-description", None),
    "read_facet": ("graph-result", "markdownReadResult"),
    "read_aspect": ("graph-result", "markdownReadResult"),
}


def portable_schema(schema):
    """Rewrite false schemas and type arrays in Draft 2020-12 schema positions.

    Instance annotations and property names are data, including literal booleans
    and keys named type. Preserve boolean additionalProperties,
    unevaluatedProperties, additionalItems and unevaluatedItems policies;
    rewrite false under other schema keywords, including items and prefixItems.
    This is not a general repair for unconstrained schemas or older dialects.
    """
    if schema is False:
        return {"not": {}}
    if not isinstance(schema, dict):
        return deepcopy(schema)
    result = {}
    for key, value in schema.items():
        if key in SINGLE_SCHEMA_KEYWORDS:
            if isinstance(value, bool) and key in {
                "additionalProperties", "unevaluatedProperties", "additionalItems", "unevaluatedItems"
            }:
                result[key] = value
            else:
                result[key] = portable_schema(value)
        elif key in MAPPING_SCHEMA_KEYWORDS:
            result[key] = {name: portable_schema(child) for name, child in value.items()}
        elif key in ARRAY_SCHEMA_KEYWORDS:
            result[key] = [portable_schema(child) for child in value]
        else:
            result[key] = deepcopy(value)
    if isinstance(result.get("type"), list):
        alternatives = {"anyOf": [{"type": kind} for kind in result.pop("type")]}
        if "anyOf" in result:
            # The type restriction and an existing union must both hold.
            result.setdefault("allOf", []).append(alternatives)
        else:
            result.update(alternatives)
    return result


def _uri(name, definition=None):
    uri = schema_id(name)
    return uri if definition is None else uri + "#/$defs/" + definition


def _local_result_schema(root, name, definition):
    """Copy reachable schema fragments once; never include an entire dependency."""
    resolver = local_schema_resolver(root)
    definitions, references = {}, {}

    def reference(uri):
        if uri not in references:
            key = f"definition{len(references)}"
            references[uri] = key
            resolved = resolver.resolver().lookup(uri)
            definitions[key] = copy_schema(resolved.contents, uri.split("#", 1)[0])
        return {"$ref": "#/$defs/" + references[uri]}

    def copy_schema(value, base):
        if not isinstance(value, dict):
            return deepcopy(value)
        base = urljoin(base, value.get("$id", ""))
        result = {}
        for key, item in value.items():
            if key in {"$id", "$schema", "$defs", "$ref", "examples"}:
                continue
            if key in SINGLE_SCHEMA_KEYWORDS:
                result[key] = copy_schema(item, base)
            elif key in MAPPING_SCHEMA_KEYWORDS:
                result[key] = {name: copy_schema(schema, base) for name, schema in item.items()}
            elif key in ARRAY_SCHEMA_KEYWORDS:
                result[key] = [copy_schema(schema, base) for schema in item]
            else:
                # Property names and instance values are data, even when they
                # use spellings such as $ref, $id, or examples.
                result[key] = deepcopy(item)
        if "$ref" in value:
            result.update(reference(urljoin(base, value["$ref"])))
        return result

    success = reference(_uri(name, definition))
    failure = reference(_uri("mcp-graph-result", "failure"))
    return {"$schema": Draft202012Validator.META_SCHEMA["$id"], "type": "object",
            "oneOf": [success, failure], "$defs": definitions}


@lru_cache(maxsize=32)
def output_validator(root, tool):
    if tool == "graph_query":
        schema = schema_validator(root, "mcp-graph-result").schema
    else:
        name, definition = OUTPUTS[tool]
        # Check the owning resources before exporting their reachable fragments.
        schema_validator(root, name, definition=definition)
        schema = _local_result_schema(root, name, definition)
    schema = portable_schema(schema)
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


@lru_cache(maxsize=32)
def _graph_input_validator(root):
    return Draft202012Validator(portable_schema(schema_validator(root, "mcp-graph-query").schema))


def input_validator(root, tool):
    if tool.name == "graph_query":
        return _graph_input_validator(root)
    # Signatures own the remaining small argument sets. Reject ignored extras
    # before SDK conversion, using the same schema shown to clients.
    return Draft202012Validator({**portable_schema(tool.input_schema), "additionalProperties": False})


def described_tools(root, tools):
    return [tool.model_copy(update={"input_schema": deepcopy(input_validator(root, tool).schema),
        "output_schema": deepcopy(output_validator(root, tool.name).schema)}) for tool in tools]
