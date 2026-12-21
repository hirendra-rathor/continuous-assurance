"""MCP discovery units qualify the published schemas, dispatch and guidance.

Controlled service results use the real contracts and SDK public entry points.
The shared transport integration separately checks wire delivery and real captures.
"""

import asyncio
from copy import deepcopy
import re
from types import SimpleNamespace

from jsonschema import Draft202012Validator
import pytest
from referencing import Resource
from referencing.jsonschema import DRAFT202012

from continuous_assurance.contract_validation.schemas import schema_validator
from continuous_assurance.graph_access import GraphQuery, GraphQueryResult
from continuous_assurance.graph_access.file_evidence_query import _EvidenceProblems
from corpus_mcp import mcp, mcp_contracts, mcp_projection
from corpus_mcp.mcp import create_mcp
from corpus_mcp.mcp_guidance import GRAPH_QUERY_DESCRIPTION
from corpus_mcp.session_mcp import create_session_mcp
from corpus_mcp.sessions import WorkspaceSessions
from tools.validate_schemas import iter_schema_refs
from continuous_assurance.yaml_loader import load_trusted_yaml


SNAPSHOT = "00000000-0000-4000-8000-000000000000"


def service(config):
    def query(request):
        return {"snapshot_id": SNAPSHOT, "complete": True, "next_cursor": None, "records": [{
            "identity": request["identity"], "text": "# Authored\n", "offset": 0, "total_characters": 11,
            "location": {"repository": "repo:example", "path": "facet.md", "span": {
                "start": {"line": 1, "column": 1}, "end": {"line": 2, "column": 1}}}}]}
    def graph(request):
        return GraphQueryResult(SNAPSHOT, request["operation"], {}, (), (), (), (), True, False, (), None,
                                offset=0, total_records=0).to_payload(), {}
    context = {"source_root": "/source", "model_root": "/source/.assurance",
        "modeler": {"id": "compact", "revision": 1}, "repository_ids": ["repo:example"]}
    health = {"attempt": "0" * 32, "status": "complete", "outcome": "pass", "coverage": "complete",
        "source_revision": {"repository": "repo:example", "commit": "a" * 40},
        "model_storage": {"kind": "local"}, "software_release": "0.7.0", "scope": [],
        "basis": {"candidate": "b" * 64, "records": {"paths": [], "digest": "c" * 64},
                  "resources": {"corpus_layout": "0.9.0", "modeler": {"id": "compact", "revision": 1}, "areas": []}},
        "entry": {"outcome": "pass", "repository": "repo:example", "branch": "main",
                  "expected_commit": "a" * 40, "observed_commit": "a" * 40, "clean": True,
                  "binding_matches": True, "model_storage": {"kind": "local"}}}
    qualification = {"method": "recorded-model-lifecycle", "validation": health,
        "preparation": {"software_release": "0.7.0", "model_storage": {"kind": "local"}, "diagnostics": []}}
    description = {"schema": schema_validator(config.tooling_root, "snapshot-description").schema["$id"],
        "snapshot_id": SNAPSHOT, "build_id": SNAPSHOT, "selection_context": context,
        "provenance": {"repositories": [], "areas": [], "analyzed_source_revision": "a" * 40, "software_release": "0.7.0"},
        "model_status": {"state": "unknown", "qualification": "locally-verified", "maintenance": "unavailable",
                         "maintenance_message": "No maintenance baseline is recorded.", "observed_at": "2026-11-09T12:00:00Z",
                         "recorded_source": {"kind": "git", "commit": "a" * 40},
                         "checkout": {"kind": "git", "commit": "a" * 40, "branch": "main", "dirty": False},
                         "relationship": "equal", "message": "The checkout is at the recorded commit.", "diagnostics": []},
        "qualification": qualification, "perspectives": []}
    status = {key: deepcopy(value) for key, value in description.items() if key not in {"schema", "perspectives"}}
    status.update(schema=schema_validator(config.tooling_root, "workspace-service-status").schema["$id"], state="ready")
    return SimpleNamespace(config=config, query=query, query_with_context=graph,
                           status=lambda: status, describe=lambda identity: description)


CALLS = {
    "corpus_status": {}, "corpus_snapshot": {},
    "graph_query": {"request": {"snapshot_id": SNAPSHOT, "operation": "select"}},
    "read_facet": {"snapshot_id": SNAPSHOT, "facet_id": "demo:facet"},
    "read_aspect": {"snapshot_id": SNAPSHOT, "aspect_id": "demo:facet:aspect"},
}


