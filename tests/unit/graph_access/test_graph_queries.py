"""Graph query/result contract tests check bounds and result classification.

Schema tests reject malformed exchanges; real capture, availability, and
deterministic query behavior are qualified by the Graph Access integration suite.
"""

from copy import deepcopy

import pytest

from continuous_assurance.contract_validation.schemas import validate_payload
from tools.yaml_loader import load_yaml
from continuous_assurance.graph_access import GraphQuery


pytestmark = pytest.mark.contract


@pytest.mark.parametrize("name", ["graph-query", "graph-result"])
def test_documented_exchange_example_is_valid(repository, name):
    schema = load_yaml(repository / "contracts/continuous-assurance/schemas" / f"{name}.schema.yaml")
    for example in schema["examples"]:
        assert validate_payload(repository, name, example) == []


@pytest.mark.parametrize("field", ["source_perspective", "target_perspective"])
@pytest.mark.parametrize("value", [None, [], "", 42, "noncanonical"])
def test_connection_endpoint_selectors_require_canonical_identity_strings(repository, field, value):
    request = GraphQuery("00000000-0000-4000-8000-000000000000", "connections", identity="perspective:p").to_payload()
    assert not validate_payload(repository, "graph-query", {**request, field: "perspective:q"})
    assert validate_payload(repository, "graph-query", {**request, field: value})


@pytest.mark.parametrize("operation,options", [("select", {}), ("summaries", {"identity": "perspective:p"}),
    ("paths", {"identity": "perspective:p", "target": "perspective:q"}), ("context", {"identities": ("perspective:p:kind/f:a",)})])
def test_endpoint_filters_are_owned_by_connections(repository, operation, options):
    request = GraphQuery("00000000-0000-4000-8000-000000000000", operation, **options).to_payload()
    assert not validate_payload(repository, "graph-query", request)
    for field in ("source_perspective", "target_perspective"):
        assert validate_payload(repository, "graph-query", {**request, field: "perspective:p"})


def test_connection_results_require_effective_scope_even_when_empty(repository):
    schema = load_yaml(repository / "contracts/continuous-assurance/schemas/graph-result.schema.yaml")
    result = {**deepcopy(schema["examples"][0]), "operation": "connections", "records": [], "nodes": {},
              "offset": 0, "returned_count": 0, "total_records": 0}
    scope = {"focus": "perspective:p", "source_perspective": "perspective:p", "target_perspective": None,
             "direction": "both", "categories": ["relationship-claim"], "predicates": []}
    assert validate_payload(repository, "graph-result", result)
    result["connection_scope"] = scope
    assert not validate_payload(repository, "graph-result", result)
    for field in scope:
        assert validate_payload(repository, "graph-result", {**result, "connection_scope": {
            key: value for key, value in scope.items() if key != field}})
    assert validate_payload(repository, "graph-result", {**result, "operation": "select"})


@pytest.mark.parametrize("change", [
    {"text": ""}, {"text": " \t\r\n"}, {"text": "x" * 513}, {"text": 1},
    {"excerpt_limit": 0}, {"excerpt_limit": 2001}, {"excerpt_limit": True},
    {"identity": "demo:facet"}, {"detail": "summary"}, {"predicates": ["depends-on"]},
    {"target": "demo:facet"}, {"registry_category": "predicate"},
    {"source": {"repository": "repo:corpus", "path": "facet.md"}},
    {"operation": "select"},
])
def test_search_contract_rejects_malformed_terms_bounds_and_combinations(repository, change):
    from continuous_assurance.graph_access import GraphQuery
    request = GraphQuery("00000000-0000-4000-8000-000000000000", "search", text="queued batch").to_payload()
    assert not validate_payload(repository, "graph-query", request)
    assert validate_payload(repository, "graph-query", {**request, **change})


@pytest.mark.parametrize("field,value", [
    ("max_depth", 0), ("max_depth", 9), ("max_work", 50001),
    ("limit", 201), ("content_limit", 1048577), ("direction", "reverse"),
    ("markdown_limit", 0), ("markdown_limit", 1000001), ("support_limit", 0), ("support_limit", 2001),
    ("operation", "graphql"), ("categories", ["derived"]),
    ("detail", "everything"),
    ("selection", {"unknown": "value"}),
])
def test_request_bounds_and_vocabulary_are_closed(repository, field, value):
    schema = load_yaml(repository / "contracts/continuous-assurance/schemas/graph-query.schema.yaml")
    request = deepcopy(schema["examples"][0])
    request[field] = value
    assert validate_payload(repository, "graph-query", request)


