"""Synthetic retained graph for context assembly and MCP projection unit tests.

The fixture uses real query validation and graph indices without compiler or
policy execution. Contract integration tests qualify those upstream boundaries.
"""

from pathlib import Path
from types import SimpleNamespace

from continuous_assurance.contract_validation.schemas import schema_validator
from continuous_assurance.graph_access import GraphAccess
from continuous_assurance.graph_access.index import GraphIndex
from continuous_assurance.graph_access.knowledge import KnowledgeIndex
from continuous_assurance.graph_access.registry import RegistryIndex


ROOT = Path(__file__).resolve().parents[3]
SNAPSHOT = "00000000-0000-4000-8000-000000000001"
A, B, C, D = (f"perspective:p:kind/f:{name}" for name in "abcd")
F, P, E, PRED = "perspective:p:kind/f", "perspective:p", "model:evidence", "area:relates"
LOCATION = {"repository": "repo:corpus", "path": "model.md",
            "span": {"start": {"line": 1, "column": 1}, "end": {"line": 2, "column": 1}}}


def access_fixture(*, facet_endpoint=False, unavailable=False, text_size=10):
    def node(identity, kind, **kwargs):
        return {"id": identity, "node_kind": kind, "content": {}, "location": LOCATION, **kwargs}

    def aspect(identity):
        return node(identity, "aspect", owner=F, aspect_kind="area:kind:body", evidence=[E], content={
            name: {"_type": "string", "_name": name, "_heading": name, "_text": text, "_location": LOCATION}
            for name, text in {"body": identity + " é " * text_size,
                               "qualifications": "Applies only after approval; no conformance claim."}.items()})

    nodes = [node(P, "perspective"), node(F, "facet", owner=P, facet_kind="area:kind"),
             *(aspect(identity) for identity in (A, B, C, D)),
             node(E, "source-reference", content={"title": "Evidence", "uri": "https://example.test/source", "revision": "a" * 40})]
    claims = [{"id": f"{F}:relationships/claim-{number}", "source": source, "target": target,
               "predicate": PRED, "context": "An authored relation, not a temporal sequence.",
               "conditions": ["After approval"], "evidence": [E], "location": LOCATION}
              for number, (source, target) in enumerate(((A, B), (A, F if facet_endpoint else C), (B, D)))]
    definitions = [{"id": PRED, "category": "predicate", "description": "Relates the supplied subjects.",
                    "source_kinds": ["aspect"], "target_kinds": ["aspect"], "location": LOCATION}]
    availability = [{"perspective": P, "available": True, "diagnostics": []}]
    if unavailable:
        nodes += [node("perspective:missing", "perspective"), node("perspective:missing:kind/f", "facet", owner="perspective:missing", facet_kind="area:kind")]
        next(value for value in nodes if value["id"] == C)["owner"] = "perspective:missing:kind/f"
        availability += [{"perspective": "perspective:missing", "available": False, "diagnostics": []}]
    snapshot = SimpleNamespace(id=SNAPSHOT, graph={"nodes": nodes, "claims": claims,
        "structural_edges": [], "content_references": [], "registries": definitions}, inputs={}, availability=availability)
    access = GraphAccess.__new__(GraphAccess)
    access._snapshot = snapshot
    access._index = GraphIndex(snapshot)
    access._validator = schema_validator(ROOT, "graph-query")
    access._registry = RegistryIndex(definitions, [])
    access._content = SimpleNamespace(excerpt=lambda _: "Authored reference excerpt.")
    access._knowledge = KnowledgeIndex({"definitions": [{"facet_kinds": [{"aspects": [
        {"id": "area:kind:body", "fields": [{"name": name, "type": "string"} for name in ("body", "qualifications")]}
    ]}]}]}, [])
    return access