def test_all_tools_publish_local_schemas_that_accept_actual_structured_results(config):
    server = create_mcp(service(config))
    async def check():
        tools = {tool.name: tool for tool in await server.list_tools()}
        assert set(tools) == set(CALLS)
        for name, arguments in CALLS.items():
            tool = tools[name]
            for schema in (tool.input_schema, tool.output_schema):
                Draft202012Validator.check_schema(schema)
                assert all(ref.startswith("#/") for _, ref, _ in iter_schema_refs(schema, schema.get("$id", "")))
            Draft202012Validator(tool.input_schema).validate(arguments)
            result = await server.call_tool(name, arguments)
            assert not result.is_error, result
            Draft202012Validator(tool.output_schema).validate(result.structured_content)
            assert tool.annotations.read_only_hint and not tool.annotations.destructive_hint
        # Detached discovery metadata cannot mutate validators or later listings.
        tools["graph_query"].input_schema.clear()
        tools["read_facet"].output_schema.clear()
        assert all(tool.input_schema and tool.output_schema for tool in await server.list_tools())
    asyncio.run(check())


def test_discovery_descriptions_do_not_publish_sentence_fragments_as_keywords(config):
    server = create_session_mcp(WorkspaceSessions(config.tooling_root))
    tools = asyncio.run(server.list_tools())
    fragments = set()
    for tool in tools:
        for direction, schema in (("input", tool.input_schema), ("output", tool.output_schema)):
            pending = [DRAFT202012.create_resource(schema)]
            while pending:
                resource = pending.pop()
                node = resource.contents
                if not isinstance(node, dict):
                    continue
                if "description" in node:
                    fragments.update(
                        (tool.name, direction, node["description"], key)
                        for key, value in node.items()
                        if value is None and key not in {"const", "default"}
                    )
                # Follow schema-valued keywords. Examples and other instance data may contain nulls.
                pending.extend(resource.subresources())
    assert not fragments, sorted(fragments)


def test_published_graph_schemas_preserve_contract_verdicts(config):
    tools = asyncio.run(create_mcp(service(config)).list_tools())
    graph = next(tool for tool in tools if tool.name == "graph_query")
    examples = load_trusted_yaml(config.tooling_root / "contracts/continuous-assurance/examples/mcp-exchanges.yaml")
    arguments, results = [], []
    for name, case in examples["graph_calls"].items():
        arguments.append((name, case["arguments"], case.get("request_valid", True)))
        results.append((name, case["result"], True))

    base = CALLS["graph_query"]["request"]
    for change in ({"snapshot_id": ""}, {"operation": "lookup"}, {"limit": 201},
                   {"operation": "lookup", "identity": "demo:facet", "detail": "full"},
                   {"cursor": None}, {"extra": "unknown"}):
        arguments.append((str(change), {"request": {**base, **change}}, False))
    result = examples["graph_calls"]["empty-discovery"]["result"]
    for change in ({"snapshot_id": ""}, {"next_cursor": ""}, {"has_more": True},
                   {"complete": True, "truncated": True, "limit_reasons": ["max-work"]},
                   {"extra": "unknown"}):
        results.append((str(change), {**result, **change}, False))
    facet = deepcopy(examples["graph_calls"]["node-discovery"]["result"])
    facet["records"][0]["aspect_kind"] = "demo:unexpected"
    results.append(("forbidden Aspect kind on Facet", facet, False))

    for contract, published, cases in (("mcp-graph-query", graph.input_schema, arguments),
                                        ("mcp-graph-result", graph.output_schema, results)):
        before = schema_validator(config.tooling_root, contract)
        after = Draft202012Validator(published)
        for name, value, expected in cases:
            assert before.is_valid(value) is expected, (contract, name, "source")
            assert after.is_valid(value) is expected, (contract, name, "published")


def test_graph_success_validates_its_envelope_once(config, monkeypatch):
    checks = []
    original_schema = mcp_projection.schema_validator
    original_output = mcp.output_validator
    def counted(validator, name):
        def iter_errors(value):
            checks.append(name)
            return validator.iter_errors(value)
        return SimpleNamespace(iter_errors=iter_errors)
    def schema(root, name, **options):
        validator = original_schema(root, name, **options)
        return counted(validator, "success") if options.get("definition") == "success" else validator
    monkeypatch.setattr(mcp_projection, "schema_validator", schema)
    monkeypatch.setattr(mcp, "output_validator", lambda root, name: counted(original_output(root, name), "output"))
    server = create_mcp(service(config))
    result = asyncio.run(server.call_tool("graph_query", CALLS["graph_query"]))
    assert not result.is_error and checks == ["success"]


