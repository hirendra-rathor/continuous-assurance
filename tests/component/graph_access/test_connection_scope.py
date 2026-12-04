"""Check endpoint Perspective selection and completion through Graph Access.

Synthetic retained topology uses real indices, schemas, paging, and cache behavior;
the compiler integration suite owns authored-source and policy fidelity.
"""

from copy import deepcopy
from dataclasses import replace

import pytest

from continuous_assurance.contract_validation.schemas import validate_payload
from continuous_assurance.graph_access import GraphAccessError, GraphQuery, GraphSelection
from continuous_assurance.graph_access.cache import QueryCache
from continuous_assurance.graph_access.index import GraphIndex, endpoints
from tests.component.graph_access.context_support import access_fixture, A, B, C, D, E, F, P, PRED, LOCATION, ROOT, SNAPSHOT


Q, G = "perspective:q", "perspective:q:kind/f"


@pytest.fixture
def scoped_access():
    access = access_fixture()
    graph = access._snapshot.graph
    graph["nodes"].extend([
        {"id": Q, "node_kind": "perspective", "content": {}, "location": LOCATION},
        {"id": G, "node_kind": "facet", "owner": Q, "facet_kind": "area:kind", "content": {}, "location": LOCATION},
    ])
    for node in graph["nodes"]:
        if node["id"] in (C, D):
            node["owner"] = G
    graph["claims"].append({**graph["claims"][0], "id": G + ":relationships/reverse", "source": C, "target": A})
    graph["structural_edges"].append({"source": P, "target": Q, "predicate": "depends-on", "origin": LOCATION})
    graph["registries"].append({"category": "predicate", "id": "depends-on"})
    graph["content_references"] = [
        {"source": source, "target": target, "pointer": "/content/references/0", "location": LOCATION}
        for source, target in ((A, C), (C, A), (B, E), (D, C))
    ]
    access._snapshot.availability.append({"perspective": Q, "available": True, "diagnostics": []})
    return reindex(access)


def reindex(access):
    access._index = GraphIndex(access._snapshot)
    access._results = QueryCache()
    return access


def request(**options):
    return GraphQuery(SNAPSHOT, "connections", **{"identity": P, "direction": "both", **options})


def pages(access, query):
    records, page = [], access.query(query)
    while True:
        assert validate_payload(ROOT, "graph-result", page.to_payload()) == []
        records.extend(page.records)
        if not page.next_cursor:
            return tuple(records), page
        page = access.query(replace(query, cursor=page.next_cursor))


@pytest.mark.parametrize("source,target,direction,categories,predicates", [
    (P, P, "both", None, None),
    (P, Q, "outgoing", None, None),
    (Q, P, "incoming", None, None),
    (P, Q, "incoming", None, None),
    (P, Q, "both", ("relationship-claim",), (PRED,)),
    (P, Q, "both", ("content-reference",), None),
    (P, Q, "outgoing", ("structural",), ("depends-on",)),
    (None, Q, "both", None, None),
    (P, None, "both", None, None),
    (P, Q, "both", ("content-reference",), (PRED,)),
])
def test_scoped_pages_equal_filtered_complete_inventory(scoped_access, source, target, direction, categories, predicates):
    base = request(direction=direction, categories=categories, predicates=predicates)
    inventory, full = pages(scoped_access, base)
    assert full.complete
    # Independently stated fixture membership, including evidence shared by claims.
    owners = {P: {P}, F: {P}, A: {P}, B: {P}, Q: {Q}, G: {Q}, C: {Q}, D: {Q}, E: {P, Q}}
    expected = tuple(r for r in inventory if
                     (source is None or source in owners[endpoints(r)[0]]) and
                     (target is None or target in owners[endpoints(r)[1]]))
    query = replace(base, source_perspective=source, target_perspective=target, limit=1)
    records, last = pages(scoped_access, query)
    assert records == expected and last.complete and last.total_records == len(expected)
    assert last.connection_scope == {"focus": P, "source_perspective": source, "target_perspective": target,
                                     "direction": direction, "categories": list(base.categories),
                                     "predicates": list(base.predicates)}


def test_same_perspective_and_whole_facet_endpoints_use_ownership_not_id_prefixes(scoped_access):
    # C and D keep their original IDs but belong to Q through their Facet.
    claim = scoped_access._snapshot.graph["claims"][0]
    claim.update(source=G, target=D)
    reindex(scoped_access)
    records, last = pages(scoped_access, request(identity=Q, source_perspective=Q, target_perspective=Q))
    assert {r["category"] for r in records} == {"relationship-claim", "content-reference"}
    assert next(r["claim"] for r in records if r["category"] == "relationship-claim") == claim
    assert last.complete


def test_selected_scopes_survive_empty_result_and_selection_focus(scoped_access):
    query = request(identity=None, selection=GraphSelection(perspective=P), source_perspective=Q,
                    target_perspective=Q, categories=("relationship-claim",))
    result = scoped_access.query(query)
    assert result.complete and result.records == () and result.nodes == {} and result.total_records == 0
    assert result.connection_scope["focus"] == P and result.perspectives == (P, Q)
    result.connection_scope["categories"].clear()
    assert scoped_access.query(query).connection_scope["categories"] == ["relationship-claim"]


