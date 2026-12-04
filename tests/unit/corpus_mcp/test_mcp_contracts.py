"""MCP exchange contracts preserve client choices and knowledge shapes.

These schema tests use synthetic examples, without corpus compilation or live
services. They also check the boundary with existing adapter defaults; runtime
adoption and semantic projection fidelity belong to the implementing suites.
"""

from copy import deepcopy
from dataclasses import fields
import base64

import pytest

from continuous_assurance.contract_validation.schemas import schema_validator, validate_payload
from continuous_assurance.graph_access import GraphAccessError, GraphQuery
from corpus_mcp.queries import decode_query
from corpus_mcp.mcp_projection import validate_graph_result
from tools.schema_uris import local_schema_resolver
from tools.validate_schemas import iter_schema_refs
from continuous_assurance.yaml_loader import load_trusted_yaml


pytestmark = pytest.mark.contract


SCHEMAS = ("mcp-graph-query", "mcp-graph-result", "mcp-knowledge", "workspace-service-status")
SNAPSHOT = "00000000-0000-4000-8000-000000000000"


@pytest.fixture(scope="module")
def examples():
    from pathlib import Path

    root = Path(__file__).resolve().parents[3]
    return load_trusted_yaml(root / "contracts/continuous-assurance/examples/mcp-exchanges.yaml")


def request(operation="select", **options):
    return {"request": {"snapshot_id": SNAPSHOT, "operation": operation, **options}}


@pytest.mark.parametrize("name", SCHEMAS)
def test_target_schemas_resolve_all_references(repository, name):
    validator = schema_validator(repository, name)
    resolver = local_schema_resolver(repository)
    for _, reference, base in iter_schema_refs(validator.schema, validator.schema["$id"]):
        resolver.resolver(base_uri=base).lookup(reference)


def test_all_documented_calls_conform_at_their_declared_boundary(repository, examples):
    for name, case in examples["graph_calls"].items():
        errors = validate_payload(repository, "mcp-graph-query", case["arguments"])
        assert (not errors) == case.get("request_valid", True), (name, errors)
        assert not validate_payload(repository, "mcp-graph-result", case["result"]), name
        result = case["result"]
        for record in (*result.get("records", []), *result.get("nodes", {}).values(),
                       *result.get("evidence", {}).values()):
            if "content" in record:
                assert not validate_payload(repository, "mcp-knowledge", record["content"]), name
        if result.get("operation") in {"context", "file-evidence"}:
            validate_graph_result(result, tooling_root=repository)
    assert not validate_payload(repository, "workspace-service-status", examples["snapshot_context"], definition="workspaceContext")


def test_documented_perspectives_use_model_local_ids(repository, examples):
    for name, case in examples["graph_calls"].items():
        result = case["result"]
        ids = {key for key, node in result.get("nodes", {}).items()
               if node["node_kind"] == "perspective"}
        ids.update(result.get("perspectives", []))
        ids.update(result.get("unavailable_perspectives", []))
        for identity in ids:
            errors = validate_payload(repository, "corpus-common", identity, definition="perspectiveId")
            assert not errors, (name, identity, errors)


@pytest.mark.parametrize("value,valid", [
    ("text", True), (False, True), (1.5, True), (None, True),
    ({"$ref": "new:identity"}, True), ([], False), ({}, False),
    ({"$ref": ""}, False), ({"$ref": 1}, False), ({"$ref": "new:identity", "extra": 1}, False),
])
def test_advertised_knowledge_values_accept_only_scalars_and_references(repository, value, valid):
    assert (not validate_payload(repository, "mcp-graph-result", {"type": "reference", "value": value},
                                 definition="knowledgeField")) is valid
    assert (not validate_payload(repository, "mcp-knowledge", value, definition="atom")) is valid
    reference_valid = valid and isinstance(value, dict)
    assert (not validate_payload(repository, "mcp-graph-result", value,
                                 definition="knowledgeReference")) is reference_valid
    assert (not validate_payload(repository, "mcp-knowledge", value, definition="reference")) is reference_valid