def test_graph_input_preparation_is_reused_but_discovery_is_detached(config, monkeypatch):
    server = create_mcp(service(config))
    original = mcp_contracts.portable_schema
    query_id = schema_validator(config.tooling_root, "mcp-graph-query").schema["$id"]
    tools = asyncio.run(server.list_tools())
    graph = next(tool for tool in tools if tool.name == "graph_query")
    prepared = mcp_contracts.input_validator(config.tooling_root, graph)

    def reject_repreparation(schema):
        assert not isinstance(schema, dict) or schema.get("$id") != query_id
        return original(schema)

    monkeypatch.setattr(mcp_contracts, "portable_schema", reject_repreparation)
    graph.input_schema.clear()
    again = next(tool for tool in asyncio.run(server.list_tools()) if tool.name == "graph_query")
    assert again.input_schema == prepared.schema and again.input_schema is not prepared.schema
    assert mcp_contracts.input_validator(config.tooling_root, again) is prepared
    again.input_schema["$defs"]["query"]["properties"]["snapshot_id"].clear()
    for arguments, rejected in ((CALLS["graph_query"], False),
                                ({"request": {"snapshot_id": "", "operation": "select"}}, True)):
        result = asyncio.run(server.call_tool("graph_query", arguments))
        assert result.is_error is rejected
        if rejected:
            assert result.structured_content["error"]["code"] == "invalid-query"


def test_published_graph_schema_avoids_ref_keys_misread_by_client_dereferencers(config):
    # Older client walkers inspect every mapping, including properties maps,
    # and treat every $ref key as a schema reference rather than an instance key.
    def check(value):
        if isinstance(value, dict):
            if "$ref" in value:
                assert isinstance(value["$ref"], str)
            for child in value.values():
                check(child)
        elif isinstance(value, list):
            for child in value:
                check(child)
    tools = asyncio.run(create_mcp(service(config)).list_tools())
    graph = next(tool for tool in tools if tool.name == "graph_query")
    check(graph.output_schema)


def test_output_localization_preserves_keyword_named_properties_and_literal_values(config, monkeypatch):
    uri = mcp_contracts._uri("keyword-fields")
    literal = {"$id": "literal identity", "$ref": "literal reference", "examples": [1, 2]}
    names = ("$id", "$schema", "$defs", "$ref", "examples")
    source = {"$schema": Draft202012Validator.META_SCHEMA["$id"], "$id": uri,
        "type": "object", "additionalProperties": False, "required": list(names),
        "properties": {name: {"$ref": "#/$defs/examples"} for name in names},
        "$defs": {"examples": {"type": "string", "minLength": 2}, "unused": {"const": "unreachable"}},
        "patternProperties": {"examples": {"minLength": 3}},
        "dependentSchemas": {"examples": {"properties": {"$ref": {"const": "retained"}}}},
        "examples": [{name: "retained" for name in names}]}
    source["properties"].update({"constant": {"const": literal}, "choice": {"enum": [literal]},
                                 "annotation": {"type": "object", "default": literal}})
    original = deepcopy(source)
    registry = mcp_contracts.local_schema_resolver(config.tooling_root).with_resource(uri, Resource.from_contents(source))
    monkeypatch.setattr(mcp_contracts, "local_schema_resolver", lambda root: registry)
    published = mcp_contracts._local_result_schema(config.tooling_root, "keyword-fields", None)
    Draft202012Validator.check_schema(published)
    exported = published["$defs"]["definition0"]
    assert set(exported["properties"]) == set(source["properties"])
    assert exported["properties"]["annotation"]["default"] == literal
    assert "examples" not in exported and "$defs" not in exported
    assert all(value != {"const": "unreachable"} for value in published["$defs"].values())
    before, after = Draft202012Validator(source), Draft202012Validator(published)
    valid = {**{name: "retained" for name in names}, "constant": literal, "choice": literal}
    assert before.is_valid(valid) and after.is_valid(valid)
    invalid = [{**valid, name: 1} for name in names]
    invalid.extend([{**valid, "examples": "ab"}, {**valid, "$ref": "wrong dependency"},
                    {**valid, "constant": {}}, {**valid, "choice": {}}])
    for value in invalid:
        assert not before.is_valid(value) and not after.is_valid(value)
    assert source == original


