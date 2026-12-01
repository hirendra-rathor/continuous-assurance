"""Check Graph Access reports against bounded counts and retained inventories.

Synthetic graphs use real selection, traversal, schemas, and cursors. Compiler
and transport integration suites separately qualify authored source fidelity.
"""

from collections import Counter, defaultdict
from copy import deepcopy
from dataclasses import replace
import json

import pytest

from continuous_assurance.contract_validation.schemas import validate_payload
from continuous_assurance.graph_access import GraphAccessError, GraphQuery, GraphSelection
from continuous_assurance.graph_access.cache import QueryCache
from tests.component.graph_access.context_support import A, B, C, D, E, F, P, PRED, LOCATION, ROOT, SNAPSHOT
from tests.component.graph_access.test_connection_scope import scoped_access, reindex, pages, Q, G


@pytest.fixture
def reports(scoped_access):
    graph = scoped_access._snapshot.graph
    graph["registries"].extend([
        {"category": "node-kind", "id": kind} for kind in ("facet", "aspect", "perspective", "source-reference")
    ])
    graph["nodes"].append({"id": P + ":empty", "node_kind": "facet", "owner": P,
                           "facet_kind": "area:empty", "content": {}, "location": LOCATION})
    return reindex(scoped_access)


def report(kind, **options):
    return GraphQuery(SNAPSHOT, "report", report_kind=kind,
                      **({} if kind == "kinds" else {"identity": P}) | options)


def test_populated_kinds_reconcile_selection_without_empty_definitions(reports):
    selection = GraphSelection(perspective=P)
    inventory, _ = pages(reports, GraphQuery(SNAPSHOT, "select", selection=selection))
    records, last = pages(reports, report("kinds", selection=selection, limit=1))
    expected = Counter()
    for record in inventory:
        node = record["node"]
        expected["node-kind", node["node_kind"]] += 1
        for field in ("facet_kind", "aspect_kind"):
            if field in node:
                expected[field.replace("_", "-"), node[field]] += 1
    assert {(r["kind_category"], r["kind"]): r["count"] for r in records} == expected
    assert last.denominators == {"nodes": 6, "facets": 2, "aspects": 2}
    assert last.report_scope == {"report_kind": "kinds"} and last.measurement_complete and last.complete
    aspects = reports.query(report("kinds", selection=GraphSelection(node_kind="aspect")))
    assert aspects.denominators == {"nodes": 4, "facets": 0, "aspects": 4}


@pytest.mark.parametrize("operation", ["select", "report"])
def test_scoped_inventory_completes_and_replays_with_unrelated_nodes(reports, operation):
    reports._snapshot.graph["nodes"].extend(
        {"id": f"noise:{i}", "node_kind": "repository", "location": LOCATION} for i in range(100)
    )
    reindex(reports)
    query = GraphQuery(SNAPSHOT, operation, selection=GraphSelection(facet=F),
                       report_kind="kinds" if operation == "report" else None, max_work=3, limit=1)
    first = reports.query(query)
    assert first.next_cursor and not first.truncated
    reports._results = QueryCache(max_entries=0)
    records, last = pages(reports, query)
    assert last.complete and not last.truncated and last.total_records == len(records)
    if operation == "select":
        assert [record["node"]["id"] for record in records] == [F, A, B]
    else:
        assert last.measurement_complete and last.denominators == {"nodes": 3, "facets": 1, "aspects": 2}


