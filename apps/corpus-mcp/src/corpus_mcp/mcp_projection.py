"""Allowlisted MCP response construction over a bounded core query result.

The adapter owns these field selections. It never looks up graph identities or
reads sources; converters receive the page's records and endpoint dictionary.
"""

from copy import deepcopy

from continuous_assurance.contract_validation.schemas import schema_validator
from continuous_assurance.graph_access.context_validation import validate_context_page
from continuous_assurance.graph_access.presentation import node_summary
from continuous_assurance.graph_access.result_graph import validate_graph_page
from continuous_assurance.graph_access.file_evidence_query import validate_file_evidence
from .mcp_knowledge import project_content
from .registry_presentation import project_registry_record
from .search_presentation import project_search_record


ENVELOPE_FIELDS = ("snapshot_id", "operation", "perspectives", "unavailable_perspectives",
                   "complete", "truncated", "limit_reasons", "has_more", "next_cursor",
                   "offset", "returned_count", "total_records", "search_fields", "total_facets", "connection_scope",
                   "report_scope", "denominators", "measurement_complete", "source_files")
SELECTION_FIELDS = ("repository", "system", "area", "perspective", "facet", "aspect",
                    "facet_kind", "aspect_kind", "node_kind")
DIAGNOSTIC_FIELDS = ("code", "message", "severity", "owner", "subject", "pointer")
NODE_FIELDS = ("id", "node_kind", "owner", "facet_kind", "aspect_kind")
CONNECTION_FIELDS = {
    "relationship-claim": ("claim", ("id", "source", "target", "predicate", "context", "conditions", "evidence")),
    "structural": ("edge", ("source", "target", "predicate", "accepts")),
    "content-reference": ("reference", ("source", "target", "pointer")),
}
REPORT_FIELDS = {
    "kind-count": ("kind_category", "kind", "count"),
    "connection-count": ("connection_category", "predicate", "occurrences", "distinct_aspect_pairs",
                         "distinct_facet_pairs", "non_aspect_occurrences", "non_facet_occurrences"),
    "unconnected-facet": ("facet_id", "matching_connections"),
}


def _pick(value, fields):
    return {name: deepcopy(value[name]) for name in fields if name in value}


def _citation(location):
    return {name: location[name] for name in ("repository", "path")}


def project_diagnostic(value):
    result = _pick(value, DIAGNOSTIC_FIELDS)
    if "location" in value:
        result["citation"] = _citation(value["location"])
    return result


RECOVERY = {
    "invalid-query": ("revise-query", "Correct the named argument using the tool input schema; retry without a cursor if the query changes."),
    "invalid-selection": ("discover-identity", "Use registry for kind and definition IDs, or select for corpus identities, then correct the selection or focus."),
    "identity-not-found": ("discover-identity", "Discover an identity in this snapshot with select, search, or registry before retrying."),
    "scope-unavailable": ("inspect-availability", "Inspect corpus_snapshot and corpus_status diagnostics; choose an available scope or ask the operator to resolve preparation or ambiguous definitions."),
    "content-unavailable": ("read-captured-source", "Use read_facet/read_aspect, captured content, or focused registry context where available; arbitrary live file paths are not supported."),
    "snapshot-mismatch": ("restart-investigation", "Open the intended project with open_workspace and restart with its returned snapshot_id. Keep results from different snapshots separate."),
    "invalid-cursor": ("revise-query", "Restore the original arguments and returned cursor, or restart without cursor; continuation never extends computation bounds."),
    "invalid-snapshot": ("contact-operator", "Ask the server operator to inspect the retained snapshot and server diagnostics."),
    "query-failed": ("contact-operator", "Ask the server operator to inspect the server log before retrying."),
    "response-too-large": ("revise-query", "Narrow the selected identities or raise max_response_bytes, then retry without a cursor; context values are never shortened."),
}


def project_graph_error(error, *, prefix="/request", identity_parameter=None):
    """Add MCP recovery without changing the shared error or its diagnostics."""
    code, message = error.code, str(error)
    if code in {"query-failed", "invalid-snapshot"}:
        message = "The server could not provide a valid captured result; contact the operator."
    action, repair = RECOVERY[code]
    argument = error.argument or {"snapshot-mismatch": "/snapshot_id", "invalid-cursor": "/cursor"}.get(code)
    if identity_parameter is not None:
        # Reading tools synthesize operation and selection internally. Only
        # expose addresses that their callers can supply and repair.
        argument = {"/identity": "/" + identity_parameter,
                    "/snapshot_id": "/snapshot_id", "/cursor": "/cursor"}.get(argument)
    result = {"code": code, "message": message, "diagnostics": [project_diagnostic(d) for d in error.diagnostics],
              "recovery": {"action": action, "message": repair}}
    if argument:
        result["argument"] = prefix + argument
    return {"error": result}


def _node(value, context):
    result = {"category": "node", **_pick(value, NODE_FIELDS),
              "label": value["label"] if "label" in value else node_summary(value)["label"]}
    if "content" in value:
        result["content"] = project_content(value, context)
        if value["node_kind"] == "aspect":
            result["evidence"] = deepcopy(value["evidence"])
    return result


