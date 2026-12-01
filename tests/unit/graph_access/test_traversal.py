"""Graph Access algorithm units use synthetic topology without policy evaluation.

Cycles, diamonds, multiple owners, and missing scopes test index and traversal
bounds. The contract integration suite supplies validated real snapshots.
"""

from types import SimpleNamespace

import pytest

from continuous_assurance.graph_access import GraphAccessError, GraphQuery
from continuous_assurance.graph_access.access import GraphAccess
from continuous_assurance.graph_access.index import GraphIndex
from continuous_assurance.graph_access.selection import selected_nodes
from continuous_assurance.graph_access.summaries import summarize
from continuous_assurance.graph_access.traversal import QueryWork, connections, walk


def topology(edges, contains=()):
    nodes = [{"id": "p", "node_kind": "perspective", "content": {}},
             {"id": "f", "node_kind": "facet", "owner": "p", "facet_kind": "a:f"}]
    nodes += [{"id": name, "node_kind": "aspect", "owner": "f"} for name in "abcd"]
    graph = {"nodes": nodes, "claims": [], "registries": [], "content_references": [],
             "structural_edges": ([{"source": a, "target": b, "predicate": "depends-on"} for a, b in edges]
                 + [{"source": a, "target": b, "predicate": "contains"} for a, b in contains])}
    snapshot = SimpleNamespace(graph=graph, inputs={}, availability=[
        {"perspective": "p", "available": True, "diagnostics": []},
    ])
    return GraphIndex(snapshot)


def test_diamond_paths_keep_alternatives_and_cycles_do_not_repeat_nodes():
    index = topology([("a", "b"), ("a", "c"), ("b", "d"), ("c", "d"), ("d", "a")])
    query = GraphQuery("snapshot", "paths", identity="a", target="d")
    work = QueryWork(100, index)
    paths = walk(index, "a", query, work)
    assert {tuple(path["nodes"]) for path in paths} == {("a", "b", "d"), ("a", "c", "d")}
    assert not work.reasons
    query = GraphQuery("snapshot", "paths", identity="a", target="p", direction="both")
    work = QueryWork(100, index)
    assert walk(index, "a", query, work) == []
    assert work.used < 100 and not work.reasons


def test_dependency_walk_retains_both_sides_of_a_diamond():
    index = topology([("a", "b"), ("a", "c"), ("b", "d"), ("c", "d")])
    work = QueryWork(100, index)
    records = walk(index, "a", GraphQuery("snapshot", "dependencies"), work, dependencies=True)
    assert {(r["edge"]["source"], r["edge"]["target"]) for r in records} == {
        ("a", "b"), ("a", "c"), ("b", "d"), ("c", "d"),
    }
    assert not work.reasons


@pytest.mark.parametrize("operation", ["paths", "dependencies"])
def test_depth_and_work_limits_distinguish_truncation_from_exhaustion(operation):
    index = topology([("a", "b"), ("b", "c"), ("c", "d")])
    work = QueryWork(100, index)
    query = GraphQuery("snapshot", operation, target="d" if operation == "paths" else None, max_depth=2)
    walk(index, "a", query, work, dependencies=operation == "dependencies")
    assert work.reasons == {"max-depth"}
    work = QueryWork(1, index)
    walk(index, "a", query, work, dependencies=operation == "dependencies")
    assert work.used == 1 and work.reasons == {"max-work"}
    work = QueryWork(100, index)
    walk(index, "c", query, work, dependencies=operation == "dependencies")
    assert not work.reasons


def test_containment_connections_are_deduplicated_and_work_is_bounded():
    index = topology([("a", "b"), ("b", "c"), ("c", "a")])
    query = GraphQuery("snapshot", "connections", direction="both")
    work = QueryWork(100, index)
    records = connections(index, "f", query, work)
    assert len(records) == 3
    work = QueryWork(2, index)
    connections(index, "f", query, work)
    assert work.used == 2 and work.reasons == {"max-work"}
    work = QueryWork(100, index)
    assert not connections(index, "f", GraphQuery("snapshot", "connections", categories=("relationship-claim",)), work)


