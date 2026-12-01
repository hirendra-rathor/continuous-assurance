"""Check facet-file ownership and membership through the validator on synthetic graphs."""

from copy import deepcopy

import pytest

from continuous_assurance.contract_validation.corpus.facet_files import (
    validate_facet_files,
)
from continuous_assurance.contract_validation.schemas import validate_payload


@pytest.fixture
def graph(inputs, location):
    def node(identity, kind, path, **fields):
        return {
            "id": identity,
            "node_kind": kind,
            "content": {},
            "location": {**deepcopy(location), "path": path},
            **fields,
        }

    perspective = node(
        "queue-system:architecture",
        "perspective",
        "architecture.md",
        content={"semantic_area": "area:architecture"},
    )
    nodes = [perspective]
    for name in ("queue", "worker"):
        facet_id = perspective["id"] + ":subsystem/" + name
        path = f"architecture/subsystem/{name}.md"
        nodes.append(
            node(
                facet_id,
                "facet",
                path,
                owner=perspective["id"],
                facet_kind="architecture:subsystem",
            )
        )
        nodes.append(
            node(
                facet_id + ":responsibility-allocation",
                "aspect",
                path,
                owner=facet_id,
                aspect_kind="architecture:subsystem:responsibility-allocation",
                evidence=[],
            )
        )
    return {
        "schema": "https://hirendra-rathor.github.io/continuous-assurance/schema/graph-facts",
        "inputs": inputs,
        "complete": True,
        "nodes": nodes,
        "claims": [],
        "content_references": [],
        "structural_edges": [],
        "registries": [],
    }


def test_same_kind_facets_use_distinct_files_and_survive_file_moves(repository, graph):
    original = deepcopy(graph)
    assert validate_facet_files(repository, graph) == []
    assert graph == original
    for node in graph["nodes"][1:3]:
        node["location"]["path"] = "relocated/architecture/subsystem/queue.md"
    assert validate_facet_files(repository, graph) == []
    assert [n["id"] for n in graph["nodes"]] == [n["id"] for n in original["nodes"]]


@pytest.mark.parametrize(
    "index,field,value,code",
    [
        (
            2,
            "owner",
            "queue-system:architecture:subsystem/missing",
            "corpus.facet-owner-invalid",
        ),
        (1, "owner", "other-system:architecture", "corpus.facet-owner-invalid"),
        (
            2,
            "id",
            "queue-system:architecture:subsystem/wrong:responsibility-allocation",
            "corpus.identity-scope-invalid",
        ),
        (2, "aspect_kind", "architecture:decision:choice", "corpus.kind-scope-invalid"),
        (
            1,
            "facet_kind",
            "domain:lifecycle",
            "corpus.kind-scope-invalid",
        ),
        (
            0,
            "content",
            {"semantic_area": "area:domain"},
            "corpus.kind-scope-invalid",
        ),
    ],
)
def test_scope_and_owner_faults_are_diagnosed(
    repository, graph, index, field, value, code
):
    graph["nodes"][index][field] = value
    errors = validate_facet_files(repository, graph)
    assert {item["code"] for item in errors} == {code}
    assert any(
        item["pointer"] == f"/nodes/{index}/{field}"
        or item["pointer"].startswith(f"/nodes/{index}/{field}/")
        for item in errors
    )
    for error in errors:
        assert (
            validate_payload(
                repository, "validation-result", error, definition="diagnostic"
            )
            == []
        )


@pytest.mark.parametrize(
    "field,value", [("path", "fragments/admission.md"), ("repository", "repo:other")]
)
def test_aspects_cannot_leave_their_facet_file(repository, graph, field, value):
    graph["nodes"][2]["location"][field] = value
    errors = validate_facet_files(repository, graph)
    assert [error["code"] for error in errors] == ["corpus.facet-file-invalid"]
    assert errors[0]["subject"] == graph["nodes"][2]["id"]


def test_a_file_cannot_combine_facets(repository, graph):
    for node in graph["nodes"][3:5]:
        node["location"]["path"] = "architecture/subsystem/queue.md"
    errors = validate_facet_files(repository, graph)
    assert {error["code"] for error in errors} == {"corpus.facet-file-invalid"}
    assert {error["subject"] for error in errors} == {
        "queue-system:architecture:subsystem/queue",
        "queue-system:architecture:subsystem/worker",
    }


def test_context_nodes_stay_outside_facet_files(repository, graph):
    graph["nodes"][0]["location"]["path"] = "architecture/subsystem/queue.md"
    assert {e["code"] for e in validate_facet_files(repository, graph)} == {
        "corpus.facet-file-invalid"
    }


@pytest.mark.parametrize(
    "duplicate_path", ["duplicate.md", "architecture/subsystem/queue.md"]
)
def test_duplicate_owner_stops_dependent_checks_and_preserves_independent_checks(
    repository, graph, duplicate_path
):
    duplicate = deepcopy(graph["nodes"][1])
    duplicate["location"]["path"] = duplicate_path
    graph["nodes"].append(duplicate)
    graph["nodes"][4]["aspect_kind"] = "architecture:decision:choice"
    original = deepcopy(graph)
    errors = validate_facet_files(repository, graph)
    assert {e["code"] for e in errors} == {
        "corpus.node-identity-duplicate",
        "corpus.facet-owner-invalid",
        "corpus.kind-scope-invalid",
    }
    assert errors == validate_facet_files(repository, graph)
    assert graph == original


def test_duplicate_declarations_do_not_hide_distinct_facets_in_one_file(
    repository, graph
):
    graph["nodes"].append(deepcopy(graph["nodes"][1]))
    for node in graph["nodes"][3:5]:
        node["location"]["path"] = "architecture/subsystem/queue.md"
    errors = validate_facet_files(repository, graph)
    assert {
        item["subject"]
        for item in errors
        if item["code"] == "corpus.facet-file-invalid"
    } == {
        "queue-system:architecture:subsystem/queue",
        "queue-system:architecture:subsystem/worker",
    }
    assert {
        item["pointer"]
        for item in errors
        if item["code"] == "corpus.node-identity-duplicate"
    } == {
        "/nodes/1/id",
        "/nodes/5/id",
    }


def test_wrong_owner_kind_is_unusable(repository, graph):
    graph["nodes"][0]["node_kind"] = "source-reference"
    assert {e["code"] for e in validate_facet_files(repository, graph)} == {
        "corpus.facet-owner-invalid"
    }


def test_unusable_graph_shape_stops_layout_checks(repository, graph):
    del graph["nodes"][0]["id"]
    graph["nodes"][2]["location"]["path"] = "fragment.md"
    errors = validate_facet_files(repository, graph)
    assert {e["code"] for e in errors} == {"corpus.schema-invalid"}


@pytest.mark.contract
@pytest.mark.parametrize("field", ["id", "owner", "facet_kind"])
def test_facets_require_identity_ownership_and_kind(repository, graph, field):
    facet = graph["nodes"][1]
    del facet[field]
    errors = validate_payload(repository, "graph-facts", facet, definition="node")
    assert [error["message"] for error in errors] == [
        f"'{field}' is a required property"
    ]