@pytest.mark.parametrize("direction,source,target", [
    ("outgoing", P, Q), ("incoming", Q, P), ("both", P, P),
    ("both", Q, Q), ("both", None, None), ("both", P, Q),
])
def test_connection_counts_reconcile_directed_inventory_and_endpoint_eligibility(reports, direction, source, target):
    query = report("connections", direction=direction, source_perspective=source, target_perspective=target)
    inventory, _ = pages(reports, replace(query, operation="connections", report_kind=None))
    records, last = pages(reports, replace(query, limit=1))
    nodes = {n["id"]: n for n in reports._snapshot.graph["nodes"]}
    def facet(identity):
        node = nodes[identity]
        return identity if node["node_kind"] == "facet" else node.get("owner") if node["node_kind"] == "aspect" else None
    groups = defaultdict(list)
    for record in inventory:
        value = record.get("claim", record.get("reference", record.get("edge")))
        groups[record["category"], value.get("predicate")].append((value["source"], value["target"]))
    for row in records:
        pairs = groups.pop((row["connection_category"], row["predicate"]))
        aspect_pairs = [pair for pair in pairs if all(nodes[n]["node_kind"] == "aspect" for n in pair)]
        facet_pairs = [(facet(s), facet(t)) for s, t in pairs if facet(s) and facet(t)]
        assert row["occurrences"] == len(pairs)
        assert row["distinct_aspect_pairs"] == len(set(aspect_pairs))
        assert row["distinct_facet_pairs"] == len(set(facet_pairs))
        assert row["non_aspect_occurrences"] == len(pairs) - len(aspect_pairs)
        assert row["non_facet_occurrences"] == len(pairs) - len(facet_pairs)
    assert not groups and last.complete and last.measurement_complete
    assert last.denominators == {
        "connections": len(inventory),
        "aspect_pair_connections": sum(r["occurrences"] - r["non_aspect_occurrences"] for r in records),
        "facet_pair_connections": sum(r["occurrences"] - r["non_facet_occurrences"] for r in records),
    }
    assert last.report_scope == {"report_kind": "connections", "focus": P, "source_perspective": source,
                                "target_perspective": target, "direction": direction,
                                "categories": list(query.categories), "predicates": []}


def test_repeated_pointers_parallel_claims_and_whole_facet_endpoints(reports):
    graph = reports._snapshot.graph
    graph["nodes"].extend({"id": f"{F}:extra{i}", "node_kind": "aspect", "owner": F,
                           "aspect_kind": "area:kind:body", "content": {}, "location": LOCATION} for i in range(4))
    graph["nodes"].append({"id": G + ":extra", "node_kind": "aspect", "owner": G,
                           "aspect_kind": "area:kind:body", "content": {}, "location": LOCATION})
    sources = [n["id"] for n in graph["nodes"] if n.get("owner") == F]
    targets = [n["id"] for n in graph["nodes"] if n.get("owner") == G]
    graph["content_references"] = [{"source": s, "target": t, "pointer": "/content/references/0", "location": LOCATION}
                                    for s in sources for t in targets]
    graph["content_references"].append({**graph["content_references"][0], "pointer": "/content/references/1"})
    base = graph["claims"][1]
    graph["claims"] = [base, {**base, "id": F + ":relationships/parallel", "conditions": ["Different qualification"]},
                       {**base, "id": F + ":relationships/whole", "source": F, "target": G}]
    # Summary endpoints use the narrower Facet ID grammar. The scope fixture's
    # shortened IDs otherwise satisfy only the general graph identity grammar.
    facet_ids = {F: F + "/source", G: G + "/target"}
    for node in graph["nodes"]:
        node["id"] = facet_ids.get(node["id"], node["id"])
        if "owner" in node:
            node["owner"] = facet_ids.get(node["owner"], node["owner"])
    for claim in graph["claims"]:
        for endpoint in ("source", "target"):
            claim[endpoint] = facet_ids.get(claim[endpoint], claim[endpoint])
    reindex(reports)
    query = report("connections", source_perspective=P, target_perspective=Q,
                   categories=("content-reference", "relationship-claim"))
    result = reports.query(query)
    assert result.measurement_complete
    refs, claims = result.records
    assert (refs["occurrences"], refs["distinct_aspect_pairs"], refs["distinct_facet_pairs"]) == (19, 18, 1)
    assert (claims["occurrences"], claims["distinct_aspect_pairs"], claims["distinct_facet_pairs"],
            claims["non_aspect_occurrences"], claims["non_facet_occurrences"]) == (3, 1, 1, 1, 0)
    summaries, _ = pages(reports, GraphQuery(SNAPSHOT, "summaries", identity=P, categories=("relationship-claim",)))
    assert any(r.get("claim", {}).get("id", "").endswith("/whole") for r in summaries)
    assert sum(len(r.get("supports", [])) for r in summaries) == 2
    inventory = reports.query(replace(query, operation="connections", report_kind=None))
    assert len(json.dumps(result.to_payload())) < len(json.dumps(inventory.to_payload())) / 2


@pytest.mark.parametrize("direction", ["outgoing", "incoming", "both"])
@pytest.mark.parametrize("categories", [("relationship-claim",), ("content-reference",),
                                       ("relationship-claim", "content-reference"), ("structural",)])
