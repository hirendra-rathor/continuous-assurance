"""Exercise bounded resolution and integrity checks on graph page metadata.

Synthetic records exercise shared topology rules, including both connection
representations. Real snapshot availability and source fidelity belong to the
Graph Access integration suites; these tests do not run compiler policies.
"""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from continuous_assurance.graph_access import GraphAccessError, GraphQueryResult
from continuous_assurance.graph_access.result_graph import (
    core_connection, graph_nodes, validate_graph_page,
)


def page():
    nodes = {
        "model:a": {"id": "model:a", "node_kind": "aspect", "owner": "model:f", "aspect_kind": "area:facet:aspect",
                    "content": {}, "heading": {"text": "First aspect"}},
        "model:b": {"id": "model:b", "node_kind": "aspect", "owner": "model:g", "aspect_kind": "other:facet:aspect",
                    "content": {}},
        "model:f": {"id": "model:f", "node_kind": "facet", "owner": "perspective:p", "facet_kind": "area:facet",
                    "content": {"title": "First facet"}},
        "model:g": {"id": "model:g", "node_kind": "facet", "owner": "perspective:q", "facet_kind": "other:facet",
                    "content": {"title": "Other facet"}},
    }
    claim = {"category": "relationship-claim", "claim": {"id": "model:claim", "source": "model:a",
        "target": "model:b", "predicate": "area:relates", "context": "Only while open",
        "conditions": ["when ready"], "evidence": ["model:evidence"]}}
    path = {"category": "path", "nodes": ["model:b", "model:a"],
            "directions": ["incoming"], "connections": [claim]}
    group = {"category": "derived", "derivation": "facet-connections", "source": "model:f", "target": "model:g",
             "connection_category": "relationship-claim", "predicate": "area:relates",
             "count": 1, "support_offset": 1, "total_supports": 3, "supports": [claim]}
    return nodes, [claim, path, group]


def test_metadata_deduplicates_only_returned_endpoints_and_facet_owners():
    nodes, records = page()
    nodes["model:later-page"] = {"content": {"title": "Not returned"}}
    reads = []
    def read(identity):
        reads.append(identity)
        return nodes[identity]
    actual = graph_nodes(SimpleNamespace(require_node=read), records)
    assert sorted(reads) == sorted(set(nodes) - {"model:later-page"}) and len(reads) == 4
    assert actual["model:a"]["label"] == "First aspect"
    assert actual["model:b"]["label"] == "model:b"
    assert actual["model:f"]["label"] == "First facet"
    assert actual["model:g"]["label"] == "Other facet"
    assert all("content" not in value for value in actual.values())
    result = GraphQueryResult("snapshot", "connections", {}, tuple(records), (), (), (),
                              False, False, (), "cursor", nodes=actual)
    result.nodes["model:f"]["label"] = "Caller change"
    assert actual["model:f"]["label"] == "First facet"
    assert nodes["model:f"]["content"]["title"] == "First facet"


@pytest.mark.parametrize("category", ["node", "registry", "content", "markdown", "document-fact", "provenance", "match", None])
def test_nonconnection_pages_never_resolve_graph_metadata(category):
    def forbidden(identity):
        raise AssertionError("This response must not look up graph nodes")
    records = [] if category is None else [{"category": category}]
    assert graph_nodes(SimpleNamespace(require_node=forbidden), records) == {}


@pytest.mark.parametrize("direction", ["incoming", "outgoing"])
@pytest.mark.parametrize("category", ["relationship-claim", "content-reference", "structural"])
def test_connection_categories_and_directions_share_topology_rules(category, direction):
    nodes, records = page()
    wrapper = {"relationship-claim": "claim", "structural": "edge", "content-reference": "reference"}[category]
    edge = {"source": "model:a", "target": "model:b"}
    record = {"category": category, wrapper: edge}
    members = ["model:a", "model:b"] if direction == "outgoing" else ["model:b", "model:a"]
    path = {"category": "path", "nodes": members, "directions": [direction], "connections": [record]}
    assert set(graph_nodes(SimpleNamespace(require_node=nodes.__getitem__), [path])) == set(nodes)


