"""Exercise selection, assembly, budgets, and continuation through context queries.

Synthetic retained graphs isolate retrieval from compilation and policy checks;
the contract integration suite verifies real captured values and schema fidelity.
"""

from dataclasses import replace
from copy import deepcopy
import json

import pytest

from continuous_assurance.graph_access import GraphAccessError, GraphQuery
from continuous_assurance.graph_access.context import ContextAssembly
from continuous_assurance.graph_access.index import GraphIndex
from tests.component.graph_access.context_support import A, B, C, D, E, F, LOCATION, PRED, SNAPSHOT, access_fixture


def query(**kwargs):
    return GraphQuery(SNAPSHOT, "context", identities=(A,), **kwargs)


def test_context_deduplicates_direct_support_without_traversing_endpoint_connections():
    access = access_fixture()
    result = access.query(query(include_provenance=True))
    assert result.complete and result.total_records == 2
    assert set(result.nodes) == {A, B, C, F} and D not in result.nodes
    assert "content" not in result.nodes[F]
    assert set(result.evidence) == {E} and set(result.predicates) == {PRED}
    for record in result.records:
        original = access._index.claims[record["claim"]["id"]][0]
        assert record["claim"] == original
    assert result.nodes[A] == access._index.nodes[A]
    assert set(result.provenance) == {A, B, C, E, *(r["claim"]["id"] for r in result.records)}
    assert set(access.knowledge_context(result)) == {A, B, C}
    result.nodes[A]["content"].clear()
    result.evidence.clear()
    assert access.query(query()).nodes[A]["content"] and access.query(query()).evidence


def test_selected_claims_are_exact_and_actual_facet_endpoints_include_owned_aspects():
    access = access_fixture(facet_endpoint=True)
    claim = f"{F}:relationships/claim-1"
    request = GraphQuery(SNAPSHOT, "context", identities=(claim,))
    result = access.query(request)
    assert [r["claim"]["id"] for r in result.records] == [claim]
    assert set(result.nodes) == {A, B, C, D, F}
    assert all("content" in node for node in result.nodes.values())
    assert result.provenance is None
    assert access.query(replace(request, limit=1)).complete
    # Replacing a request must not mistake a newly supplied filter for omission.
    with pytest.raises(GraphAccessError, match="connection filters"):
        access.query(replace(request, direction="both"))


def test_multiple_aspects_share_claims_and_empty_connections_retain_selected_content():
    access = access_fixture()
    result = access.query(GraphQuery(SNAPSHOT, "context", identities=(A, B)))
    assert result.total_records == 3
    assert len({r["claim"]["id"] for r in result.records}) == 3
    result = access.query(GraphQuery(SNAPSHOT, "context", identities=(D,), direction="outgoing"))
    assert result.complete and result.records == () and result.total_records == 0
    assert set(result.nodes) == {D, F} and set(result.evidence) == {E}


def test_context_defaults_include_typed_references_and_filters_preserve_direction():
    access = access_fixture()
    reference = {"source": D, "target": A, "pointer": "/content/body/_value", "location": LOCATION}
    access._snapshot.graph["content_references"].append(reference)
    access._index = GraphIndex(access._snapshot)
    result = access.query(query())
    record = next(record for record in result.records if record["category"] == "content-reference")
    assert record == {"category": "content-reference", "reference": reference, "context": "Authored reference excerpt."}
    assert D in result.nodes
    incoming = access.query(query(direction="incoming", categories=("content-reference",)))
    assert incoming.records == (record,) and set(incoming.nodes) == {A, D, F}
    assert incoming.predicates == {} and set(incoming.evidence) == {E}
    filtered = access.query(query(predicates=(PRED,)))
    assert len(filtered.records) == 2 and all(record["category"] == "relationship-claim" for record in filtered.records)
    assert D not in filtered.nodes


@pytest.mark.parametrize("identities,options,code,argument", [
    (("model:absent",), {}, "identity-not-found", "/identities/0"),
    ((F,), {}, "invalid-selection", "/identities/0"),
    ((A, f"{F}:relationships/claim-0"), {}, "invalid-selection", "/identities"),
    ((f"{F}:relationships/claim-0",), {"direction": "both"}, "invalid-query", "/direction"),
    ((f"{F}:relationships/claim-0",), {"predicates": ()}, "invalid-query", "/predicates"),
    ((f"{F}:relationships/claim-0",), {"categories": ("relationship-claim",)}, "invalid-query", "/categories"),
])
def test_context_rejections_identify_the_supplied_argument(identities, options, code, argument):
    with pytest.raises(GraphAccessError) as error:
        access_fixture().query(GraphQuery(SNAPSHOT, "context", identities=identities, **options))
    assert error.value.code == code and error.value.argument == argument


@pytest.mark.parametrize("options", [
    {"identities": ()}, {"identities": (A, A)}, {"identities": tuple(f"model:{i}" for i in range(21))},
    {"identity": A}, {"detail": "full"}, {"max_response_bytes": 1023},
    {"max_response_bytes": 1048577}, {"max_response_bytes": True}, {"include_provenance": 1},
])
def test_context_rejects_unsupported_shapes_and_bounds(options):
    with pytest.raises(GraphAccessError) as error:
        access_fixture().query(GraphQuery(SNAPSHOT, "context", **({"identities": (A,)} | options)))
    assert error.value.code == "invalid-query"