def _record(record, context):
    category = record["category"]
    if category == "node":
        return _node(record["node"], context)
    if category == "registry":
        return project_registry_record(record)
    if category == "match":
        return project_search_record(record)
    if category == "file-evidence":
        support = record["support"]
        value = support["edge"] if support["category"] == "structural" else support["claim"]
        return {"category": category, **_pick(record, (
            "source_file", "locator", "revision_status", "consumer_kind", "consumer_id", "evidence_index", "evidence_pointer")),
            "source_reference": _node(record["source_reference"], context),
            "source_reference_citation": _citation(record["source_reference"]["location"]),
            "support": _record(support, context),
            "support_citation": _citation(value["origin"] if support["category"] == "structural" else value["location"])}
    if category in REPORT_FIELDS:
        return {"category": category, **_pick(record, REPORT_FIELDS[category])}
    if category in CONNECTION_FIELDS:
        wrapper, fields = CONNECTION_FIELDS[category]
        value = record[wrapper]
        result = {"category": category, **_pick(value, fields)}
        if category == "content-reference":
            result["context"] = record["context"]
        return result
    if category in {"path", "derived"}:
        nested = "connections" if category == "path" else "supports"
        fields = ("nodes", "directions") if category == "path" else (
            "derivation", "source", "target", "connection_category", "predicate", "count", "support_offset", "total_supports")
        return {"category": category, **_pick(record, fields),
                nested: [_record(item, context) for item in record[nested]]}
    if category in {"content", "markdown", "provenance"}:
        fields = {"content": ("identity", "encoding", "bytes", "offset", "total_bytes", "roles"),
                  "markdown": ("identity", "text", "offset", "total_characters"),
                  "provenance": ("identity", "evidence")}[category]
        result = {"category": category, **_pick(record, fields)}
        if category == "provenance":
            result["citation"] = _citation(record["location"])
        return result
    raise ValueError("Unsupported core result category.")


def project_graph_result(payload: dict, knowledge_context: dict) -> dict:
    """Construct a detached response with no additional query or source access."""
    result = {**_pick(payload, ENVELOPE_FIELDS), "selection": _pick(payload["selection"], SELECTION_FIELDS),
            "records": [_record(record, knowledge_context) for record in payload["records"]],
            "diagnostics": [project_diagnostic(d) for d in payload["diagnostics"]]}
    if payload["operation"] != "context":
        result["nodes"] = _endpoints(payload["nodes"])
        return result
    nodes = {}
    for identity, node in payload["nodes"].items():
        if node["id"] != identity:
            raise ValueError("A context dictionary key must match its node identity.")
        value = _node(node, knowledge_context)
        del value["category"], value["id"]
        if node["node_kind"] == "aspect":
            owner = payload["nodes"][node["owner"]]
            value["owner_label"] = owner["label"] if "label" in owner else node_summary(owner)["label"]
        nodes[identity] = value
    result.update(nodes=nodes, requested_identities=deepcopy(payload["requested_identities"]),
        predicates={identity: project_registry_record({"category": "registry", "definition": value})
                    for identity, value in payload["predicates"].items()},
        evidence={identity: _node(value, knowledge_context) for identity, value in payload["evidence"].items()})
    if "provenance" in payload:
        result["provenance"] = {identity: _citation(value) for identity, value in payload["provenance"].items()}
    return result


def _endpoints(nodes):
    result = {}
    for identity, node in nodes.items():
        if node["id"] != identity:
            raise ValueError("A dictionary key must match its node identity.")
        value = _pick(node, ("label", "node_kind", "owner", "facet_kind", "aspect_kind"))
        if node["node_kind"] == "aspect":
            value["owner_label"] = nodes[node["owner"]]["label"]
        result[identity] = value
    return result


def validate_graph_result(payload, *, tooling_root):
    """Fail fast on schema and graph invariants; conversion checks table agreement."""
    validator = schema_validator(tooling_root, "mcp-graph-result", definition="success")
    # Validate the original records so focused registry text pages retain their
    # pagination shape. The success schema also requires authored registry meaning.
    if next(validator.iter_errors(payload), None) is not None:
        raise ValueError("The projected result violates the MCP response contract.")
    if payload["operation"] == "context":
        validate_context_page(payload, connection=lambda record: record, predicate_category="registry_category")
        knowledge_records = (*payload["nodes"].values(), *payload["evidence"].values())
    else:
        validate_graph_page(payload["records"], payload["nodes"], connection=lambda record: record)
        knowledge_records = [record for record in payload["records"] if record["category"] == "node"]
        if payload["operation"] == "file-evidence":
            validate_file_evidence(payload["records"], payload["source_files"], connection=lambda record: record,
                reference=lambda node: (node["id"], {key: node["content"][key]["value"]
                                                    for key in ("source", "repository", "path")}))
            knowledge_records.extend(record["source_reference"] for record in payload["records"])
    knowledge = schema_validator(tooling_root, "mcp-knowledge")
    for record in knowledge_records:
        if "content" in record:
            if next(knowledge.iter_errors(record["content"]), None) is not None:
                raise ValueError("The projected content violates the MCP knowledge contract.")