def test_bounds_charge_filtered_candidates_and_continuation_preserves_incompleteness(scoped_access):
    query = request(source_perspective=P, target_perspective=Q, max_work=5, limit=1)
    first = scoped_access.query(query)
    assert first.next_cursor and first.truncated and first.total_records is None
    records, last = pages(scoped_access, query)
    assert records and not last.complete and last.total_records is None and last.limit_reasons == ("max-work",)
    empty = scoped_access.query(replace(query, source_perspective=Q, target_perspective=Q, max_work=2))
    assert not empty.records and not empty.complete and empty.truncated and empty.total_records is None
    assert empty.connection_scope["source_perspective"] == Q


@pytest.mark.parametrize("change", [{"source_perspective": Q}, {"target_perspective": P},
                                    {"source_perspective": None}, {"direction": "outgoing"}])
def test_cursor_binds_endpoint_filters_and_replays_after_eviction(scoped_access, change):
    query = request(source_perspective=P, target_perspective=Q, limit=1)
    first = scoped_access.query(query)
    assert first.next_cursor
    following = replace(query, cursor=first.next_cursor)
    expected = scoped_access.query(following).to_payload()
    scoped_access._results = QueryCache(max_entries=0)
    assert scoped_access.query(following).to_payload() == expected
    with pytest.raises(GraphAccessError) as failure:
        scoped_access.query(replace(following, **change))
    assert failure.value.code == "invalid-cursor"


@pytest.mark.parametrize("field", ["source_perspective", "target_perspective"])
@pytest.mark.parametrize("value,code", [("model:unknown", "identity-not-found"), (A, "invalid-selection"),
                                      (42, "invalid-query")])
def test_endpoint_selector_rejections_identify_the_field(scoped_access, field, value, code):
    with pytest.raises(GraphAccessError) as failure:
        scoped_access.query(request(**{field: value}))
    assert failure.value.code == code and failure.value.argument == "/" + field


@pytest.mark.parametrize("field", ["source_perspective", "target_perspective"])
@pytest.mark.parametrize("identity", [G, C])
def test_wrong_kind_selector_rejects_before_scope_availability(scoped_access, field, identity):
    scoped_access._snapshot.availability[1]["available"] = False
    reindex(scoped_access)
    assert identity not in scoped_access._index.visible
    with pytest.raises(GraphAccessError) as failure:
        scoped_access.query(request(**{field: identity}))
    assert failure.value.code == "invalid-selection" and failure.value.argument == "/" + field


@pytest.mark.parametrize("retained", [True, False])
def test_unavailable_selector_rejects_even_without_a_retained_node(scoped_access, retained):
    unavailable = scoped_access._snapshot.availability[1]
    unavailable.update(available=False, diagnostics=[{"code": "corpus.test-unavailable", "message": "Preparation failed."}])
    if not retained:
        scoped_access._snapshot.graph["nodes"] = [n for n in scoped_access._snapshot.graph["nodes"] if n["id"] != Q]
    reindex(scoped_access)
    with pytest.raises(GraphAccessError) as failure:
        scoped_access.query(request(target_perspective=Q))
    assert failure.value.code == "scope-unavailable" and failure.value.argument == "/target_perspective"
    assert Q in str(failure.value) and failure.value.diagnostics == tuple(unavailable["diagnostics"])


def test_known_out_of_scope_unavailability_does_not_contaminate_selected_result(scoped_access):
    scoped_access._snapshot.availability[1]["available"] = False
    reindex(scoped_access)
    broad = scoped_access.query(request())
    assert not broad.complete and broad.unavailable_perspectives == (Q,)
    scoped = scoped_access.query(request(source_perspective=P, target_perspective=P))
    assert scoped.complete and not scoped.unavailable_perspectives and scoped.total_records == 2


@pytest.mark.parametrize("hazard,code", [("missing", "corpus.graph-reference-unresolved"),
                                       ("ambiguous", "corpus.graph-identity-conflict"),
                                       ("unowned", "corpus.graph-scope-unavailable")])
def test_potentially_relevant_unknown_membership_prevents_complete_empty(scoped_access, hazard, code):
    graph = scoped_access._snapshot.graph
    if hazard == "missing":
        graph["nodes"] = [n for n in graph["nodes"] if n["id"] != C]
    elif hazard == "ambiguous":
        graph["nodes"].append(deepcopy(next(n for n in graph["nodes"] if n["id"] == C)))
    else:
        next(n for n in graph["nodes"] if n["id"] == C)["owner"] = "model:unknown"
    reindex(scoped_access)
    result = scoped_access.query(request(identity=A, source_perspective=P, target_perspective=Q))
    assert result.records == () and not result.complete and not result.truncated and result.total_records is None
    assert code in {d["code"] for d in result.diagnostics}
    excluded = scoped_access.query(request(identity=A, source_perspective=Q, target_perspective=Q, direction="outgoing"))
    assert excluded.complete and not excluded.records and not excluded.diagnostics