def test_client_defaults_match_current_adapter_without_becoming_required(repository):
    schema = schema_validator(repository, "mcp-graph-query").schema["$defs"]["query"]
    assert schema["required"] == ["snapshot_id", "operation"]
    arguments = request()
    query = decode_query(arguments["request"])
    assert query == GraphQuery(SNAPSHOT, "select")
    payload = query.to_payload()
    for field in fields(GraphQuery):
        definition = schema["properties"].get(field.name, {})
        if "default" in definition and field.name != "detail":
            assert definition["default"] == payload[field.name], field.name
    assert "excerpt_limit" not in payload
    assert "default" not in schema["properties"]["excerpt_limit"]
    search_rule = next(rule for rule in schema["allOf"]
                       if rule["if"].get("properties", {}).get("operation") == {"const": "search"})
    search = decode_query(request("search", text="admission")["request"])
    assert search.to_payload()["excerpt_limit"] == search_rule["then"]["properties"]["excerpt_limit"]["default"]
    # Summary is the meaning of omitted detail, not a default to inject into
    # operations such as lookup that reject an explicit detail argument.
    assert "default" not in schema["properties"]["detail"]
    detail_rule = next(rule for rule in schema["allOf"]
                       if rule["if"].get("properties", {}).get("operation") == {"enum": ["select", "containment", "registry"]})
    assert detail_rule["then"]["properties"]["detail"]["default"] == "summary"
    for operation in ("select", "containment", "registry"):
        options = {"identity": "demo:facet"} if operation == "containment" else {}
        assert not validate_payload(repository, "mcp-graph-query", request(operation, detail="summary", **options))
    assert not validate_payload(repository, "mcp-graph-query", request("lookup", identity="demo:facet"))
    assert validate_payload(repository, "mcp-graph-query", request("lookup", identity="demo:facet", detail="summary"))
    assert query.detail is None
    assert not validate_payload(repository, "mcp-graph-query", {"request": payload})
    assert not validate_payload(repository, "graph-query", payload)


def test_context_and_ordinary_filter_defaults_match_their_applicable_contracts(repository):
    schema = schema_validator(repository, "mcp-graph-query").schema["$defs"]["query"]
    rule = next(rule for rule in schema["allOf"]
                if rule["if"].get("properties", {}).get("operation") == {"const": "context"})
    ordinary = GraphQuery(SNAPSHOT, "select").to_payload()
    context = GraphQuery(SNAPSHOT, "context", identities=("example:aspect",)).to_payload()
    for name in ("direction", "categories", "predicates"):
        assert rule["else"]["else"]["properties"][name]["default"] == ordinary[name], name
    assert rule["else"]["if"]["properties"]["operation"] == {"const": "file-evidence"}
    for name in ("include_provenance", "max_response_bytes"):
        assert rule["then"]["properties"][name]["default"] == context[name], name
    # The schema cannot infer the selected kind from an opaque identity. It
    # must preserve omission until the server distinguishes Aspects and claims.
    for name in ("direction", "categories", "predicates"):
        assert "default" not in schema["properties"][name]
        assert "default" not in rule["then"]["properties"].get(name, {})
        assert name not in context


def test_mcp_query_uses_shared_fields_except_file_source(repository):
    schema = schema_validator(repository, "mcp-graph-query").schema["$defs"]["query"]
    current = {field.name for field in fields(GraphQuery)} | {"schema"}
    assert set(schema["properties"]) == current - {"source"}


def test_file_locator_constraints_match_the_shared_authority(repository):
    common = schema_validator(repository, "corpus-common").schema["$defs"]
    for name in ("mcp-graph-query", "mcp-graph-result"):
        fields = schema_validator(repository, name).schema["$defs"]["sourceFile"]["properties"]
        assert fields["path"]["pattern"] == common["relativePath"]["pattern"]
        assert fields["revision"]["pattern"] == common["repositoryRevision"]["pattern"]


@pytest.mark.parametrize("options,valid", [
    ({"source_files": [{"repository": "repo:source", "path": "src/Current ü.py"}]}, True),
    ({"source_files": [{"repository": "repo:source", "path": "removed.py", "revision": "a" * 64}]}, True),
    ({}, False), ({"source_files": []}, False), ({"source_files": None}, False),
    ({"source_files": [{"repository": "repo:source", "path": "../escape"}]}, False),
    ({"source_files": [{"repository": "repo:source", "path": "x", "revision": None}]}, False),
    ({"source_files": [{"repository": "repo:source", "path": "x", "revision": "main"}]}, False),
    ({"source_files": [{"repository": "repo:source", "path": "x"}], "direction": "outgoing"}, False),
    ({"source_files": [{"repository": "repo:source", "path": "x"}], "identity": "perspective:p"}, False),
])
def test_file_evidence_advertises_only_supported_argument_combinations(repository, options, valid):
    assert (not validate_payload(repository, "mcp-graph-query", request("file-evidence", **options))) is valid