def test_shared_node_filters_cannot_join_unrelated_system_and_area_axes():
    graph = {"nodes": [
        {"id": "s1", "node_kind": "modeled-system", "content": {"repositories": ["r"]}},
        {"id": "s2", "node_kind": "modeled-system", "content": {"repositories": ["r"]}},
        {"id": "r", "node_kind": "repository"},
        {"id": "p1", "node_kind": "perspective", "content": {"system": "s1", "semantic_area": "x"}},
        {"id": "p2", "node_kind": "perspective", "content": {"system": "s2", "semantic_area": "y"}},
    ], "claims": [], "content_references": [], "registries": [], "structural_edges": [
        {"source": "p1", "target": "s1", "predicate": "models"},
        {"source": "p2", "target": "s2", "predicate": "models"},
        {"source": "r", "target": "s1", "predicate": "provides-source-for"},
        {"source": "r", "target": "s2", "predicate": "provides-source-for"},
    ]}
    for available in (True, False):
        index = GraphIndex(SimpleNamespace(graph=graph, inputs={}, availability=[
            {"perspective": "p1", "available": available}, {"perspective": "p2", "available": True},
        ]))
        assert index.matches("r", {"repository": "r", "system": "s1", "area": "x"}) == available
        assert not index.matches("r", {"repository": "r", "system": "s1", "area": "y"})
        assert index.matches("r", {"repository": "r", "system": "s1", "area": "x"}, available_only=False)
        work = QueryWork(3, index)
        selected = list(selected_nodes(index, {"repository": "r", "system": "s1", "area": "x"}, work))
        assert selected == (["p1", "r", "s1"] if available else [])
        assert work.used == 3 and not work.reasons
        assert work.unavailable == (set() if available else {"p1"})
        work = QueryWork(3, index)
        assert list(selected_nodes(index, {"repository": "r", "system": "s1", "area": "y"}, work)) == []
        assert work.used == 3 and not work.reasons and not work.unavailable


def test_selection_retains_all_available_owners_and_their_diagnostics():
    from continuous_assurance.diagnostics import diagnostic

    retained = diagnostic("corpus.example", "Retained owner evidence.")
    graph = {"nodes": [
        {"id": "area", "node_kind": "semantic-area", "content": {"title": "Shared area"}},
        *({"id": f"p{i}", "node_kind": "perspective", "content": {
            "system": f"s{i}", "semantic_area": "area"}} for i in (1, 2)),
    ], "claims": [], "content_references": [], "registries": [], "structural_edges": [
        {"source": f"p{i}", "target": "area", "predicate": "applies"} for i in (1, 2)
    ]}
    index = GraphIndex(SimpleNamespace(graph=graph, inputs={}, availability=[
        {"perspective": "p1", "available": True, "diagnostics": []},
        {"perspective": "p2", "available": True, "diagnostics": [retained]},
    ]))
    access = object.__new__(GraphAccess)
    access._index, access._content = index, None
    selection = {"system": "s1", "node_kind": "semantic-area"}
    result, _ = access._execute(GraphQuery("snapshot", "select"), selection)
    assert [record["node"]["id"] for record in result.records] == ["area"]
    assert result.perspectives == ("p1", "p2") and result.diagnostics == (retained,)
    assert not result.incomplete
    # Search describes selected participations, even when a match has other owners.
    result, _ = access._execute(GraphQuery("snapshot", "search", text="shared"), selection)
    assert [record["identity"] for record in result.records] == ["area"]
    assert result.perspectives == ("p1",) and result.diagnostics == ()


def test_facet_rollups_preserve_authored_facet_claims_and_support_details():
    index = topology([])
    authored = {"category": "relationship-claim", "claim": {
        "id": "claim", "source": "f", "target": "f", "predicate": "a:related",
        "context": "Only this context", "conditions": ["when ready"], "evidence": ["source"],
    }}
    first = {"category": "relationship-claim", "claim": {
        **authored["claim"], "id": "first", "source": "a", "target": "b",
    }}
    second = {"category": "relationship-claim", "claim": {
        **first["claim"], "id": "second", "source": "c",
    }}
    records = summarize(index, [authored, first, second])
    assert authored in records
    derived = next(r for r in records if r["category"] == "derived")
    assert derived["count"] == 2
    assert derived["supports"] == [first, second]


