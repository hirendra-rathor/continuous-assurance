"""Exercise the real shared structure policy at the Python/OPA boundary.

Synthetic complete facts stress node lookup, claim identity, and required-edge
membership under the production evaluator's process deadline. Colocated Rego
tests own small diagnostic cases and the dense duplicate-edge regression; this
suite does not qualify compilation or other integrity policies.
"""

from continuous_assurance.contract_validation.policy_runtime import (
    PolicyBinding,
    PolicyBundle,
    evaluate_bundle,
)
from continuous_assurance.repository_files import software_release
from continuous_assurance.source_models import CapturedFile, FileSelection


def test_complete_graph_with_many_nodes_claims_and_required_edges(
    repository, inputs, location
):
    def node(identity, kind, content, **fields):
        return {
            "id": identity,
            "node_kind": kind,
            "content": content,
            "location": location,
            **fields,
        }

    def edge(predicate, source, target):
        return {
            "predicate": predicate,
            "source": source,
            "target": target,
            "origin": location,
        }

    system = node("system:queue", "modeled-system", {"title": "Queue", "repositories": []})
    area = node("area:domain", "semantic-area", {"title": "Domain"})
    perspective = node(
        "perspective:domain", "perspective",
        {
            "title": "Domain", "system": system["id"], "semantic_area": area["id"],
            "version": "0.1.0",
            "depends_on": [],
        },
    )
    facet = node(
        "perspective:domain:lifecycle/work", "facet", {"title": "Work"},
        owner=perspective["id"], facet_kind="domain:lifecycle",
    )
    aspects = [
        node(
            f"perspective:domain:lifecycle/work:state-{i}", "aspect", {"terminal": False},
            owner=facet["id"], aspect_kind="domain:lifecycle:state", evidence=[],
        )
        for i in range(8192)
    ]
    claims = [
        {
            "id": f"claim:transition-{i}", "predicate": "domain:transition",
            "source": aspects[0]["id"], "target": aspect["id"],
            "conditions": [], "evidence": [], "location": location,
        }
        for i, aspect in enumerate(aspects)
    ]
    edges = [
        edge("models", perspective["id"], system["id"]),
        edge("applies", perspective["id"], area["id"]),
        edge("contains", perspective["id"], facet["id"]),
        *(edge("contains", facet["id"], aspect["id"]) for aspect in aspects),
    ]
    payload = {
        "schema": "https://hirendra-rathor.github.io/continuous-assurance/schema/graph-facts",
        "inputs": inputs,
        "complete": True,
        "nodes": [system, area, perspective, facet, *aspects],
        "claims": claims,
        "structural_edges": edges,
        "content_references": [],
        "registries": [],
    }
    directory = "contracts/continuous-assurance/validation-policy/integrity"
    sources = [
        FileSelection("repo:tooling", f"{directory}/{name}.rego")
        for name in ("structure", "facts", "versions")
    ]
    entrypoint = "data.corpus.integrity.structure.diagnostics"
    bundle = PolicyBundle(
        "corpus", software_release(), "graph",
        tuple(
            CapturedFile(source, (repository / source.path).read_bytes())
            for source in sources
        ),
        (PolicyBinding(entrypoint, sources[0]),),
        origin=sources[0],
    )
    result = evaluate_bundle(repository, bundle, payload)
    assert result.diagnostics == ()
    assert result.complete and result.completed == (entrypoint,)
