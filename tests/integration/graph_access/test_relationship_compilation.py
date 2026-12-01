"""Compiler integration preserves declared Facet claims, context, and identities.

Fresh Git corpora use the shared reader, exchange schemas, and real example
area policies. Isolated endpoint failures also have shared Rego unit coverage.
"""

from continuous_assurance.contract_validation.schemas import validate_payload
from continuous_assurance.corpus_snapshots import build_corpus
from continuous_assurance.graph_access import GraphAccess, GraphQuery


def test_facet_claim_context_survives_compilation(validation_inputs, repository):
    scenario = validation_inputs
    model = scenario.tooling / "modelers/compact/semantic-areas/architecture/semantic-model.md"
    text = model.read_text().replace(
        "| `architecture:governs` | Governs | `architecture:decision:choice` | `architecture:subsystem:responsibility-allocation` |",
        "| `architecture:governs` | Governs | `architecture:decision` | `architecture:subsystem` |",
    )
    model.write_text(text)
    facet = scenario.corpus / "architecture/decision/queue-capacity.md"
    text = facet.read_text().replace("| Key | Source |", "| Key |").replace(
        "| governs-admission | [Capacity choice](#choice) |", "| governs-admission |"
    ).replace("| Target | Conditions |", "| Target | Context | Conditions |").replace(
        "#responsibility-allocation)", ")"
    ).replace(
        "| None. | [Fictional design assumption]", "| Applies to admission; recovery is excluded. | None. | [Fictional design assumption]"
    )
    facet.write_text(text)
    scenario.commit()
    result = scenario.run()
    assert result.diagnostics == ()
    graph = result.graph_facts
    assert graph["complete"]
    assert validate_payload(repository, "graph-facts", graph) == []
    claim = graph["claims"][0]
    assert claim["source"] == "queue-system:architecture:decision/queue-capacity"
    assert claim["target"] == "queue-system:architecture:subsystem/queue"
    assert claim["context"] == "Applies to admission; recovery is excluded."
    assert claim["evidence"] == ["demo:evidence/design"]
    assert claim["id"].endswith(":relationships/governs-admission")
    build = build_corpus(scenario.selection, tooling_root=scenario.tooling)
    report = build.validation_result
    assert report["outcome"] == "pass", report["diagnostics"]
    assert report["coverage"] == "complete"
    access = GraphAccess(build.snapshot, tooling_root=scenario.tooling)
    answer = access.query(GraphQuery(access.snapshot_id, "summaries", identity=claim["source"],
                                     categories=("relationship-claim",)))
    assert answer.records == ({"category": "relationship-claim", "claim": claim},)
    assert validate_payload(repository, "graph-result", answer.to_payload()) == []
    row_line = next(i for i, line in enumerate(text.splitlines(), 1) if line.startswith("| governs-admission |"))
    assert claim["location"]["span"]["start"]["line"] == row_line
    # Layout changes update provenance without changing an authored claim key.
    facet.write_text(text.replace("## Relationships", "\n## Relationships"))
    scenario.commit()
    again = scenario.run().graph_facts["claims"][0]
    assert {k: v for k, v in claim.items() if k != "location"} == {
        k: v for k, v in again.items() if k != "location"
    }


def test_unresolved_foreign_facet_kind_is_not_a_usable_registration(compilation_inputs):
    model = compilation_inputs.tooling / "modelers/compact/semantic-areas/architecture/semantic-model.md"
    model.write_text(model.read_text().replace(
        "| `architecture:governs` | Governs | `architecture:decision:choice` | `architecture:subsystem:responsibility-allocation` |",
        "| `architecture:governs` | Governs | `architecture:decision:choice` | `domain:missing` |",
    ))
    result = compilation_inputs.run()
    assert not result.graph_facts["complete"]
    assert any(e["code"] == "corpus.kind-unregistered" and e["pointer"] == "/target_facet_kinds/0" for e in result.diagnostics)