def test_absence_equals_zero_matching_records_for_each_facet(reports, direction, categories):
    query = report("unconnected-facets", direction=direction, categories=categories)
    expected = []
    for facet in (F, P + ":empty"):
        inventory, last = pages(reports, replace(query, operation="connections", report_kind=None, identity=facet))
        assert last.complete
        if not inventory:
            expected.append(facet)
    rows, last = pages(reports, replace(query, limit=1))
    assert [r["facet_id"] for r in rows] == sorted(expected)
    assert last.denominators == {"facets": 2} and last.measurement_complete and last.complete
    focused = reports.query(replace(query, identity=P + ":empty"))
    assert focused.denominators == {"facets": 1} and focused.records[0]["matching_connections"] == 0


def test_absence_filters_union_predicates_and_stored_endpoint_direction(reports):
    graph = reports._snapshot.graph
    graph["content_references"] = []
    graph["claims"] = [{**graph["claims"][0], "source": C, "target": A}]
    reindex(reports)
    base = report("unconnected-facets", direction="incoming", source_perspective=Q, target_perspective=P)
    assert {r["facet_id"] for r in reports.query(base).records} == {P + ":empty"}
    refs = replace(base, categories=("content-reference",))
    assert len(reports.query(refs).records) == 2
    union = replace(refs, categories=("content-reference", "relationship-claim"))
    assert len(reports.query(union).records) == 1
    assert len(reports.query(replace(union, predicates=("depends-on",))).records) == 2
    assert len(reports.query(replace(union, direction="outgoing")).records) == 2


@pytest.mark.parametrize("kind", ["kinds", "connections", "unconnected-facets"])
def test_incomplete_measurements_never_publish_totals_or_absence(reports, kind):
    result = reports.query(report(kind, max_work=5, limit=1))
    assert not result.measurement_complete and not result.complete and result.truncated
    assert result.total_records is None and all(v is None for v in result.denominators.values())
    assert validate_payload(ROOT, "graph-result", result.to_payload()) == []
    if kind == "unconnected-facets":
        assert not result.records
    if result.next_cursor:
        _, last = pages(reports, report(kind, max_work=5, limit=1))
        assert not last.measurement_complete and last.total_records is None


@pytest.mark.parametrize("hazard", ["unavailable", "missing", "ambiguous", "unowned"])
def test_uncertain_scope_prevents_certified_absence(reports, hazard):
    graph = reports._snapshot.graph
    if hazard == "unavailable":
        reports._snapshot.availability[1]["available"] = False
    elif hazard == "missing":
        graph["nodes"] = [n for n in graph["nodes"] if n["id"] != C]
    elif hazard == "ambiguous":
        graph["nodes"].append(deepcopy(next(n for n in graph["nodes"] if n["id"] == C)))
    else:
        next(n for n in graph["nodes"] if n["id"] == C)["owner"] = "model:unknown"
    reindex(reports)
    result = reports.query(report("unconnected-facets", target_perspective=Q if hazard != "unavailable" else None))
    assert not result.measurement_complete and not result.complete and not result.truncated
    assert result.records == () and result.denominators == {"facets": None}
    counts = reports.query(report("connections"))
    assert not counts.measurement_complete and counts.total_records is None


def test_kinds_disclose_unavailable_population_and_empty_reports_are_measured(reports):
    reports._snapshot.availability[1]["available"] = False
    reindex(reports)
    partial = reports.query(report("kinds"))
    assert not partial.measurement_complete and partial.unavailable_perspectives == (Q,)
    assert partial.denominators == {"nodes": None, "facets": None, "aspects": None}
    empty = reports.query(report("connections", source_perspective=P, target_perspective=P,
                                 categories=("structural",)))
    assert empty.records == () and empty.measurement_complete and empty.complete
    assert empty.denominators == {"connections": 0, "aspect_pair_connections": 0, "facet_pair_connections": 0}


