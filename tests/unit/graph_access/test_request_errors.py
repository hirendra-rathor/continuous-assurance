"""Graph Access query units check fail-fast diagnostics and adapter context.

Real query schemas exercise shape rejection before any graph work; controlled
indices isolate field attribution while preserving shared diagnostic payloads.
"""

from pathlib import Path
from types import SimpleNamespace

import pytest

from continuous_assurance.contract_validation.schemas import schema_validator
from continuous_assurance.graph_access import GraphAccessError, GraphQuery, GraphSelection
from continuous_assurance.graph_access.access import GraphAccess
from continuous_assurance.graph_access.index import GraphIndex


@pytest.mark.parametrize("options,argument,phrase", [
    ({"selection": GraphSelection(repository="https://example.test/private")}, "/selection/repository", "canonical identity"),
    ({"limit": 0}, "/limit", "at least 1"),
    ({"operation": "registry", "identity": "demo:focus"}, "/identity", "not accepted"),
])
def test_normalized_query_errors_do_not_expose_patterns_or_request(options, argument, phrase):
    access = object.__new__(GraphAccess)
    access._validator = schema_validator(Path(__file__).resolve().parents[3], "graph-query")
    query = GraphQuery(**{"snapshot_id": "00000000-0000-4000-8000-000000000000", "operation": "select", **options})
    with pytest.raises(GraphAccessError) as failure:
        access._request(query)
    error = failure.value
    assert error.code == "invalid-query" and error.argument == argument
    assert phrase in str(error) and "private" not in str(error)
    assert set(error.to_payload()) == {"code", "message", "diagnostics"}
    assert error.__cause__ is not None


def test_selection_rejection_retains_diagnostics_and_identifies_argument():
    diagnostic = {"code": "corpus.graph-reference-unresolved", "message": "Missing retained node"}
    def missing(_):
        raise GraphAccessError("identity-not-found", "Missing repository", [diagnostic])
    index = SimpleNamespace(require_node=missing)
    with pytest.raises(GraphAccessError) as failure:
        GraphIndex.validate_selection(index, {"repository": "repo:missing"})
    assert failure.value.argument == "/selection/repository"
    assert failure.value.to_payload()["diagnostics"] == [diagnostic]


@pytest.mark.parametrize("in_unavailable_scope,code", [(False, "invalid-selection"), (True, "scope-unavailable")])
@pytest.mark.parametrize("explicit,argument", [(True, "/identity"), (False, "/selection/facet")])
def test_focus_outside_selected_available_scope_identifies_its_argument(in_unavailable_scope, code, explicit, argument):
    access = object.__new__(GraphAccess)
    access._index = SimpleNamespace(
        record=lambda identity: {"category": "node", "node": {"node_kind": "facet"}},
        matches=lambda identity, selection, available_only=True: in_unavailable_scope and not available_only,
    )
    query = GraphQuery(snapshot_id="retained", operation="lookup", identity="demo:facet" if explicit else None)
    with pytest.raises(GraphAccessError) as failure:
        access._focus(query, {} if explicit else {"facet": "demo:facet"})
    assert failure.value.code == code and failure.value.argument == argument