@pytest.mark.parametrize("change", [
    {"complete": True, "truncated": True, "limit_reasons": ["max-work"]},
    {"complete": True, "unavailable_perspectives": ["perspective:architecture"]},
    {"has_more": True, "next_cursor": None},
    {"has_more": False, "next_cursor": "cursor"},
    {"truncated": True, "limit_reasons": []},
    {"offset": -1}, {"returned_count": True}, {"total_records": -1},
    {"complete": True, "total_records": None},
    {"complete": False, "truncated": True, "limit_reasons": ["max-work"], "total_records": 20},
    {"complete": False, "unavailable_perspectives": ["perspective:architecture"], "total_records": 20},
    {"records": [{"category": "derived", "claim": {}}]},
    {"inputs": {"repositories": [], "files": [], "areas": [], "registries": []}},
])
def test_result_cannot_mislabel_completeness_or_derived_evidence(repository, change):
    schema = load_yaml(repository / "contracts/continuous-assurance/schemas/graph-result.schema.yaml")
    result = {**deepcopy(schema["examples"][0]), **change}
    assert validate_payload(repository, "graph-result", result)


@pytest.mark.parametrize("categories,predicates,valid", [
    (["structural"], [], True), (["structural"], ["depends-on"], True),
    (["structural", "relationship-claim"], ["depends-on", "architecture:governs"], True),
    (["relationship-claim"], [], False), (["content-reference"], [], False),
    (["structural"], ["architecture:governs"], False),
])
def test_dependencies_reject_filters_that_exclude_dependency_edges(repository, categories, predicates, valid):
    schema = load_yaml(repository / "contracts/continuous-assurance/schemas/graph-query.schema.yaml")
    request = {**schema["examples"][0], "operation": "dependencies", "categories": categories, "predicates": predicates}
    assert (validate_payload(repository, "graph-query", request) == []) == valid


@pytest.mark.parametrize("change,valid", [
    ({"registry_category": "predicate"}, True), ({}, True),
    ({"registry_category": "unknown"}, False),
    ({"identity": "perspective:architecture"}, False),
    ({"selection": {"node_kind": "facet"}}, False),
    ({"predicates": ["depends-on"]}, False),
    ({"operation": "select", "registry_category": "predicate"}, False),
])
def test_registry_query_separates_definitions_from_corpus_selection(repository, change, valid):
    schema = load_yaml(repository / "contracts/continuous-assurance/schemas/graph-query.schema.yaml")
    request = {**schema["examples"][0], "operation": "registry", "selection": {}, **change}
    assert (validate_payload(repository, "graph-query", request) == []) == valid


@pytest.mark.parametrize("operation,valid", [("select", True), ("containment", True),
    ("lookup", False), ("connections", False), ("registry", False)])
def test_detail_selection_is_owned_by_discovery(repository, operation, valid):
    schema = load_yaml(repository / "contracts/continuous-assurance/schemas/graph-query.schema.yaml")
    request = {**schema["examples"][0], "operation": operation, "selection": {}, "detail": "full"}
    assert (validate_payload(repository, "graph-query", request) == []) == valid


@pytest.mark.parametrize("change,valid", [
    ({}, True), ({"identity": None}, False), ({"source": {"repository": "repo:corpus", "path": "facet.md"}}, False),
    ({"detail": "full"}, False), ({"markdown_limit": 1}, True), ({"markdown_limit": 1000000}, True),
])
def test_markdown_requires_identity_and_uses_its_own_text_bound(repository, change, valid):
    schema = load_yaml(repository / "contracts/continuous-assurance/schemas/graph-query.schema.yaml")
    request = {**schema["examples"][0], "operation": "markdown", "identity": "perspective:architecture:decision/queue-capacity", **change}
    assert (validate_payload(repository, "graph-query", request) == []) == valid


def test_markdown_results_cannot_report_success_without_authored_text(repository):
    schema = load_yaml(repository / "contracts/continuous-assurance/schemas/graph-result.schema.yaml")
    record = {"category": "markdown", "identity": "demo:facet", "text": "# Facet\n",
        "location": {"repository": "repo:corpus", "path": "facet.md", "span": {
            "start": {"line": 1, "column": 1}, "end": {"line": 2, "column": 1}}},
        "offset": 0, "total_characters": 8}
    result = {k: v for k, v in schema["examples"][0].items() if k not in {"offset", "returned_count", "total_records"}}
    result.update(operation="markdown", records=[record])
    assert validate_payload(repository, "graph-result", result) == []
    for records in ([], [record, record], [{**record, "text": ""}], [{**record, "category": "content"}]):
        assert validate_payload(repository, "graph-result", {**result, "records": records})
    metadata = {"snapshot_id": result["snapshot_id"], **{k: v for k, v in record.items() if k not in {"category", "location"}},
                "complete": True, "next_cursor": None}
    assert validate_payload(repository, "graph-result", metadata, definition="markdownReadResult") == []
    for change in ({"text": ""}, {"text": None}, {"complete": False}, {"next_cursor": "cursor"}, {"inputs": {}}, {"location": record["location"]}):
        assert validate_payload(repository, "graph-result", {**metadata, **change}, definition="markdownReadResult")
