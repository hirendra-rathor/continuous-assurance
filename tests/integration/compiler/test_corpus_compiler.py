"""C1–C8: exercise captured structural Markdown through the graph consumers."""

from copy import deepcopy
from dataclasses import replace

from continuous_assurance.corpus_compiler import (
    compilation_selection,
    compile_corpus,
    compile_sources,
)
from continuous_assurance.corpus_markdown import parse_sources
from continuous_assurance.source_models import FileSelection
from continuous_assurance.corpus_sources import load_sources
from continuous_assurance.contract_validation.corpus.facet_files import (
    validate_facet_files,
)
from continuous_assurance.contract_validation.schemas import validate_payload
from continuous_assurance.diagnostics import canonical_json


def test_complete_projection_preserves_declared_knowledge(
    compilation_inputs, repository, evaluate_policy
):
    result = compilation_inputs.run()
    assert result.diagnostics == ()
    graph = result.graph_facts
    assert graph["complete"]
    assert validate_payload(repository, "graph-facts", graph) == []
    assert validate_facet_files(repository, graph) == []
    assert evaluate_policy("architecture", "graph", graph) == []
    assert evaluate_policy("domain", "graph", graph) == []
    nodes = {n["id"]: n for n in graph["nodes"]}
    assert len(nodes) == 15
    assert {n["node_kind"] for n in nodes.values()} == {
        "semantic-area",
        "repository",
        "modeled-system",
        "perspective",
        "source-reference",
        "facet",
        "aspect",
    }
    lifecycle = "queue-system:domain:lifecycle/work-retry"
    transition = nodes[lifecycle + ":transition"]
    assert set(transition["content"]) == {"from", "to", "trigger"}
    assert transition["content"]["from"]["_value"] == {"$ref": lifecycle + ":state"}
    assert transition["content"]["to"]["_value"] == {"$ref": lifecycle + ":state"}
    assert (
        transition["content"]["trigger"]["_text"]
        == "A retry request keeps the work waiting for another processing attempt."
    )
    assert nodes[lifecycle + ":state"]["content"]["terminal"]["_value"] is False
    choice = nodes["queue-system:architecture:decision/queue-capacity:choice"]
    assert (
        choice["content"]["rationale"]["_rows"][0]["operational-consideration"]
        == "Overload"
    )
    assert all("explanation" not in n for n in nodes.values())
    allocation = nodes[
        "queue-system:architecture:subsystem/queue:responsibility-allocation"
    ]
    assert len(allocation["content"]["responsibilities"]["_rows"]) == 2
    assert allocation["content"]["responsibilities"]["_rows"][0][
        "selected-or-required-by"
    ] == {"$ref": choice["id"]}
    assert len(graph["claims"]) == 1
    claim = graph["claims"][0]
    assert {k: v for k, v in claim.items() if k != "location"} == {
        "id": "queue-system:architecture:decision/queue-capacity:relationships/governs-admission",
        "predicate": "architecture:governs",
        "source": choice["id"],
        "target": allocation["id"],
        "conditions": [],
        "evidence": ["demo:evidence/design"],
    }
    text = (
        compilation_inputs.corpus / "architecture/decision/queue-capacity.md"
    ).read_text()
    assert claim["location"]["span"]["start"]["line"] == next(
        i
        for i, line in enumerate(text.splitlines(), 1)
        if line.startswith("| governs-admission |")
    )
    edges = {
        (e["predicate"], e["source"], e["target"]) for e in graph["structural_edges"]
    }
    assert len(edges) == len(graph["structural_edges"]) == 18
    assert ("contains", lifecycle, transition["id"]) in edges
    assert ("provides-source-for", "repo:corpus", "demo:queue-system") in edges
    assert {
        e["source"]: e.get("accepts")
        for e in graph["structural_edges"]
        if e["predicate"] == "depends-on"
    } == {
        "area:architecture": "0.2.1",
        "queue-system:architecture": None,
    }
    registry = {(r["category"], r["id"]): r for r in graph["registries"]}
    assert len(registry) == 24
    assert registry["value-set", "architecture:decision-disposition"]["values"] == [
        "candidate",
        "adopted",
        "superseded",
    ]
    assert [
        (p["source_kind"], p["target_kind"])
        for p in registry["predicate", "contains"]["endpoint_pairs"]
    ] == [("facet", "aspect"), ("perspective", "facet")]
    assert all("origin" in e for e in graph["structural_edges"])
    assert registry["facet-kind", "architecture:decision"]["label"] == "Decisions"
    assert registry["aspect-kind", "architecture:decision:choice"]["description"]
    assert registry["predicate", "architecture:governs"]["outgoing_count"]
    contains = registry["predicate", "contains"]
    assert [pair["description"] for pair in contains["endpoint_pairs"]] == [
        "The Aspect belongs to the Facet.", "The Facet belongs to the Perspective."]
    assert "description" not in contains and "area" not in contains
    assert "cross_perspective" not in contains
    assert registry["node-kind", "facet"]["description"]
    assert not any("template" in n["location"]["path"] for n in graph["nodes"])


