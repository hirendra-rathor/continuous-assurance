"""Qualify map and Perspective definition projections with real captures and policies.

These tests own complete discovery, kind definitions, classifications, canonical
owners, navigation order, and request recovery. Selected cases substitute captured
definition boundaries to isolate incomplete or changed metadata. Graph Access
suites own claim traversal semantics.
"""

from urllib.parse import urlencode
from copy import deepcopy
from dataclasses import replace

import pytest

from continuous_assurance.contract_validation.schemas import validate_payload
from continuous_assurance.diagnostics import diagnostic
from continuous_assurance.graph_access import GraphSelection
from continuous_assurance.semantic_areas import SemanticAreaCatalog
from continuous_assurance_design_explorer.features.continuous_assurance.reading_queries import source_order
from continuous_assurance_design_explorer.navigation import semantic_area_order
from continuous_assurance_design_explorer.labels import structural_label
from test_connected_views import connected_runtime, lens_inputs, compact_inputs, ready
from test_snapshot_store import compilation_inputs, workspace_inputs, repository


@pytest.fixture
def validation_inputs(lens_inputs):
    return lens_inputs


def request(runtime, snapshot, **params):
    return runtime.continuous_assurance_get("/api/design-explorer/continuous-assurance/system-map",
        urlencode({"snapshot_id": snapshot, **params}))