def test_ambiguous_identity_is_rejected_instead_of_selecting_a_declaration():
    index = topology([])
    index.ambiguous.add("a")
    with pytest.raises(GraphAccessError) as error:
        index.record("a")
    assert error.value.code == "scope-unavailable"


@pytest.mark.parametrize("edges", [
    [("a", "b"), ("b", "a")],
    [("a", "b"), ("b", "c"), ("c", "a")],
    [("a", "b"), ("b", "c"), ("c", "d"), ("d", "b")],
])
@pytest.mark.parametrize("direction", ["outgoing", "incoming", "both"])
def test_dependency_collection_keeps_cycle_edges_and_terminates(edges, direction):
    index = topology(edges)
    work = QueryWork(100, index)
    query = GraphQuery("snapshot", "dependencies", max_depth=8, direction=direction)
    records = walk(index, "b", query, work, dependencies=True)
    expected = set(edges)
    # Start inside the cycle; outgoing traversal need not reach an upstream tail.
    if direction == "outgoing" and len(edges) == 4:
        expected.remove(("a", "b"))
    assert {(r["edge"]["source"], r["edge"]["target"]) for r in records} == expected
    assert not work.reasons and work.used < 100


@pytest.mark.parametrize("direction,edge", [("outgoing", ("a", "b")), ("incoming", ("b", "a"))])
def test_connections_account_for_both_endpoints(direction, edge):
    index = topology([edge])
    index.owners["b"] = {"p2"}
    index.availability["p2"] = {"available": False, "diagnostics": []}
    index.visible.remove("b")
    work = QueryWork(100, index)
    assert connections(index, "a", GraphQuery("snapshot", "connections", direction=direction), work) == []
    assert work.scopes == {"p"} and work.unavailable == {"p2"}
    index.owners["a"] = {"p3"}
    index.availability["p3"] = {"available": False, "diagnostics": []}
    index.visible.remove("a")
    work = QueryWork(100, index)
    connections(index, "a", GraphQuery("snapshot", "connections", direction=direction), work)
    assert work.unavailable == {"p2", "p3"}


@pytest.mark.parametrize("hazard,code", [("unowned", "corpus.graph-scope-unavailable"),
                                       ("ambiguous", "corpus.graph-identity-conflict"),
                                       ("missing", "corpus.graph-reference-unresolved")])
def test_connections_report_unclassifiable_endpoints(hazard, code):
    index = topology([("a", "b")])
    index.owners["b"].clear()
    index.visible.remove("b")
    if hazard != "unowned":
        del index.nodes["b"], index.owners["b"]
    if hazard == "ambiguous":
        index.ambiguous.add("b")
    work = QueryWork(100, index)
    assert connections(index, "a", GraphQuery("snapshot", "connections"), work) == []
    assert {d["code"] for d in work.diagnostics["b"]} == {code}
    assert not work.reasons


def test_invalid_evidence_edges_do_not_confer_perspective_availability():
    snapshot = SimpleNamespace()
    snapshot.graph = {"nodes": [
        {"id": "p1", "node_kind": "perspective", "content": {}},
        {"id": "p2", "node_kind": "perspective", "content": {}},
    ], "structural_edges": [{"predicate": "grounded-by", "source": "p1", "target": "p2"}],
        "claims": [], "registries": [], "content_references": []}
    snapshot.availability = [{"perspective": "p1", "available": True}]
    snapshot.inputs = {}
    index = GraphIndex(snapshot)
    assert index.owners["p2"] == {"p2"} and "p2" not in index.visible
    with pytest.raises(GraphAccessError) as error:
        index.require_node("p2")
    assert error.value.code == "scope-unavailable"
    assert error.value.diagnostics[0]["code"] == "corpus.graph-scope-unavailable"


@pytest.mark.parametrize("selection,incomplete", [({}, True), ({"node_kind": "repository"}, True),
    ({"node_kind": "aspect"}, False), ({"perspective": "p"}, False)])