@pytest.mark.parametrize("kind", ["kinds", "connections", "unconnected-facets"])
def test_paging_replays_and_detaches_measurement_metadata(reports, kind):
    options = {"categories": ("structural",)} if kind == "unconnected-facets" else {}
    query = report(kind, limit=1, **options)
    first = reports.query(query)
    assert first.next_cursor and first.measurement_complete and not first.complete
    following = replace(query, cursor=first.next_cursor)
    expected = reports.query(following).to_payload()
    reports._results = QueryCache(max_entries=0)
    assert reports.query(following).to_payload() == expected
    first.denominators.clear()
    first.report_scope.clear()
    assert reports.query(following).to_payload() == expected
    with pytest.raises(GraphAccessError, match="cursor|continuation") as failure:
        reports.query(replace(following, max_work=9999))
    assert failure.value.code == "invalid-cursor"
    with pytest.raises(GraphAccessError) as failure:
        reports.query(replace(query, snapshot_id="00000000-0000-4000-8000-000000000002"))
    assert failure.value.code == "snapshot-mismatch"


@pytest.mark.parametrize("change", [
    {"report_kind": "unconnected-facets"}, {"source_perspective": P}, {"target_perspective": Q},
    {"direction": "incoming"}, {"categories": ("relationship-claim",)}, {"predicates": (PRED,)},
])
def test_report_cursor_rejects_changes_to_mode_or_connection_filters(reports, change):
    query = report("connections", limit=1)
    first = reports.query(query)
    assert first.next_cursor
    with pytest.raises(GraphAccessError) as failure:
        reports.query(replace(query, cursor=first.next_cursor, **change))
    assert failure.value.code == "invalid-cursor"


def test_absence_population_and_connection_inspection_share_the_work_bound(reports):
    # Find the bound that completes this fixture's connection inventory. Absence
    # must also inspect the Facet population, so it cannot finish at that bound.
    budget = next(bound for bound in range(1, 100)
                  if reports.query(report("connections", max_work=bound)).measurement_complete)
    partial = reports.query(report("unconnected-facets", max_work=budget))
    assert partial.truncated and not partial.measurement_complete and not partial.records
    complete = reports.query(report("unconnected-facets", max_work=budget * 2))
    assert complete.measurement_complete and complete.records


@pytest.mark.parametrize("change", [{"report_kind": None}, {"report_kind": "unknown"},
                                    {"report_kind": "kinds", "identity": P},
                                    {"report_kind": "kinds", "identity": None, "source_perspective": P},
                                    {"report_kind": "kinds", "identity": None, "predicates": (PRED,)},
                                    {"operation": "connections"}])
def test_report_schema_rejections(reports, change):
    with pytest.raises(GraphAccessError) as failure:
        reports.query(replace(report("connections"), **change))
    assert failure.value.code == "invalid-query"


@pytest.mark.parametrize("options,argument", [
    ({"identity": A}, "/identity"),
    ({"identity": E}, "/identity"),
    ({"identity": F + ":relationships/claim-0"}, "/identity"),
    ({"identity": None, "selection": GraphSelection(aspect=A)}, "/selection/aspect"),
    ({"identity": None, "selection": GraphSelection(perspective=P, facet=F, aspect=A)}, "/selection/aspect"),
    ({"identity": A, "selection": GraphSelection(facet=F)}, "/identity"),
])
def test_absence_rejects_non_facet_or_perspective_focus(reports, options, argument):
    with pytest.raises(GraphAccessError) as failure:
        reports.query(report("unconnected-facets", **options))
    assert failure.value.code == "invalid-selection" and failure.value.argument == argument


@pytest.mark.parametrize("field", ["source_perspective", "target_perspective"])
@pytest.mark.parametrize("value,code", [(A, "invalid-selection"), ("model:unknown", "identity-not-found"),
                                       (42, "invalid-query"), (Q, "scope-unavailable")])
def test_report_endpoint_selectors_reuse_connection_rejections(reports, field, value, code):
    reports._snapshot.availability[1]["available"] = False
    reindex(reports)
    with pytest.raises(GraphAccessError) as failure:
        reports.query(report("connections", **{field: value}))
    assert failure.value.code == code and failure.value.argument == "/" + field


def test_result_schema_rejects_totals_and_absence_on_incomplete_measurement(reports):
    payload = reports.query(report("unconnected-facets")).to_payload()
    assert validate_payload(ROOT, "graph-result", payload) == []
    payload.update(measurement_complete=False, complete=False, total_records=None, denominators={"facets": None})
    assert validate_payload(ROOT, "graph-result", payload)
    payload["records"] = []
    payload["returned_count"] = 0
    assert validate_payload(ROOT, "graph-result", payload) == []
    payload["denominators"]["facets"] = 2
    assert validate_payload(ROOT, "graph-result", payload)