def test_map_owners_dependencies_and_bounded_claims(connected_runtime, workspace_inputs, repository, monkeypatch):
    runtime = connected_runtime
    snapshot = ready(runtime)["snapshot_id"]
    overview = request(runtime, snapshot)
    assert overview.status == 200, overview.payload
    assert validate_payload(repository, "design-explorer-map", overview.payload) == []
    assert overview.payload["area_order"] == list(semantic_area_order())
    assert overview.payload["availability"]
    assert {n["node_kind"] for n in overview.payload["nodes"]} == {"perspective", "facet", "aspect"}
    assert overview.payload["claims"]
    labels = overview.payload["predicate_labels"]
    assert labels["domain:requires-capability"] == "requires"
    assert labels["architecture:allocates-capability"] == "is responsible for"
    assert labels["subsystem-interfaces:carries-concept"] == labels["subsystem-interfaces:carries-state"] == "carries"
    expected_evidence = {key for claim in overview.payload["claims"] for key in claim["evidence"]}
    assert {item["reference"]["id"] for item in overview.payload["evidence"]} == expected_evidence
    assert overview.payload["facet_kinds"]
    assert all("participant_labels" not in node for node in overview.payload["nodes"])
    assert all(scope["inventory_complete"] and scope["relationships_complete"] and scope["definitions_complete"]
               for scope in overview.payload["discovery"])
    assert all(isinstance(aspect["required"], bool)
               for kind in overview.payload["facet_kinds"] for aspect in kind["aspects"])
    kinds = {(k["perspective"], k["id"]): k for k in overview.payload["facet_kinds"]}
    inventory = {n["id"]: n for n in overview.payload["nodes"]}
    forms = kinds["perspective:subsystem-interfaces", "subsystem-interfaces:interfaces"]["aspects"][0]
    assert {field["name"]: field["values"] for field in forms["classification_fields"]} == {
        "interface-kind": ["API", "callback", "command line", "RPC", "HTTP API", "REST-style HTTP API", "GraphQL", "messaging"],
        "process-locality": ["in-process", "cross-process"],
    }
    for aspect, values in {
        "architecture:runtime-units/example:execution-context": {"runtime-kind": ["process"]},
        "subsystem-design:components/example:role-and-implementation": {"role-kind": ["internal"]},
        "subsystem-interfaces:interfaces/example:interface-definition": {"interface-kind": ["API"], "process-locality": ["in-process"]},
        "verification:tests/example:verification-approach": {"test-kind": ["unit"]},
    }.items():
        assert inventory["perspective:" + aspect]["classifications"] == values
    interface = "perspective:subsystem-interfaces:interfaces/example:interface-definition"
    detail = request(runtime, snapshot, operation="focus", focus_id=interface).payload
    assert next(n for n in detail["nodes"] if n["id"] == interface) == inventory[interface]
    capability_id = "perspective:domain:required-capabilities/example:capability-description"
    assert inventory[capability_id]["label"] == "Capability description"
    assert kinds["perspective:domain", "domain:required-capabilities"]["aspects"][0]["label"] == "Capability description"
    captured = runtime.snapshots.reader(snapshot).queries.node(capability_id)
    assert captured["heading"]["text"] == "capability-description"
    for node in inventory.values():
        if node["node_kind"] == "facet":
            assert (node["owner"], node["facet_kind"]) in kinds
        elif node["node_kind"] == "aspect":
            facet = inventory[node["owner"]]
            kind = kinds[facet["owner"], facet["facet_kind"]]
            assert node["aspect_kind"] in {a["id"] for a in kind["aspects"]}
    architecture = next(n for n in overview.payload["nodes"] if n["id"] == "perspective:architecture")
    assert architecture["dependencies"]
    assert all(set(dependency) == {"target"} for dependency in architecture["dependencies"])
    invalid = deepcopy(architecture)
    invalid["dependencies"][0]["accepts"] = "0.2.0"
    assert validate_payload(repository, "design-explorer-map", invalid, definition="node")
    original = deepcopy(overview.payload)
    assert "inputs" not in overview.payload
    overview.payload["provenance"]["repositories"].clear()
    overview.payload["area_order"].clear()
    overview.payload["availability"][0]["available"] = False
    architecture["dependencies"].clear()
    monkeypatch.setattr(runtime.snapshots.reader(snapshot).system_map, "discover",
                        lambda *_: pytest.fail("Repeated overview requests must reuse snapshot discovery"))
    assert request(runtime, snapshot).payload == original
    children = request(runtime, snapshot, operation="children", focus_id=architecture["id"], limit=1)
    assert children.status == 200, children.payload
    result = children.payload["result"]
    assert len(result["records"]) == 1 and result["next_cursor"]
    assert not result["complete"]
    second = request(runtime, snapshot, operation="children", focus_id=architecture["id"], limit=1, cursor=result["next_cursor"])
    assert second.status == 200 and second.payload["result"]["records"] != result["records"]
    focus = workspace_inputs.lens_pairs["subsystem-design:contributes-to-required-capability"][1]
    page = request(runtime, snapshot, operation="neighbors", focus_id=focus, direction="incoming")
    assert page.status == 200, page.payload
    assert validate_payload(repository, "design-explorer-map", page.payload) == []
    assert page.payload["area_order"] == original["area_order"]
    claims = [r["claim"] for r in page.payload["result"]["records"]]
    assert claims and all(c["target"] == focus for c in claims)
    assert {item["reference"]["id"] for item in page.payload["evidence"]} == {key for c in claims for key in c["evidence"]}
    nodes = {n["id"]: n for n in page.payload["nodes"]}
    for claim in claims:
        for endpoint in (claim["source"], claim["target"]):
            node = nodes[endpoint]
            while "owner" in node:
                node = nodes[node["owner"]]
            assert node["node_kind"] == "perspective"
        assert claim["location"] and claim["context"]
    rejected = request(runtime, snapshot, operation="children", focus_id=focus)
    assert rejected.status == 400 and rejected.payload["error"]["code"] == "invalid-request"
    runtime.reload_model()
    stale = request(runtime, snapshot)
    assert stale.status == 503 and stale.payload["error"]["code"] == "snapshot-unavailable"


def test_map_uses_packaged_navigation_order_without_definition_catalog_requests(connected_runtime, monkeypatch, repository):
    from continuous_assurance_design_explorer.features.continuous_assurance import system_map

    configured = tuple(reversed(semantic_area_order()))
    monkeypatch.setattr(system_map, "semantic_area_order", lambda: configured)
    payload = request(connected_runtime, ready(connected_runtime)["snapshot_id"]).payload
    assert payload["area_order"] == list(configured)
    assert validate_payload(repository, "design-explorer-map", payload) == []
    payload["area_order"].append(configured[0])
    assert validate_payload(repository, "design-explorer-map", payload)