@pytest.mark.parametrize("options,valid", [
    ({"report_kind": "kinds"}, True),
    ({"report_kind": "connections", "identity": "perspective:p", "target_perspective": "perspective:q"}, True),
    ({"report_kind": "unconnected-facets", "selection": {"perspective": "perspective:p"}}, True),
    ({}, False),
    ({"report_kind": "unknown"}, False),
    ({"report_kind": "kinds", "identity": "perspective:p"}, False),
    ({"report_kind": "kinds", "source_perspective": "perspective:p"}, False),
    ({"report_kind": "kinds", "predicates": ["depends-on"]}, False),
])
def test_report_combinations_agree_between_client_and_core_schemas(repository, options, valid):
    arguments = request("report", **options)
    assert (not validate_payload(repository, "mcp-graph-query", arguments)) is valid
    assert (not validate_payload(repository, "graph-query", decode_query(arguments["request"]).to_payload())) is valid


@pytest.mark.parametrize("operation,options,valid", [
    ("search", {"text": "queued batch"}, True),
    ("search", {"text": "term", "search_fields": ["markdown", "heading"]}, True),
    ("search", {"text": "term", "search_fields": [{"content_field": "failures"}], "selection": {"aspect_kind": "area:unit:rules"}}, True),
    ("search", {"text": "term", "search_fields": [{"content_field": "failures"}]}, False),
    ("search", {"text": "term", "search_fields": [{"content_field": "failures"}], "selection": {}}, False),
    ("select", {"search_fields": ["title"]}, False),
    ("search", {"text": "queued batch", "excerpt_limit": 1, "predicates": []}, True),
    ("select", {}, True),
    ("search", {}, False),
    ("search", {"text": " "}, False),
    ("search", {"text": "term", "predicates": ["depends-on"]}, False),
    ("search", {"text": "term", "excerpt_limit": 2001}, False),
    ("select", {"text": "term"}, False),
    ("select", {"excerpt_limit": 400}, False),
])
def test_search_combinations_agree_between_client_and_core_schemas(repository, operation, options, valid):
    arguments = request(operation, **options)
    assert (not validate_payload(repository, "mcp-graph-query", arguments)) is valid
    normalized = decode_query(arguments["request"]).to_payload()
    assert (not validate_payload(repository, "graph-query", normalized)) is valid


@pytest.mark.parametrize("release", ["0.7.0", "99.0.0"])
def test_mcp_and_core_reject_software_selectors_as_unknown_fields(repository, release):
    arguments = request(tooling_version=release)
    errors = validate_payload(repository, "mcp-graph-query", arguments)
    assert errors and all(error["code"] == "corpus.schema-invalid" for error in errors)
    assert any("tooling_version" in error["message"] for error in errors)
    with pytest.raises(GraphAccessError) as rejected:
        decode_query(arguments["request"])
    assert rejected.value.code == "invalid-query"
    payload = {**GraphQuery(SNAPSHOT, "select").to_payload(), "tooling_version": release}
    assert validate_payload(repository, "graph-query", payload)


@pytest.mark.parametrize("operation,options", [
    ("registry", {}),
    ("registry", {"selection": {"area": "area:new"}}),
    ("registry", {"registry_category": "node-kind", "registry_id": "new-kind"}),
    ("registry", {"registry_category": "predicate", "registry_id": "new:predicate", "detail": "full"}),
    ("select", {"detail": "full", "selection": {"facet_kind": "new:facet"}}),
    ("lookup", {"selection": {"aspect": "new:aspect"}}),
    ("containment", {"identity": "new:facet", "direction": "both"}),
    ("connections", {"identity": "new:node", "predicates": ["new:predicate"]}),
    ("dependencies", {"identity": "new:perspective", "categories": ["structural"], "predicates": ["depends-on"]}),
    ("paths", {"identity": "new:start", "target": "new:end"}),
    ("summaries", {"identity": "new:facet", "support_limit": 1}),
    ("content", {"identity": "new:node"}),
    ("content", {"selection": {"facet": "new:facet"}}),
    ("markdown", {"identity": "new:aspect", "markdown_limit": 1}),
    ("provenance", {"identity": "new:claim"}),
    ("search", {"text": "queued batch", "excerpt_limit": 1, "selection": {"repository": "repo:new"}}),
])
def test_operation_inputs_and_open_vocabulary(repository, operation, options):
    assert not validate_payload(repository, "mcp-graph-query", request(operation, **options))