def test_work_and_availability_limits_never_emit_partial_context_units():
    access = access_fixture(unavailable=True)
    result = access.query(query())
    assert not result.complete and result.total_records is None
    assert result.unavailable_perspectives == ("perspective:missing",)
    assert [r["claim"]["target"] for r in result.records] == [B]
    assert C not in result.nodes
    with pytest.raises(GraphAccessError) as error:
        access.query(GraphQuery(SNAPSHOT, "context", identities=(C,)))
    assert error.value.code == "scope-unavailable"
    result = access.query(query(max_work=1))
    assert result.truncated and result.limit_reasons == ("max-work",)
    assert result.records == () and result.nodes == {} and result.total_records is None
    assert result.diagnostics[0]["code"] == "corpus.context-selection-incomplete"


def test_byte_and_record_pages_replay_without_extending_computation_or_losing_records():
    access = access_fixture(text_size=100)
    request = query(limit=1)
    first = access.query(request)
    assert first.next_cursor and not first.truncated
    cap = len(json.dumps(first.to_payload()).encode())
    request = query(max_response_bytes=cap)
    first = access.query(request)
    second = access.query(replace(request, cursor=first.next_cursor))
    assert len(first.records) == 1
    assert second.complete and second.offset == 1
    assert [r["claim"]["target"] for page in (first, second) for r in page.records] == [B, C]
    assert all(len(json.dumps(page.to_payload()).encode()) <= cap for page in (first, second))
    with pytest.raises(GraphAccessError) as error:
        access.query(replace(request, max_work=100, cursor=first.next_cursor))
    assert error.value.code == "invalid-cursor"
    with pytest.raises(GraphAccessError) as error:
        access.query(replace(request, snapshot_id="00000000-0000-4000-8000-000000000002"))
    assert error.value.code == "snapshot-mismatch"


def test_oversized_context_fails_with_recovery_identity_instead_of_shortening_text():
    with pytest.raises(GraphAccessError) as error:
        access_fixture(text_size=500).query(query(max_response_bytes=1024))
    assert error.value.code == "response-too-large"
    assert error.value.argument == "/max_response_bytes"
    assert error.value.diagnostics[0]["subject"] == A


def test_missing_predicate_and_wrong_evidence_kind_cannot_be_omitted():
    access = access_fixture()
    access._registry.by_key.clear()
    with pytest.raises(GraphAccessError) as error:
        access.query(query())
    assert error.value.code == "invalid-snapshot"
    access = access_fixture()
    access._index.nodes[E]["node_kind"] = "repository"
    with pytest.raises(GraphAccessError) as error:
        access.query(query())
    assert error.value.code == "invalid-snapshot"


@pytest.mark.parametrize("fault", ["content", "node-identity", "definition", "evidence", "provenance", "extra-node"])
def test_core_rejects_inconsistent_context_before_consumer_measurement(monkeypatch, fault):
    access = access_fixture()
    assemble = ContextAssembly.unit

    def faulty_unit(self, *args, **kwargs):
        unit = deepcopy(assemble(self, *args, **kwargs))
        if fault == "content" and B in unit.nodes:
            del unit.nodes[B]["content"]
        elif fault == "node-identity" and B in unit.nodes:
            unit.nodes[B]["id"] = "model:wrong"
        elif fault in {"definition", "evidence", "provenance"}:
            getattr(unit, {"definition": "predicates"}.get(fault, fault)).clear()
        elif fault == "extra-node":
            unit.nodes["model:unrelated"] = {"id": "model:unrelated", "node_kind": "perspective"}
        return unit

    monkeypatch.setattr(ContextAssembly, "unit", faulty_unit)
    measured = []
    with pytest.raises(GraphAccessError) as error:
        access.query(query(include_provenance=True), measure=lambda page: measured.append(page) or 0)
    assert error.value.code == "invalid-snapshot"
    assert "inconsistent knowledge or support" in str(error.value)
    assert measured == []


def test_facet_context_expands_owned_aspects_without_promoting_other_owned_nodes():
    access = access_fixture(facet_endpoint=True)
    access._index.nodes[E]["owner"] = F
    access._index = GraphIndex(access._snapshot)
    assert E in access._index.descendants(F) and E in access._index.visible
    result = access.query(GraphQuery(SNAPSHOT, "context", identities=(f"{F}:relationships/claim-1",)))
    assert result.complete and set(result.nodes) == {A, B, C, D, F}
    assert set(result.evidence) == {E}
    # The typed inventory retains ambiguous Aspects so they make the unit
    # unavailable instead of silently disappearing from a complete Facet.
    access._snapshot.graph["nodes"].append(deepcopy(access._index.nodes[B]))
    access._index = GraphIndex(access._snapshot)
    result = access.query(GraphQuery(SNAPSHOT, "context", identities=(f"{F}:relationships/claim-1",)))
    assert not result.complete and result.records == () and result.nodes == {}


def test_ambiguous_context_predicate_does_not_address_a_registry_query_argument():
    access = access_fixture()
    access._registry.by_key["predicate", PRED] *= 2
    with pytest.raises(GraphAccessError) as error:
        access.query(query())
    assert error.value.code == "scope-unavailable" and error.value.argument is None
    assert PRED in str(error.value) and "ambiguous" in str(error.value)


def test_consumer_measurement_rejects_operations_without_a_response_byte_bound():
    with pytest.raises(GraphAccessError) as error:
        access_fixture().query(GraphQuery(SNAPSHOT, "connections", identity=A), measure=lambda _: 0)
    assert error.value.code == "invalid-query" and error.value.argument == "/operation"