@pytest.mark.parametrize("options", [
    {"operation": "bogus"}, {"operation": "children"}, {"limit": 20},
    {"operation": "focus", "focus_id": "model:system"},
    {"operation": "children", "focus_id": "perspective:architecture", "limit": 101},
    {"operation": "neighbors", "focus_id": "perspective:architecture", "direction": "reverse"},
    {"operation": "children", "focus_id": "perspective:architecture", "cursor": "broken"},
])
def test_map_rejects_unsupported_selections(connected_runtime, options):
    response = request(connected_runtime, ready(connected_runtime)["snapshot_id"], **options)
    assert response.status == 400, response.payload
    assert response.payload["error"]["code"] == "invalid-request"


def test_map_discovery_exhausts_pages_without_losing_claims_or_empty_kinds(connected_runtime, monkeypatch):
    snapshot = ready(connected_runtime)["snapshot_id"]
    reader = connected_runtime.snapshots.reader(snapshot)
    # Add one unpopulated kind at the definition boundary. The compact fixture
    # deliberately populates every maintained kind.
    definitions = deepcopy(reader.system_map.definitions)
    area = definitions["definitions"][0]
    unused = deepcopy(area["facet_kinds"][0])
    unused.update(id=area["id"].removeprefix("area:") + ":unpopulated", aspects=[])
    area["facet_kinds"].append(unused)
    monkeypatch.setattr(reader.system_map, "definitions", definitions)
    expected = request(connected_runtime, snapshot).payload
    original_query = reader.queries.access.query
    continuations = []

    def single_record(query):
        if query.cursor:
            continuations.append(query.operation)
        return original_query(replace(query, limit=1))

    monkeypatch.setattr(reader.queries.access, "query", single_record)
    del reader.system_map.overview  # Rebuild intentionally to compare page sizes.
    actual = request(connected_runtime, snapshot).payload
    assert actual == expected
    assert {"select", "connections"} <= set(continuations)
    # A definition is retained even when no matching instance was discovered.
    instances = {(n["owner"], n["facet_kind"]) for n in actual["nodes"] if n["node_kind"] == "facet"}
    assert any((k["perspective"], k["id"]) not in instances for k in actual["facet_kinds"])


def test_map_discovery_preserves_partial_inventory_and_missing_definitions(connected_runtime, monkeypatch, repository):
    snapshot = ready(connected_runtime)["snapshot_id"]
    reader = connected_runtime.snapshots.reader(snapshot)
    original_collect = reader.queries.collect

    def partial(operation, **kwargs):
        records, coverage = original_collect(operation, **kwargs)
        if operation == "select":
            return records[:1], replace(coverage, complete=False, limit_reasons=("max-work",))
        return records, coverage

    monkeypatch.setattr(reader.queries, "collect", partial)
    catalog = reader.system_map.definitions
    monkeypatch.setattr(reader.system_map, "definitions", {**catalog, "definitions": [], "diagnostics": []})
    page = request(connected_runtime, snapshot).payload
    assert validate_payload(repository, "design-explorer-map", page) == []
    assert page["nodes"] and page["claims"]
    assert not page["facet_kinds"]
    assert not any("classifications" in node for node in page["nodes"])
    assert not any("participant_labels" in node for node in page["nodes"])
    assert all(not s["inventory_complete"] and not s["definitions_complete"] for s in page["discovery"])
    assert all("max-work" in s["limit_reasons"] for s in page["discovery"])
    assert all(any(d["code"] == "corpus.area-selection-invalid"
                   and "No usable captured definition" in d["message"] for d in s["diagnostics"])
               for s in page["discovery"])