@pytest.mark.parametrize("arguments", [
    {}, {"request": {}}, {"request": {"snapshot_id": SNAPSHOT}},
    request(operation="unknown"), request(extra=True), request(selection={"extra": "unknown"}),
    request(limit=0), request(limit=201), request(max_work=50001),
    request(max_depth=9), request(content_limit=1048577), request(markdown_limit=1000001),
    request(support_limit=2001), request(limit=True), request(cursor=""),
    request(identity="new:node"), request(target="new:node"), request(detail="verbose"),
    request("lookup"), request("lookup", selection={"node_kind": "facet"}),
    request("lookup", identity="new:node", detail="full"),
    request("paths", identity="new:node"), request("markdown", selection={"facet": "new:facet"}),
    request("content", source={"repository": "repo:new", "path": "file.md"}),
    request("document", identity="new:node"),
    request("content", source={"repository": "repo:new", "path": "file.md"}, selection={"perspective": "new:perspective"}),
    request("content", identity="new:node", source={"repository": "repo:new", "path": "file.md"}, selection={"perspective": "new:perspective"}),
    request("lookup", identity="new:node", source={"repository": "repo:new", "path": "file.md"}),
    request("dependencies", identity="new:perspective", categories=["relationship-claim"]),
    request("dependencies", identity="new:perspective", predicates=["new:predicate"]),
    request(categories=[]), request(categories=["structural", "structural"]),
    request("registry", identity="new:kind"), request("registry", selection={"system": "new:system"}),
    request("registry", registry_id="new:kind"), request("registry", detail="full"),
    request("registry", registry_category="invalid"), request("registry", predicates=["new:predicate"]),
    request(registry_category="predicate"), request(registry_id="new:kind"),
    request("search"), request("search", text=" "), request("search", text="x" * 513),
    request("search", text="term", excerpt_limit=2001), request("search", text="term", identity="new:node"),
    request("search", text="term", predicates=["new:predicate"]), request(text="term"), request(excerpt_limit=20),
])
def test_requests_reject_shape_focus_filter_and_bound_hazards(repository, arguments):
    errors = validate_payload(repository, "mcp-graph-query", arguments)
    assert errors
    assert {error["code"] for error in errors} == {"corpus.schema-invalid"}


@pytest.mark.parametrize("change", [
    {"complete": True, "truncated": True, "limit_reasons": ["max-work"]},
    {"complete": True, "unavailable_perspectives": ["new:unavailable"]},
    {"complete": True, "has_more": True, "next_cursor": "more"},
    {"has_more": True, "next_cursor": None}, {"next_cursor": "more"},
    {"truncated": True}, {"limit_reasons": ["max-depth"]},
    {"records": [{}]}, {"nodes": {"new:node": {}}},
    {"diagnostics": [{"code": "invalid", "message": "Bad", "span": {}}]},
])
def test_result_limits_and_record_families_are_explicit(repository, examples, change):
    result = {**examples["graph_calls"]["empty-discovery"]["result"], **change}
    assert validate_payload(repository, "mcp-graph-result", result)


@pytest.mark.parametrize("case_name,index,missing_field", [
    ("registry-discovery", 0, "concern"),
    ("structured-knowledge", 0, "node_kind"),
    ("connections", 0, "conditions"),
    ("connections", 1, "pointer"),
    ("perspective-dependencies", 0, "predicate"),
    ("provenance", 0, "evidence"),
    ("text-discovery", 0, "perspectives"),
    ("text-discovery", 0, "facet_id"),
    ("text-discovery", 0, "excerpt_offset"),
    ("text-discovery", 0, "citation"),
])
def test_record_families_require_their_material_fields(repository, examples, case_name, index, missing_field):
    result = deepcopy(examples["graph_calls"][case_name]["result"])
    del result["records"][index][missing_field]
    assert validate_payload(repository, "mcp-graph-result", result)


@pytest.mark.parametrize("path", [
    ("requested_identities",), ("predicates",), ("evidence",),
    ("nodes", "perspective:design:component/admission:rules", "content"),
    ("evidence", "example:evidence/source", "content"),
])
def test_context_example_requires_selection_and_full_support_fields(repository, examples, path):
    result = deepcopy(examples["graph_calls"]["focused-context"]["result"])
    value = result
    for field in path[:-1]:
        value = value[field]
    del value[path[-1]]
    assert validate_payload(repository, "mcp-graph-result", result)


@pytest.mark.parametrize("case_name", ["registry-discovery", "node-discovery", "connections",
    "captured-bytes", "captured-markdown", "focused-context"])
def test_ordinary_records_reject_generated_citations(repository, examples, case_name):
    result = deepcopy(examples["graph_calls"][case_name]["result"])
    result["records"][0]["citation"] = {"repository": "repo:corpus", "path": "facet.md"}
    assert validate_payload(repository, "mcp-graph-result", result)