@pytest.mark.parametrize("hazard", ["missing-endpoint", "wrong-id", "missing-owner", "wrong-owner-kind",
    "extra-node", "path-length", "path-cycle", "path-direction", "support-count", "support-offset",
    "support-total", "support-category", "support-predicate", "support-endpoint", "rollup-endpoint-kind",
    "whole-facet-support", "owner-label"])
@pytest.mark.parametrize("flat", [False, True])
def test_invalid_page_metadata_fails_before_delivery(hazard, flat):
    source_nodes, records = page()
    nodes = graph_nodes(SimpleNamespace(require_node=source_nodes.__getitem__), records)
    records = [deepcopy(record) for record in records]
    if flat:
        def flatten(record):
            if record["category"] == "relationship-claim":
                return {"category": record["category"], **record["claim"]}
            nested = "connections" if record["category"] == "path" else "supports"
            return {**record, nested: [flatten(item) for item in record[nested]]}
        records = [flatten(record) for record in records]
    connection = (lambda record: record) if flat else core_connection
    _, path, group = records
    support = connection(group["supports"][0])
    if hazard == "missing-endpoint":
        del nodes["model:b"]
    elif hazard == "wrong-id":
        nodes["model:a"]["id"] = "model:b"
    elif hazard == "missing-owner":
        del nodes["model:f"]
    elif hazard == "wrong-owner-kind":
        nodes["model:f"]["node_kind"] = "perspective"
    elif hazard == "extra-node":
        nodes["model:extra"] = {"node_kind": "repository"}
    elif hazard == "path-length":
        path["directions"] = []
    elif hazard == "path-cycle":
        path["nodes"] = ["model:a", "model:a"]
    elif hazard == "path-direction":
        path["directions"] = ["outgoing"]
    elif hazard == "support-count":
        group["count"] = 2
    elif hazard == "support-offset":
        group["support_offset"] = -1
    elif hazard == "support-total":
        group["total_supports"] = 1
    elif hazard == "support-category":
        group["connection_category"] = "content-reference"
    elif hazard == "support-predicate":
        group["predicate"] = "area:other"
    elif hazard == "support-endpoint":
        support["source"], support["target"] = support["target"], support["source"]
    elif hazard == "rollup-endpoint-kind":
        group["target"] = "model:b"
    elif hazard == "whole-facet-support":
        support.update(source="model:f", target="model:g")
    elif hazard == "owner-label":
        nodes["model:a"]["owner_label"] = "Wrong label"
    with pytest.raises((ValueError, KeyError)):
        validate_graph_page(records, nodes, connection=connection)


def test_inconsistent_retained_page_reports_invalid_snapshot():
    nodes, records = page()
    del nodes["model:f"]
    with pytest.raises(GraphAccessError) as failure:
        graph_nodes(SimpleNamespace(require_node=nodes.__getitem__), records)
    assert failure.value.code == "invalid-snapshot"


@pytest.mark.parametrize("hazard,message", [
    ("reference-kind", "Source Reference node"),
    ("consumer-kind", "Aspect evidence consumer"),
])
@pytest.mark.parametrize("flat", [False, True])
def test_file_evidence_rejects_wrong_endpoint_kinds(hazard, message, flat):
    source_nodes, _ = page()
    source_nodes["model:evidence"] = {"id": "model:evidence", "node_kind": "source-reference", "content": {}}
    record = {"category": "file-evidence", "source_reference": {"id": "model:evidence"},
              "consumer_kind": "aspect", "consumer_id": "model:a", "support": {
                  "category": "structural", "edge": {"source": "model:a", "target": "model:evidence",
                                                       "predicate": "grounded-by"}}}
    nodes = graph_nodes(SimpleNamespace(require_node=source_nodes.__getitem__), [record])
    if hazard == "reference-kind":
        nodes["model:evidence"]["node_kind"] = "repository"
        source_nodes["model:evidence"]["node_kind"] = "repository"
    else:
        record["consumer_id"] = "model:f"
    if not flat:
        with pytest.raises(GraphAccessError) as failure:
            graph_nodes(SimpleNamespace(require_node=source_nodes.__getitem__), [record])
        assert failure.value.code == "invalid-snapshot"
    else:
        record["support"] = {"category": "structural", **record["support"]["edge"]}
    with pytest.raises(ValueError, match=message):
        validate_graph_page([record], nodes, connection=(lambda r: r) if flat else core_connection)