@pytest.mark.parametrize("extra", [{}, {"anyOf": [{"enum": [None, "kept", "excluded", 42]}],
                                       "allOf": [{"not": {"const": "excluded"}}]}])
def test_portable_types_preserve_sibling_constraints_and_existing_unions(extra):
    source = {"type": ["string", "null"], "minLength": 2, **extra}
    original = deepcopy(source)
    published = mcp_contracts.portable_schema(source)
    Draft202012Validator.check_schema(published)
    assert "type" not in published
    assert published["minLength"] == 2
    before, after = Draft202012Validator(source), Draft202012Validator(published)
    for value in (None, "kept", "other", "excluded", "", "a", 42, False, [], {}):
        assert before.is_valid(value) == after.is_valid(value), value
    assert after.is_valid(None) and after.is_valid("kept")
    assert source == original
    assert mcp_contracts.portable_schema(published) == published


def test_portable_schemas_preserve_exclusions_policies_and_literal_data():
    literal = {"type": ["string", "null"], "properties": {"blocked": False}}
    source = {"type": "object", "additionalProperties": False,
        "properties": {"type": {"type": ["string", "null"]}, "blocked": False,
                       "literal": {"const": literal, "default": literal, "examples": [literal]},
                       "items": {"type": "array", "prefixItems": [False]}}}
    original = deepcopy(source)
    published = mcp_contracts.portable_schema(source)
    Draft202012Validator.check_schema(published)
    assert published["additionalProperties"] is False
    assert published["properties"]["blocked"] == {"not": {}}
    assert published["properties"]["literal"] == source["properties"]["literal"]
    before, after = Draft202012Validator(source), Draft202012Validator(published)
    for value in ({}, {"type": None}, {"type": "string"}, {"literal": literal}, {"items": []},
                  {"type": []}, {"blocked": None}, {"extra": 1}, {"literal": {}}, {"items": [1]}):
        assert before.is_valid(value) == after.is_valid(value), value
    published["properties"]["literal"]["default"]["type"].clear()
    assert source == original


def test_published_status_preserves_workspace_and_health_constraints(config):
    before = schema_validator(config.tooling_root, "workspace-service-status")
    after = mcp_contracts.output_validator(config.tooling_root, "corpus_status")
    valid = service(config).status()
    assert before.is_valid(valid) and after.is_valid(valid)
    no_context = deepcopy(valid)
    del no_context["selection_context"]["source_root"]
    failed = deepcopy(valid)
    failed["qualification"]["validation"]["outcome"] = "fail"
    for value in (no_context, failed, {**valid, "state": "loading"}, {**valid, "revision": 1}):
        assert not before.is_valid(value) and not after.is_valid(value)


@pytest.mark.parametrize("name,arguments,pointer", [
    ("graph_query", {}, "/request"),
    ("graph_query", {"request": []}, "/request"),
    ("graph_query", {**CALLS["graph_query"], "extra": "private"}, "/extra"),
    ("read_facet", {"snapshot_id": SNAPSHOT}, "/facet_id"),
    ("read_aspect", {"snapshot_id": SNAPSHOT, "aspect_id": 2}, "/aspect_id"),
    ("corpus_snapshot", {"snapshot_id": []}, "/snapshot_id"),
    ("corpus_status", {"extra": "private"}, "/extra"),
])
def test_tool_argument_failures_are_structured_before_sdk_conversion(config, name, arguments, pointer):
    server = create_mcp(service(config))
    result = asyncio.run(server.call_tool(name, arguments))
    assert result.is_error and result.structured_content["error"]["code"] == "invalid-query"
    assert result.structured_content["error"]["argument"] == pointer
    assert "private" not in result.content[0].text and "validation error" not in result.content[0].text


@pytest.mark.parametrize("name", CALLS)
@pytest.mark.parametrize("crash", [False, True])
def test_every_tool_controls_invalid_output_and_unexpected_failure(config, name, crash):
    controlled = service(config)
    def broken(*args):
        if crash:
            raise RuntimeError("private implementation detail")
        return ({"private": "never return"}, {}) if name == "graph_query" else {"private": "never return"}
    method = {"graph_query": "query_with_context", "read_facet": "query", "read_aspect": "query",
              "corpus_snapshot": "describe", "corpus_status": "status"}[name]
    setattr(controlled, method, broken)
    server = create_mcp(controlled)
    result = asyncio.run(server.call_tool(name, CALLS[name]))
    assert result.is_error and result.structured_content["error"]["code"] == "query-failed"
    assert "private" not in result.content[0].text