@pytest.mark.parametrize("accepts,valid", [
    ("1.2.3", True), (">=1.2.3 <2.0.0", True),
    ("latest", False), ("^1.2.3", False), (">=1.2.3", False), ("1.2.3\n", False),
])
def test_dependency_release_constraints_match_the_core_grammar(repository, examples, accepts, valid):
    edge = {**examples["graph_calls"]["perspective-dependencies"]["result"]["records"][0], "accepts": accepts}
    edge.update(source="area:downstream", target="area:upstream")
    assert (not validate_payload(repository, "mcp-graph-result", edge, definition="connection")) == valid
    assert (not validate_payload(repository, "corpus-common", accepts, definition="versionRange")) == valid


def test_only_area_dependencies_carry_release_constraints(repository, examples):
    edge = deepcopy(examples["graph_calls"]["perspective-dependencies"]["result"]["records"][0])
    assert not validate_payload(repository, "mcp-graph-result", edge, definition="connection")
    edge["accepts"] = "1.2.3"
    assert validate_payload(repository, "mcp-graph-result", edge, definition="connection")
    edge.update(source="area:downstream", target="area:upstream")
    assert not validate_payload(repository, "mcp-graph-result", edge, definition="connection")
    del edge["accepts"]
    assert validate_payload(repository, "mcp-graph-result", edge, definition="connection")
    edge["accepts"] = "1.2.3"
    edge["predicate"] = "contains"
    assert validate_payload(repository, "mcp-graph-result", edge, definition="connection")
    del edge["accepts"]
    assert not validate_payload(repository, "mcp-graph-result", edge, definition="connection")
    # A new predicate remains discoverable vocabulary, without a schema edit.
    edge["predicate"] = "new:structural-predicate"
    assert not validate_payload(repository, "mcp-graph-result", edge, definition="connection")


@pytest.mark.parametrize("definition,kind", [
    ("node", "facet"), ("node", "aspect"), ("endpoint", "facet"), ("endpoint", "aspect"),
])
def test_node_and_endpoint_classification_preserves_ownership(repository, definition, kind):
    value = {"label": "Captured label", "node_kind": kind, "owner": "new:owner", f"{kind}_kind": "new:kind"}
    required = ["owner", f"{kind}_kind"]
    if definition == "node":
        value.update(category="node", id="new:identity")
    elif kind == "aspect":
        value["owner_label"] = "Owning Facet"
        required.append("owner_label")
    assert not validate_payload(repository, "mcp-graph-result", value, definition=definition)
    if definition == "endpoint" and kind == "facet":
        assert validate_payload(repository, "mcp-graph-result", {**value, "owner_label": "Perspective"}, definition=definition)
    for field in required:
        missing = {key: item for key, item in value.items() if key != field}
        assert validate_payload(repository, "mcp-graph-result", missing, definition=definition), field
    wrong_kind = {**value, "node_kind": "perspective"}
    assert validate_payload(repository, "mcp-graph-result", wrong_kind, definition=definition)
    incompatible = {**value, ("aspect_kind" if kind == "facet" else "facet_kind"): "new:other-kind"}
    assert validate_payload(repository, "mcp-graph-result", incompatible, definition=definition)
    generic = {**value, "node_kind": "new:node-kind"}
    del generic[f"{kind}_kind"]
    generic.pop("owner_label", None)
    assert not validate_payload(repository, "mcp-graph-result", generic, definition=definition)
    if definition == "endpoint":
        assert validate_payload(repository, "mcp-graph-result", {**generic, "owner_label": "Unverified owner"}, definition=definition)


def test_full_aspect_knowledge_preserves_evidence_without_requiring_it_for_navigation(repository, examples):
    aspect = deepcopy(examples["graph_calls"]["structured-knowledge"]["result"]["records"][0])
    del aspect["evidence"]
    assert validate_payload(repository, "mcp-graph-result", aspect, definition="node")
    aspect["evidence"] = []
    assert not validate_payload(repository, "mcp-graph-result", aspect, definition="node")
    del aspect["content"], aspect["evidence"]
    assert not validate_payload(repository, "mcp-graph-result", aspect, definition="node")
    facet = {**examples["graph_calls"]["node-discovery"]["result"]["records"][0], "evidence": []}
    assert validate_payload(repository, "mcp-graph-result", facet, definition="node")