@pytest.mark.parametrize("failure", ["missing", "different-release"])
def test_map_definition_diagnostics_are_scoped_to_the_governing_release(connected_runtime, monkeypatch, failure):
    snapshot = ready(connected_runtime)["snapshot_id"]
    adapter = connected_runtime.snapshots.reader(snapshot).system_map
    catalog = adapter.definitions
    first, other = catalog["definitions"][:2]
    fault = diagnostic("corpus.area-selection-invalid", "Selected area has unusable definitions.", subject=first["id"])
    unrelated = diagnostic("corpus.area-selection-invalid", "Unrelated area diagnostic.", subject=other["id"])
    definitions = [d for d in catalog["definitions"] if d != first]
    inputs = deepcopy(catalog["inputs"])
    if failure == "different-release":
        definitions.append({**first, "version": "99.0.0"})
        inputs["areas"] = [{**a, "version": "99.0.0"} if a["id"] == first["id"] else a for a in inputs["areas"]]
    monkeypatch.setattr(adapter, "definitions", {**catalog, "inputs": inputs, "definitions": definitions, "diagnostics": [fault, unrelated]})
    page = request(connected_runtime, snapshot).payload
    perspectives = {n["id"]: n for n in page["nodes"] if n["node_kind"] == "perspective"}
    affected = next(s for s in page["discovery"] if perspectives[s["perspective"]]["area_id"] == first["id"])
    assert not affected["definitions_complete"]
    assert not any(k["perspective"] == affected["perspective"] for k in page["facet_kinds"])
    assert affected["diagnostics"] == ([fault] if failure == "missing" else [diagnostic(
        "corpus.area-selection-invalid",
        f"{first['id']} requires release {first['version']}; the captured release is 99.0.0.", subject=first["id"])])
    assert all(not s["diagnostics"] for s in page["discovery"] if s != affected)


def test_perspective_groups_follow_definition_labels_and_order_before_unknown_kinds(connected_runtime, monkeypatch):
    from continuous_assurance_design_explorer.features.continuous_assurance import reading

    runtime = connected_runtime
    snapshot = ready(runtime)["snapshot_id"]
    reader = runtime.snapshots.reader(snapshot)
    catalog = deepcopy(reader.definitions)
    definition = next(d for d in catalog["definitions"] if d["id"] == "area:domain")
    definition["facet_kinds"].reverse()
    unknown = definition["facet_kinds"].pop(0)
    for index, kind in enumerate(definition["facet_kinds"]):
        kind["label"] = f"Authored collection {index + 1}"
    monkeypatch.setattr(reader, "definitions", catalog)
    monkeypatch.setattr(reader.system_map, "definitions", catalog)
    resolutions, resolve = [], reading.resolve_definition
    def count_resolution(payload, area_id, **kwargs):
        resolutions.append((area_id, kwargs["version"]))
        return resolve(payload, area_id, **kwargs)
    monkeypatch.setattr(reading, "resolve_definition", count_resolution)
    query = urlencode({"snapshot_id": snapshot, "perspective_id": "perspective:domain"})
    result = runtime.continuous_assurance_get("/api/design-explorer/continuous-assurance/perspective", query)
    assert result.status == 200, result.payload
    expected = [(kind["id"], kind["label"]) for kind in definition["facet_kinds"]]
    assert [(group["id"], group["label"]) for group in result.payload["groups"]] == [
        *expected, (unknown["id"], structural_label(unknown["id"].split(":", 1)[-1]))]
    map_page = request(runtime, snapshot).payload
    assert [(kind["id"], kind["label"]) for kind in map_page["facet_kinds"]
            if kind["perspective"] == "perspective:domain"] == expected
    assert result.payload["complete"] and result.payload["diagnostics"] == []
    assert runtime.continuous_assurance_get("/api/design-explorer/continuous-assurance/perspective", query).payload == result.payload
    assert resolutions == [("area:domain", definition["version"])]


