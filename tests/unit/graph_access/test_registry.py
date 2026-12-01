"""RegistryIndex units verify definition identity, ownership, and candidate bounds.

Synthetic records isolate registry selection from compiler and Perspective state;
real capture and query-schema integration is covered in the contract suite.
"""

import pytest

from continuous_assurance.graph_access import GraphAccessError, GraphQuery
from continuous_assurance.graph_access.registry import RegistryIndex
from continuous_assurance.graph_access.traversal import QueryWork


def registry():
    return RegistryIndex([
        {"category": "predicate", "id": "shared", "description": "Universal"},
        {"category": "node-kind", "id": "shared", "description": "Node"},
        {"category": "facet-kind", "id": "unrelated-spelling:kind", "area": "area:declared"},
    ], [{"id": "area:declared"}, {"id": "area:empty"}])


def test_registry_uses_category_and_declared_ownership_without_instance_nodes():
    index = registry()
    for category in ("predicate", "node-kind"):
        assert index.focused(category, "shared", None)["category"] == category
    for area, expected in (("area:declared", ["unrelated-spelling:kind"]), ("area:empty", [])):
        selection = {"area": area}
        index.validate_selection(selection)
        result = index.query(GraphQuery("snapshot", "registry"), selection, QueryWork(10, None))
        assert [record["definition"]["id"] for record in result] == expected
    with pytest.raises(GraphAccessError, match="Unknown captured Semantic Area") as error:
        index.validate_selection({"area": "area:missing"})
    assert error.value.code == "invalid-selection"


@pytest.mark.parametrize("category,identity,area,code", [
    ("predicate", "missing", None, "identity-not-found"),
    ("aspect-kind", "shared", None, "invalid-selection"),
    ("predicate", "shared", "area:declared", "invalid-selection"),
])
def test_focused_registry_rejects_missing_or_mismatched_definitions(category, identity, area, code):
    with pytest.raises(GraphAccessError) as error:
        registry().focused(category, identity, area)
    assert error.value.code == code


def test_discovery_charges_rejected_candidates_and_focus_uses_one_lookup():
    index = registry()
    work = QueryWork(1, None)
    assert index.query(GraphQuery("snapshot", "registry", registry_category="predicate"), {}, work) == []
    assert work.used == 1 and work.reasons == {"max-work"}
    work = QueryWork(1, None)
    result = index.query(GraphQuery("snapshot", "registry", registry_category="predicate", registry_id="shared"), {}, work)
    assert len(result) == 1 and work.used == 1 and not work.reasons
    duplicate = RegistryIndex([index.records[0], index.records[0]], [])
    with pytest.raises(GraphAccessError, match="has ambiguous registrations; inspect snapshot diagnostics") as error:
        duplicate.focused("facet-kind", "unrelated-spelling:kind", None)
    assert error.value.code == "scope-unavailable"