@pytest.mark.parametrize("field", ["description", "concern", "boundary", "values", "fields"])
@pytest.mark.parametrize("text", ["", " \t\n"])
def test_registry_meaning_cannot_be_replaced_by_blank_text(repository, examples, field, text):
    record = deepcopy(examples["graph_calls"]["registry-discovery"]["result"]["records"][0])
    if field == "values":
        record.update(registry_category="value-set", values=["declared value"])
    elif field == "fields":
        record["fields"] = [{"name": "new-field", "type": "string", "description": "Declared meaning."}]
    else:
        record[field] = "Declared meaning."
    assert not validate_payload(repository, "mcp-graph-result", record, definition="registry")
    if field == "values":
        record["values"] = [text]
    elif field == "fields":
        record["fields"][0]["description"] = text
    else:
        record[field] = text
    assert validate_payload(repository, "mcp-graph-result", record, definition="registry")


def test_predicate_meaning_can_be_authored_for_each_pair_and_count_stays_optional(repository):
    record = {"category": "registry", "registry_category": "predicate", "id": "contains",
              "endpoint_pairs": [{"source": {"node_kind": "facet"}, "target": {"node_kind": "aspect"},
                                  "description": "The Facet owns this Aspect."}]}
    assert not validate_payload(repository, "mcp-graph-result", record, definition="registry")
    for hazard in ("missing-meaning", "blank-pair", "blank-count"):
        altered = deepcopy(record)
        if hazard == "missing-meaning": del altered["endpoint_pairs"][0]["description"]
        elif hazard == "blank-pair": altered["endpoint_pairs"][0]["description"] = "  "
        else: altered["outgoing_count"] = "  "
        assert validate_payload(repository, "mcp-graph-result", altered, definition="registry")
    record["outgoing_count"] = "Zero or more."
    assert not validate_payload(repository, "mcp-graph-result", record, definition="registry")


def test_claim_context_preserves_absence_and_reference_excerpt_empty_values(repository, examples):
    claim, reference = deepcopy(examples["graph_calls"]["connections"]["result"]["records"])
    del claim["context"]
    assert not validate_payload(repository, "mcp-graph-result", claim, definition="connection")
    for text in ("", " \t\n"):
        claim["context"] = text
        assert validate_payload(repository, "mcp-graph-result", claim, definition="connection")
    reference["context"] = ""
    assert not validate_payload(repository, "mcp-graph-result", reference, definition="connection")


@pytest.mark.parametrize("case_name,change", [
    ("rollup", {"predicate": None}),
    ("text-discovery", {"excerpt": ""}),
])
def test_result_values_retain_their_claim_and_match_meanings(repository, examples, case_name, change):
    result = deepcopy(examples["graph_calls"][case_name]["result"])
    result["records"][0].update(change)
    assert validate_payload(repository, "mcp-graph-result", result)


@pytest.mark.parametrize("change", [
    {"recovery": {}}, {"code": "unknown-error"}, {"argument": "limit"},
])
def test_errors_preserve_supported_recovery_and_argument_locations(repository, examples, change):
    result = deepcopy(examples["graph_calls"]["invalid-bound"]["result"])
    result["error"].update(change)
    assert validate_payload(repository, "mcp-graph-result", result)


@pytest.mark.parametrize("field", [
    {"type": "string"}, {"type": "string", "value": False},
    {"type": "boolean", "value": "false"}, {"type": "number", "value": False},
    {"type": "reference", "value": {"$ref": "new:node", "span": {}}},
    {"type": "list", "items": []},
    {"type": "list", "item_type": "reference", "items": ["new:node"]},
    {"type": "table", "columns": ["Item"], "rows": [{"Item": ["nested"]}]},
    {"type": "table", "columns": [], "rows": []},
    {"type": "object", "fields": {}, "collection": {"type": "string", "value": "invalid"}},
    {"type": "object", "fields": {"child": {"_text": "parser"}}},
    {"type": "object", "fields": {}, "value": "cannot also be scalar"},
    {"type": "string", "value": "text", "_location": {}},
])
def test_detailed_knowledge_rejects_type_loss_and_parser_metadata(repository, field):
    assert validate_payload(repository, "mcp-knowledge", {"field": field})