def test_repeated_discovery_and_captured_bytes_are_stable(compilation_inputs):
    scenario = compilation_inputs
    loaded = load_sources(
        compilation_selection(scenario.selection), tooling_root=scenario.tooling
    )
    facts, errors = parse_sources(loaded)
    first = compile_sources(
        loaded, facts, tooling_root=scenario.tooling, diagnostics=errors
    )
    before = deepcopy(facts)
    second = compile_corpus(
        scenario.selection,
        tooling_root=scenario.tooling,
    )
    assert canonical_json(first.graph_facts) == canonical_json(second.graph_facts)
    (scenario.corpus / "corpus-context.yaml").write_text("namespace: changed\n")
    (scenario.tooling / "modelers/compact/semantic-areas/architecture/semantic-model.md").write_text(
        "# Changed model\n"
    )
    third = compile_sources(loaded, facts, tooling_root=scenario.tooling)
    assert canonical_json(third.graph_facts) == canonical_json(first.graph_facts)
    assert third.diagnostics == first.diagnostics == ()
    third.graph_facts["nodes"][0]["content"]["title"] = "Caller edit"
    third.graph_facts["registries"][0]["location"]["span"]["start"]["line"] = 999
    assert facts == before and third.source_facts == before


def test_moving_whole_system_root_preserves_ids_and_updates_locations(
    compilation_inputs,
):
    scenario = compilation_inputs
    first = scenario.run().graph_facts
    (scenario.corpus / "systems/queue").mkdir(parents=True)
    for source in ["architecture", "domain", "corpus-context.yaml", "source.yaml", "source-references.yaml"]:
        scenario.git("mv", source, "systems/queue/")
    scenario.commit()
    scenario.selection = replace(
        scenario.selection,
        systems=(FileSelection("repo:corpus", "systems/queue/corpus-context.yaml"),),
    )
    second = scenario.run().graph_facts
    assert first["complete"] and second["complete"]
    assert [n["id"] for n in first["nodes"]] == [n["id"] for n in second["nodes"]]
    assert all(
        n["location"]["path"].startswith("systems/queue/")
        for n in second["nodes"]
        if n["location"]["repository"] == "repo:corpus"
    )


def test_validity_is_separate_from_compilation(compilation_inputs, evaluate_policy):
    scenario = compilation_inputs
    scenario.edit(
        "domain/lifecycle/work-retry.md", "\nfalse\n", "\ntrue\n"
    )
    result = scenario.run()
    assert result.graph_facts["complete"] and result.diagnostics == ()
    assert any(
        d["code"] == "domain.transition-invalid"
        for d in evaluate_policy("domain", "graph", result.graph_facts)
    )


def test_wrong_claim_kind_is_rejected_during_structural_decoding(compilation_inputs):
    compilation_inputs.edit(
        "architecture/decision/queue-capacity.md",
        "#responsibility-allocation)",
        "#boundary)",
    )
    result = compilation_inputs.run()
    assert not result.graph_facts["complete"] and result.graph_facts["claims"] == []
    assert any(
        d["code"] == "corpus.reference-kind-invalid" and d["pointer"] == "/target"
        for d in result.diagnostics
    )
