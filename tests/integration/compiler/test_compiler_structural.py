"""Structural-edge failures retain usable siblings and authored origins."""

from copy import deepcopy

import pytest
from tools.yaml_loader import load_yaml
import yaml

from continuous_assurance.corpus_compiler.structural import StructuralEdges


@pytest.mark.parametrize(
    "field", ["repositories", "perspective_dependencies", "area_dependencies"]
)
def test_duplicate_structural_fields_leave_a_partial_graph(compilation_inputs, field):
    scenario = compilation_inputs
    if field == "area_dependencies":
        path = scenario.tooling / "modelers/compact/semantic-areas/architecture/manifest.yaml"
        value = load_yaml(path)
        value["dependencies"].append(deepcopy(value["dependencies"][0]))
        code = "corpus.structural-field-invalid"
    else:
        path = scenario.corpus / "corpus-context.yaml"
        value = load_yaml(path)
        values = (
            value["modeled_system"][0]["repositories"]
            if field == "repositories"
            else value["perspective"][0]["depends_on"]
        )
        values.append(deepcopy(values[0]))
        code = (
            "corpus.schema-invalid"
            if field in {"repositories", "perspective_dependencies"}
            else "corpus.context-invalid"
        )
    path.write_text(yaml.safe_dump(value, sort_keys=False))
    if field != "area_dependencies":
        scenario.commit()
    result = scenario.run()
    graph = result.graph_facts
    assert graph is not None and not graph["complete"]
    faults = [d for d in result.diagnostics if d["code"] == code]
    assert faults, result.diagnostics
    assert all(d["location"]["path"].endswith(path.name) for d in faults)
    triples = [
        (e["predicate"], e["source"], e["target"]) for e in graph["structural_edges"]
    ]
    assert len(triples) == len(set(triples))
    if field == "area_dependencies":
        assert faults[0]["pointer"] == "/dependencies/1"
        assert len(triples) == 18


def test_area_edge_schema_failure_retains_graph_and_manifest_location(
    compilation_inputs,
):
    scenario = compilation_inputs
    # Evolve the graph boundary independently of the area-manifest shape.
    path = (
        scenario.tooling
        / "contracts/continuous-assurance/schemas/graph-facts.schema.yaml"
    )
    schema = load_yaml(path)
    schema["$defs"]["structuralEdge"]["allOf"].append(
        {
            "if": {"properties": {"source": {"const": "area:architecture"}}},
            "then": {"properties": {"accepts": {"const": "2.0.0"}}},
        }
    )
    path.write_text(yaml.safe_dump(schema))
    result = scenario.run()
    assert result.graph_facts is not None and not result.graph_facts["complete"]
    (fault,) = result.diagnostics
    assert fault["code"] == "corpus.structural-field-invalid"
    assert fault["subject"] == "area:architecture"
    assert fault["location"]["path"] == "architecture/manifest.yaml"
    assert fault["pointer"] == "/dependencies/0"
    assert len(result.graph_facts["structural_edges"]) == 17


def test_builder_rejects_duplicate_evidence_and_conflicting_dependency_ranges(
    repository, location
):
    builder = StructuralEdges(repository)
    node = {
        "id": "demo:aspect",
        "node_kind": "aspect",
        "owner": "demo:facet",
        "content": {},
        "evidence": ["demo:evidence", "demo:evidence"],
        "location": location,
    }
    builder.from_node(node)
    builder.dependencies(
        {**node, "id": "area:downstream", "node_kind": "semantic-area"},
        [
            {"target": "area:upstream", "accepts": "0.1.0"},
            {"target": "area:upstream", "accepts": "0.2.0"},
        ],
        "/dependencies",
    )
    assert len(builder.edges) == 3
    assert [d["pointer"] for d in builder.errors] == ["/evidence/1", "/dependencies/1"]
    assert builder.references[-1].pointer == "/dependencies/0/target"
