"""Native reference-projection unit checks use schema-shaped synthetic graphs.

These cases cover correspondence and aggregation without Markdown or policies;
integration tests exercise captured coordinates, schema prerequisites, and OPA.
"""

from copy import deepcopy

import pytest

from continuous_assurance.contract_validation.corpus.content_references import content_reference_errors


@pytest.fixture
def reference_graph(location):
    return {"complete": True, "nodes": [
        {"id": "demo:source", "content": {"a/b~c": [{"$ref": "demo:target"}]}, "location": location},
    ], "content_references": [
        {"source": "demo:source", "target": "demo:target", "pointer": "/content/a~1b~0c/0", "location": deepcopy(location)},
    ]}


def test_reference_correspondence_uses_canonical_pointers(reference_graph):
    assert content_reference_errors(reference_graph) == []
    reference_graph["complete"] = False
    reference_graph["content_references"].clear()
    assert content_reference_errors(reference_graph) == []


@pytest.mark.parametrize("hazard,message", [
    ("missing", "must project every"), ("duplicate", "must occur once"),
    ("target", "must match the typed reference"), ("pointer", "must match the typed reference"),
    ("file", "source node's captured file"), ("source", "one unambiguous source"),
    ("ambiguous", "one unambiguous source"),
])
def test_reference_projection_rejects_inconsistent_records(reference_graph, hazard, message):
    reference = reference_graph["content_references"][0]
    if hazard == "missing":
        reference_graph["content_references"].clear()
    elif hazard == "duplicate":
        reference_graph["content_references"].append(deepcopy(reference))
    elif hazard == "ambiguous":
        reference_graph["nodes"].append(deepcopy(reference_graph["nodes"][0]))
    elif hazard == "file":
        reference["location"]["path"] = "unrelated.md"
    else:
        reference[hazard] = "/content/absent" if hazard == "pointer" else "demo:other"
    errors = content_reference_errors(reference_graph)
    assert {e["code"] for e in errors} == {"corpus.graph-structure-invalid"}
    assert any(message in e["message"] for e in errors)


def test_reference_projection_aggregates_independent_faults(reference_graph):
    reference = reference_graph["content_references"][0]
    reference.update(target="demo:other", pointer="/content/absent")
    reference["location"]["path"] = "unrelated.md"
    errors = content_reference_errors(reference_graph)
    assert len(errors) == 3  # Wrong correspondence, wrong source file, and missing projection.