@pytest.mark.parametrize("item_type,items,wrong_items", [
    ("string", ["text", ""], [False]),
    ("boolean", [False, True], [0]),
    ("number", [0, 2.5], [False]),
    ("null", [None], [0]),
    ("reference", [{"$ref": "new:node"}], ["new:node"]),
    ("list", [{"type": "list", "item_type": "string", "items": []}], [{"type": "object", "fields": {}}]),
    ("table", [{"type": "table", "columns": ["Field"], "rows": []}], ["text"]),
    ("object", [{"type": "object", "fields": {}}], [{"$ref": "new:node"}]),
])
def test_homogeneous_lists_retain_all_supported_item_types(repository, item_type, items, wrong_items):
    value = {"type": "list", "item_type": item_type, "items": items}
    assert not validate_payload(repository, "mcp-knowledge", {"field": value})
    assert validate_payload(repository, "mcp-knowledge", {"field": {**value, "items": wrong_items}})
    # A declared item type remains meaningful when a collection has no values.
    assert not validate_payload(repository, "mcp-knowledge", {"field": {**value, "items": []}})


def test_untyped_empty_lists_do_not_invent_a_homogeneous_item_type(repository):
    assert not validate_payload(repository, "mcp-knowledge", {"field": {"type": "list", "item_type": "mixed", "items": []}})


def test_search_names_the_prepared_markdown_extent(repository, examples):
    record = examples["graph_calls"]["text-discovery"]["result"]["records"][0]
    assert record["field"] == "markdown"
    assert not validate_payload(repository, "mcp-graph-result", record, definition="match")
    assert validate_payload(repository, "mcp-graph-result", {**record, "field": "content"}, definition="match")


def test_detailed_validation_is_stronger_than_advertised_shape(repository):
    field = {"type": "boolean", "value": "false"}
    assert not validate_payload(repository, "mcp-graph-result", field, definition="knowledgeField")
    assert validate_payload(repository, "mcp-knowledge", {"field": field})
    content = {
        "empty": {"type": "string", "value": ""},
        "no": {"type": "boolean", "value": False},
        "zero": {"type": "number", "value": 0},
        "null": {"type": "null", "value": None},
        "none": {"type": "list", "item_type": "reference", "items": []},
        "nested": {"type": "list", "item_type": "mixed", "items": [0, {"type": "object", "fields": {}}]},
    }
    assert not validate_payload(repository, "mcp-knowledge", content)


@pytest.mark.parametrize("change", [
    {"source_root": ""}, {"model_root": None}, {"modeler": {"id": "compact"}},
    {"repository_ids": []}, {"repository_ids": ["repo:one", "repo:one"]},
    {"snapshot_id": SNAPSHOT}, {"analyzed_source_revision": "a" * 40},
    {"branch": "main"}, {"software_release": "0.7.0"},
])
def test_context_requires_one_workspace_and_excludes_provenance(repository, examples, change):
    assert validate_payload(repository, "workspace-service-status",
                            {**examples["snapshot_context"], **change}, definition="workspaceContext")


def test_examples_preserve_path_direction_paging_and_content_units(examples):
    calls = examples["graph_calls"]
    path_result = calls["labeled-path"]["result"]
    path = path_result["records"][0]
    assert len(path["connections"]) == len(path["directions"]) == len(path["nodes"]) - 1
    for start, end, edge, direction in zip(path["nodes"], path["nodes"][1:], path["connections"], path["directions"]):
        assert (edge["source"], edge["target"]) == ((start, end) if direction == "outgoing" else (end, start))
        assert start in path_result["nodes"] and end in path_result["nodes"]
    first, last = calls["first-page"], calls["continuation"]
    continued = deepcopy(last["arguments"])
    assert continued["request"].pop("cursor") == first["result"]["next_cursor"]
    assert continued == first["arguments"]
    assert first["result"]["records"][0]["id"] != last["result"]["records"][0]["id"]
    content = calls["captured-bytes"]["result"]["records"][0]
    markdown = calls["captured-markdown"]["result"]["records"][0]
    assert len(base64.b64decode(content["bytes"], validate=True)) == content["total_bytes"]
    assert len(markdown["text"]) == markdown["total_characters"]
    context = calls["focused-definition"]["result"]["records"][0]["context"]
    assert len(context["text"]) == context["total_characters"]
    search = calls["text-discovery"]
    assert search["result"]["records"][0]["excerpt"].startswith(search["arguments"]["request"]["text"])
    for case in calls.values():
        result = case["result"]
        for record in result.get("records", []):
            if record["category"] == "derived":
                assert record["count"] == len(record["supports"])
                assert record["support_offset"] + record["count"] <= record["total_supports"]
                for support in record["supports"]:
                    assert support["category"] == record["connection_category"]
                    assert support.get("predicate") == record["predicate"]
            for edge in [record, *record.get("connections", []), *record.get("supports", [])]:
                if "source" in edge:
                    assert edge["source"] in result["nodes"] and edge["target"] in result["nodes"]


