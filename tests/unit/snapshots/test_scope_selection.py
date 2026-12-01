"""Unit-test deterministic graph selection before scoped semantic validation.

These deliberately malformed ownership chains isolate record selection. Shared
integration tests own the real policies and final Perspective availability.
"""

from copy import deepcopy
from itertools import permutations
from types import SimpleNamespace

from continuous_assurance.corpus_snapshots.availability import _graph_scope


def test_invalid_ownership_chains_do_not_depend_on_node_order():
    nodes = [
        {"id": "p:one", "node_kind": "perspective"},
        {"id": "p:facet", "node_kind": "facet", "owner": "p:one"},
        {"id": "p:invalid-facet", "node_kind": "facet", "owner": "p:facet"},
        {"id": "p:aspect", "node_kind": "aspect", "owner": "p:facet"},
        {"id": "p:invalid-aspect", "node_kind": "aspect", "owner": "p:aspect"},
    ]
    for order in permutations(nodes):
        graph = {"complete": False, "inputs": {"areas": []}, "registries": [],
                 "nodes": list(order), "claims": [],
                 "content_references": [
                     {"source": "p:aspect", "target": "p:invalid-aspect"},
                     {"source": "p:invalid-aspect", "target": "p:aspect"},
                 ],
                 "structural_edges": [{"source": "p:facet", "target": "p:invalid-facet"}]}
        original = deepcopy(graph)
        selected = _graph_scope(graph, {"p:one"}, SimpleNamespace(area_owners={}))
        assert {node["id"] for node in selected["nodes"]} == {"p:one", "p:facet", "p:aspect"}
        # Invalid outgoing references stay visible to validation.
        assert selected["structural_edges"] == graph["structural_edges"]
        assert selected["content_references"] == [graph["content_references"][0]]
        assert graph == original