@pytest.mark.parametrize("failure", ["missing", "different-release"])
def test_perspective_definition_failure_is_scoped_and_keeps_captured_groups(connected_runtime, monkeypatch, failure):
    runtime = connected_runtime
    snapshot = ready(runtime)["snapshot_id"]
    reader = runtime.snapshots.reader(snapshot)
    catalog = deepcopy(reader.definitions)
    selected = next(d for d in catalog["definitions"] if d["id"] == "area:domain")
    fault = diagnostic("corpus.area-selection-invalid", "Domain definition is unavailable.", subject="area:domain")
    unrelated = diagnostic("corpus.area-selection-invalid", "Unrelated area diagnostic.", subject="area:architecture")
    catalog["diagnostics"] = [fault, unrelated]
    if failure == "missing":
        catalog["definitions"].remove(selected)
    else:
        selected["version"] = "99.0.0"
        for area in catalog["inputs"]["areas"]:
            if area["id"] == "area:domain":
                area["version"] = "99.0.0"
    monkeypatch.setattr(reader, "definitions", catalog)
    def perspective(identity):
        return runtime.continuous_assurance_get("/api/design-explorer/continuous-assurance/perspective",
            urlencode({"snapshot_id": snapshot, "perspective_id": identity}))
    result = perspective("perspective:domain")
    assert result.status == 200, result.payload
    assert result.payload["groups"] and not result.payload["complete"]
    assert all(group["label"] == structural_label(group["id"].split(":", 1)[-1]) for group in result.payload["groups"])
    assert len(result.payload["diagnostics"]) == 1
    assert result.payload["diagnostics"][0]["subject"] == "area:domain"
    assert result.payload["diagnostics"][0]["code"] == "corpus.area-selection-invalid"
    if failure == "missing":
        assert result.payload["diagnostics"] == [fault]
    else:
        assert "99.0.0" in result.payload["diagnostics"][0]["message"]
    other = perspective("perspective:architecture")
    assert other.status == 200 and other.payload["complete"] and other.payload["diagnostics"] == []


def test_map_captions_use_only_values_allowed_by_the_captured_definition(connected_runtime, monkeypatch):
    runtime = connected_runtime
    snapshot = ready(runtime)["snapshot_id"]
    reader = runtime.snapshots.reader(snapshot)
    catalog = deepcopy(reader.system_map.definitions)
    architecture = next(d for d in catalog["definitions"] if d["id"] == "area:architecture")
    participants = next(k for k in architecture["facet_kinds"] if k["id"] == "architecture:architectural-participants")
    field = next(f for a in participants["aspects"] for f in a["fields"] if f["name"] == "classifications")
    assert "internal" in field["values"]
    field["values"].remove("internal")
    monkeypatch.setattr(reader.system_map, "definitions", catalog)
    result = request(runtime, snapshot)
    assert result.status == 200, result.payload
    nodes = result.payload["nodes"]
    assert not any("participant_labels" in node for node in nodes)
    assert not any("internal" in node.get("classifications", {}).get("classifications", []) for node in nodes)
    assert any(node.get("classifications") for node in nodes), "Other declared closed fields remain visible"


def test_map_inventory_order_survives_early_cross_perspective_endpoints(connected_runtime, monkeypatch):
    # Inject a cross-Perspective connection at the query boundary while retaining
    # captured nodes and source positions from the real compiler fixture.
    snapshot = ready(connected_runtime)["snapshot_id"]
    reader = connected_runtime.snapshots.reader(snapshot)
    scopes = [s["perspective"] for s in reader.availability if s["available"]]
    origin_scope = "perspective:domain"
    target_scope = "perspective:architecture"
    assert {origin_scope, target_scope} <= set(scopes)
    origins, _ = reader.queries.collect("select", selection=GraphSelection(perspective=origin_scope, node_kind="aspect"))
    facets, _ = reader.queries.collect("select", selection=GraphSelection(perspective=target_scope, node_kind="facet"))
    aspects, _ = reader.queries.collect("select", selection=GraphSelection(perspective=target_scope, node_kind="aspect"))
    expected_facets = sorted((r["node"] for r in facets), key=source_order)
    expected_aspects = sorted((r["node"] for r in aspects), key=source_order)
    assert len(expected_facets) > 1 and len(expected_aspects) > 1
    original_collect = reader.queries.collect

    def early_connection(operation, **kwargs):
        records, result = original_collect(operation, **kwargs)
        if operation == "connections" and kwargs["identity"] == origin_scope:
            records = [*records, *({"claim": {"id": f"review:cross:{target['id']}",
                        "source": origins[0]["node"]["id"], "target": target["id"]}}
                        for target in (expected_facets[-1], expected_aspects[-1]))]
        return records, result

    monkeypatch.setattr(reader.queries, "collect", early_connection)
    page = reader.system_map.page({})
    for expected in (expected_facets, expected_aspects):
        identities = [n["id"] for n in expected]
        assert [n["id"] for n in page["nodes"] if n["id"] in identities] == identities