def test_graph_guidance_matches_snapshot_selection_on_both_servers(config):
    session = create_session_mcp(WorkspaceSessions(config.tooling_root))
    selected = create_mcp(service(config))
    tools = {tool.name: tool for tool in asyncio.run(session.list_tools())}
    bound = {tool.name: tool for tool in asyncio.run(selected.list_tools())}

    # A stdio client must acquire a readable capture before it can describe one.
    startup, reference = tools["graph_query"].description.split("Corpus glossary", 1)
    assert "source_root" in tools["open_workspace"].input_schema["required"]
    snapshot = Draft202012Validator(tools["corpus_snapshot"].input_schema)
    assert not snapshot.is_valid({}) and snapshot.is_valid({"snapshot_id": SNAPSHOT})
    assert startup.index("open_workspace(source_root)") < startup.index("corpus_snapshot(snapshot_id)")
    assert "status.snapshot_id" in startup and "corpus_status(workspace_id)" in startup
    assert "skip graph_query for this workspace" in startup
    assert "Call corpus_snapshot first" not in startup

    # The already selected service can describe its capture with no argument.
    start, bound_reference = bound["graph_query"].description.split("Corpus glossary", 1)
    assert "open_workspace" not in bound and "open_workspace" not in start
    assert "corpus_snapshot()" in start
    result = asyncio.run(selected.call_tool("corpus_snapshot", {}))
    assert not result.is_error and result.structured_content["snapshot_id"] == SNAPSHOT
    assert reference == bound_reference


def test_live_guidance_covers_published_operations_bounds_and_result_limitations(config):
    server = create_mcp(service(config))
    tools = {tool.name: tool for tool in asyncio.run(server.list_tools())}
    tool = tools["graph_query"]
    assert tool.description == GRAPH_QUERY_DESCRIPTION
    definitions = tool.input_schema["$defs"]
    query = definitions["query"]
    properties = query["properties"]
    assert "document" not in properties["operation"]["enum"] and "source" not in properties
    for operation in properties["operation"]["enum"]:
        assert f"| {operation} |" in tool.description
    # Search and context defaults belong to their conditional schema branches.
    defaults = {name: definition["default"] for name, definition in properties.items() if "default" in definition}
    for condition in query["allOf"]:
        for name, definition in condition.get("then", {}).get("properties", {}).items():
            if isinstance(definition, dict) and "default" in definition:
                defaults[name] = definition["default"]
    for bound, definition in properties.items():
        if definition.get("type") == "integer":
            default = defaults[bound]
            operation = {"excerpt_limit": "search", "max_response_bytes": "context"}.get(bound, "select")
            assert GraphQuery(SNAPSHOT, operation).to_payload()[bound] == default
            assert f"| {bound} | {default} | {definition['minimum']}–{definition['maximum']} |" in tool.description
    identities = properties["identities"]
    count = f"{identities['minItems']}–{identities['maxItems']}"
    assert f"identities containing {count} unique Aspects or {count} unique Relationship Claims" in tool.description
    files, text, fields = definitions["sourceFiles"], properties["text"], definitions["searchFields"]
    assert f"source_files containing {files['minItems']}–{files['maxItems']} distinct" in tool.description
    assert f"literal text of {text['minLength']}–{text['maxLength']} Unicode code points" in tool.description
    assert f"search_fields accepts {fields['minItems']}–{fields['maxItems']} unique ordered selectors" in tool.description
    assert f"cursor is an opaque, nonempty string of at most {properties['cursor']['maxLength']} characters" in tool.description
    assert f"retain at most {_EvidenceProblems.limit} located examples" in tool.description
    # This schema enumerates the complete Git object-name lengths in its pattern.
    lengths = re.findall(r"\{(\d+)\}", definitions["sourceFile"]["properties"]["revision"]["pattern"])
    assert f"full lowercase {'- or '.join(lengths)}-character Git commit ID" in tool.description
    assert f"prefer the default limit of {defaults['limit']} or raise it up to {properties['limit']['maximum']}" in tool.description
    for name in ("read_facet", "read_aspect"):
        assert f"up to {GraphQuery(SNAPSHOT, 'markdown').markdown_limit} Unicode code points" in tools[name].description
    for distinction in ("not all owned Aspects", "not prose summaries", "do not establish temporal order",
                        "dependencies between bodies of model knowledge", "never establishes semantic completeness",
                        "source-coordinate spans", "AND", "recovery", "unavailable_perspectives"):
        assert distinction in tool.description