def test_unowned_repository_only_affects_selections_that_may_include_it(selection, incomplete):
    index = topology([])
    index.nodes["extra"] = {"id": "extra", "node_kind": "repository"}
    index.owners["extra"] = set()
    index.local_axes["extra"] = {"node_kind": {"repository"}}
    index.node_ids = (*index.node_ids, "extra")
    access = object.__new__(GraphAccess)
    access._index = index
    result, _ = access._execute(GraphQuery("snapshot", "select"), selection)
    assert result.incomplete is incomplete
    assert bool(result.diagnostics) is incomplete
    if incomplete:
        assert result.diagnostics[0]["code"] == "corpus.graph-scope-unavailable"


def selection_index(*, unrelated=0, missing_availability=False):
    """Supply owned, shared, and uncited context nodes for selection budgets."""
    location = {"repository": "capture", "path": "corpus-context.yaml"}
    graph = {"nodes": [
        {"id": "r", "node_kind": "repository"},
        {"id": "s", "node_kind": "modeled-system", "content": {"repositories": ["r"]}},
        {"id": "area", "node_kind": "semantic-area"},
        {"id": "p", "node_kind": "perspective", "location": location,
         "content": {"system": "s", "semantic_area": "area"}},
        {"id": "f", "node_kind": "facet", "owner": "p", "facet_kind": "area:f", "location": location},
        {"id": "a", "node_kind": "aspect", "owner": "f", "aspect_kind": "area:f:a", "location": location},
        {"id": "e", "node_kind": "source-reference",
         "location": {**location, "path": "source-references.yaml"}},
        {"id": "other", "node_kind": "perspective", "content": {}},
        {"id": "other:f", "node_kind": "facet", "owner": "other", "location": location},
        *({"id": f"noise:{i}", "node_kind": "aspect", "owner": "other:f", "location": location}
          for i in range(unrelated)),
    ], "claims": [], "registries": [], "content_references": [], "structural_edges": [
        {"source": "p", "target": "s", "predicate": "models"},
        {"source": "p", "target": "area", "predicate": "applies"},
        {"source": "r", "target": "s", "predicate": "provides-source-for"},
    ]}
    availability = [{"perspective": p, "available": True, "diagnostics": []} for p in ("p", "other")]
    if missing_availability:
        graph["nodes"].extend([
            {"id": "missing", "node_kind": "perspective", "content": {"system": "s", "semantic_area": "area"}},
            {"id": "missing:f", "node_kind": "facet", "owner": "missing"},
        ])
    return GraphIndex(SimpleNamespace(graph=graph, inputs={"systems": [location]}, availability=availability))


@pytest.mark.parametrize("selection,expected", [
    ({"aspect": "a"}, ["a"]),
    ({"facet": "f"}, ["a", "f"]),
    *[({field: value}, ["a", "area", "e", "f", "p", "r", "s"])
      for field, value in (("perspective", "p"), ("system", "s"), ("area", "area"), ("repository", "r"))],
])
@pytest.mark.parametrize("unrelated", [0, 100])
def test_concrete_selection_spends_work_only_on_its_indexed_population(selection, expected, unrelated):
    index = selection_index(unrelated=unrelated)
    work = QueryWork(len(expected), index)
    assert list(selected_nodes(index, selection, work)) == expected
    assert work.used == len(expected) and not work.reasons
    assert work.scopes == {"p"} and not work.unavailable and not work.diagnostics


def test_concrete_selection_still_charges_rejected_kind_candidates():
    index = selection_index(unrelated=100)
    selection = {"facet": "f", "node_kind": "facet"}
    work = QueryWork(1, index)
    assert list(selected_nodes(index, selection, work)) == []
    assert work.used == 1 and work.reasons == {"max-work"}
    work = QueryWork(2, index)
    assert list(selected_nodes(index, selection, work)) == ["f"]
    assert work.used == 2 and not work.reasons


def test_concrete_candidates_retain_relevant_missing_availability_diagnostics():
    index = selection_index(unrelated=100, missing_availability=True)
    work = QueryWork(9, index)
    assert list(selected_nodes(index, {"system": "s"}, work)) == ["a", "area", "e", "f", "p", "r", "s"]
    assert work.used == 9 and not work.reasons
    assert work.unavailable == {"missing"}
    assert set(work.diagnostics) == {"missing", "missing:f"}
    assert {d["code"] for ds in work.diagnostics.values() for d in ds} == {"corpus.graph-scope-unavailable"}