def test_read_examples_keep_authored_text_separate_from_existing_metadata(repository, examples):
    for case in examples["reading_calls"].values():
        metadata = case["metadata"]
        assert not validate_payload(repository, "graph-result", {**metadata, "text": case["authored_text"]}, definition="markdownReadResult")
        assert not {"text", "location", "citation"} & metadata.keys()
        assert len(case["authored_text"]) == metadata["total_characters"]
        assert case["arguments"]["snapshot_id"] == metadata["snapshot_id"]


def test_search_requires_text_and_registry_still_rejects_corpus_focus(repository):
    for query in (GraphQuery(SNAPSHOT, "search"), GraphQuery(SNAPSHOT, "registry", identity="example:kind")):
        assert validate_payload(repository, "graph-query", query.to_payload())
    assert not validate_payload(repository, "graph-query", GraphQuery(SNAPSHOT, "search", text="admission").to_payload())


def test_advertised_schemas_have_a_local_vocabulary_independent_reference_closure(repository):
    for name in ("mcp-graph-query", "mcp-graph-result"):
        schema = schema_validator(repository, name).schema
        references = list(iter_schema_refs(schema, schema["$id"]))
        assert references and all(ref.startswith("#") for _, ref, _ in references)
    query = schema_validator(repository, "mcp-graph-query").schema
    result = schema_validator(repository, "mcp-graph-result").schema
    assert query["$defs"]["query"]["properties"]["operation"]["enum"] == result["$defs"]["success"]["properties"]["operation"]["enum"]


@pytest.mark.parametrize("fields", [[], ["title", "title"], ["content"], [None], "title", {"title": True},
    [{"content_field": ""}], [{"content_field": " "}], [{"content_field": "failures", "extra": True}],
    [{"content_field": "failures"}] * 2, [{"content_field": str(i)} for i in range(33)]])
def test_search_selector_rejections_agree_between_boundaries(repository, fields):
    payload = request("search", text="term", search_fields=fields, selection={"aspect_kind": "area:unit:rules"})
    assert validate_payload(repository, "mcp-graph-query", payload)
    assert validate_payload(repository, "graph-query", decode_query(payload["request"]).to_payload())


def test_search_selector_definitions_and_defaults_agree(repository):
    schemas = [load_trusted_yaml(repository / "contracts/continuous-assurance/schemas" / f"{name}.schema.yaml")
               for name in ("graph-query", "mcp-graph-query", "mcp-graph-result")]
    assert schemas[0]["$defs"]["searchFields"] == schemas[1]["$defs"]["searchFields"] == schemas[2]["$defs"]["searchFields"]
    search_rule = next(rule for rule in schemas[1]["$defs"]["query"]["allOf"]
                       if rule["if"].get("properties", {}).get("operation") == {"const": "search"})
    assert GraphQuery(SNAPSHOT, "search", text="term").to_payload()["search_fields"] == search_rule["then"]["properties"]["search_fields"]["default"]


@pytest.mark.parametrize("change", [
    {"facet_id": None}, {"excerpt_offset": -1}, {"excerpt_offset": True},
    {"excerpt_complete": True, "excerpt_offset": 1},
    {"citation": {"repository": "repo:corpus"}},
    {"citation": {"repository": "repo:corpus", "path": "facet.md", "span": {}}},
    {"field": "content"}, {"content_field": "undeclared-for-markdown"},
])
def test_search_match_metadata_rejects_inconsistent_shapes(repository, examples, change):
    record = examples["graph_calls"]["text-discovery"]["result"]["records"][0]
    assert validate_payload(repository, "mcp-graph-result", {**record, **change}, definition="match")


@pytest.mark.parametrize("change", [
    {"total_facets": None}, {"total_facets": -1}, {"total_facets": True},
    {"complete": False, "total_records": None, "total_facets": 1},
    {"operation": "select"},
])
def test_search_facet_totals_share_node_total_completeness(repository, examples, change):
    result = examples["graph_calls"]["text-discovery"]["result"]
    assert validate_payload(repository, "mcp-graph-result", {**result, **change}, definition="success")


def test_search_offsets_use_the_original_selected_extent(repository, examples):
    calls = examples["graph_calls"]
    for name, original in (
        ("text-discovery", "## Rules\n\n### Admission\n\nA queued batch must be complete before admission is considered."),
        ("field-scoped-discovery", "\nA queued batch must be complete before admission is considered."),
    ):
        result = calls[name]["result"]
        record = result["records"][0]
        assert original[record["excerpt_offset"]:] == record["excerpt"]
        assert result["total_records"] == result["total_facets"] == 1
        assert not validate_payload(repository, "mcp-graph-result", result)
