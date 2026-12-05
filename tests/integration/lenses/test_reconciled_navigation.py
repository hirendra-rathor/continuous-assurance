"""Qualify compact-model navigation with real compiler and Rego snapshots.

These integration cases preserve direction, Perspective filters, independently
qualified support pages, and incomplete answers when a consumer is unavailable.
Package suites own compact semantics; Design Explorer covers the same reading path.
"""

from dataclasses import replace

import pytest

from continuous_assurance.contract_validation.schemas import validate_payload
from continuous_assurance.corpus_lenses import LensQuery, LensService
from continuous_assurance.corpus_snapshots import build_corpus
from continuous_assurance.graph_access import GraphAccess, GraphQuery
from tests.integration.lenses.compact_support import (
    NAVIGATION_PAIRS, endpoint, owning_facet, compact_inputs, navigation_inputs,
    REALIZATION_PREDICATES, VERIFICATION_PREDICATES,
)


@pytest.fixture
def navigation_access(navigation_inputs):
    inputs = navigation_inputs
    build = build_corpus(inputs.selection, tooling_root=inputs.tooling)
    assert build.validation_result["outcome"] == "pass", build.validation_result["diagnostics"]
    assert build.validation_result["coverage"] == "complete"
    return build.snapshot, GraphAccess(build.snapshot, tooling_root=inputs.tooling)


def test_incoming_paths_and_rollups_preserve_every_compact_claim(navigation_access, repository):
    snapshot, access = navigation_access
    nodes = {node["id"]: node for node in snapshot.graph["nodes"]}
    for claim in snapshot.graph["claims"]:
        source, target = claim["source"], claim["target"]
        result = access.query(GraphQuery(snapshot.id, "connections", identity=target,
            direction="incoming", categories=("relationship-claim",), predicates=(claim["predicate"],),
            source_perspective=nodes[owning_facet(nodes[source])]["owner"],
            target_perspective=nodes[owning_facet(nodes[target])]["owner"]))
        assert {"category": "relationship-claim", "claim": claim} in result.records
        assert validate_payload(repository, "graph-result", result.to_payload()) == []
        path = access.query(GraphQuery(snapshot.id, "paths", identity=target, target=source,
            direction="incoming", categories=("relationship-claim",), predicates=(claim["predicate"],), max_depth=1))
        assert path.records
        summaries = access.query(GraphQuery(snapshot.id, "summaries", identity=owning_facet(nodes[target]),
            direction="incoming", categories=("relationship-claim",), predicates=(claim["predicate"],)))
        assert claim in [r["claim"] for group in summaries.records for r in group.get("supports", [group])]


def test_support_pages_preserve_independent_context_and_evidence(navigation_access):
    snapshot, access = navigation_access
    predicate = "subsystem-interfaces:binds-provider"
    claims = [c for c in snapshot.graph["claims"] if c["predicate"] == predicate]
    assert len(claims) == 2 and len({c["context"] for c in claims}) == 2
    assert len({tuple(c["evidence"]) for c in claims}) == 2
    target = endpoint(NAVIGATION_PAIRS[predicate][1]).rsplit(":", 1)[0]
    query = GraphQuery(snapshot.id, "summaries", identity=target, direction="incoming",
                       categories=("relationship-claim",), predicates=(predicate,), support_limit=1)
    supports, offsets = [], []
    while True:
        result = access.query(query)
        group, = result.records
        assert group["total_supports"] == 2 and group["count"] == 1
        assert "context" not in group and "evidence" not in group
        supports.extend(r["claim"] for r in group["supports"])
        offsets.append(group["support_offset"])
        if result.next_cursor is None:
            assert result.complete
            break
        query = replace(query, cursor=result.next_cursor)
    assert offsets == [0, 1]
    assert sorted(supports, key=lambda c:c["id"]) == sorted(claims, key=lambda c:c["id"])
    limited = access.query(replace(query, cursor=None, max_work=1))
    assert limited.truncated and not limited.complete and limited.limit_reasons == ("max-work",)


def test_compact_lenses_follow_only_reviewed_meanings(navigation_access, navigation_inputs, repository):
    snapshot, access = navigation_access
    service = LensService(access, tooling_root=navigation_inputs.tooling)
    for lens, predicates in (("how-is-this-realized", REALIZATION_PREDICATES),
                              ("what-verifies-this", VERIFICATION_PREDICATES)):
        for predicate in predicates:
            source, target = map(endpoint, NAVIGATION_PAIRS[predicate])
            answer = service.evaluate(LensQuery(snapshot.id, target, lens, aggregate=True))
            assert answer.state == "matched" and answer.graph.complete
            assert validate_payload(repository, "lens-result", answer.to_payload()) == []
            supports = [r["claim"] for g in answer.graph.records for r in g.get("supports", [g])]
            assert any(c["source"] == source and c["target"] == target for c in supports)
    capability = endpoint("domain:required-capabilities:capability-description")
    result = service.evaluate(LensQuery(snapshot.id, capability, "how-is-this-realized"))
    assert {r["claim"]["predicate"] for r in result.graph.records} == set(REALIZATION_PREDICATES)


def test_unavailable_verification_remains_visible(navigation_inputs):
    inputs = navigation_inputs
    # An empty checking account withdraws verification through its area policy.
    # Missing individual claims are covered separately as empty answers.
    path = inputs.corpus / "verification/tests/example.md"
    path.write_text(path.read_text().replace("The test calls intake twice on one in-memory request book.", "None.", 1))
    inputs.commit()
    build = build_corpus(inputs.selection, tooling_root=inputs.tooling)
    assert build.validation_result["outcome"] == "fail"
    access = GraphAccess(build.snapshot, tooling_root=inputs.tooling)
    service = LensService(access, tooling_root=inputs.tooling)
    target = endpoint(NAVIGATION_PAIRS["verification:targets-for-testing"][1])
    answer = service.evaluate(LensQuery(access.snapshot_id, target, "what-verifies-this", aggregate=True))
    assert answer.state == "incomplete" and not answer.scope_complete, build.snapshot.availability
    verification = next(scope for scope in build.snapshot.availability
                        if scope["perspective"] == "perspective:verification")
    assert not verification["available"] and verification["diagnostics"]
    assert answer.graph.diagnostics
    assert not answer.graph.records
