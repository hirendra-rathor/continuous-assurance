"""Qualify five supported questions with compact profiles and real compiler/Rego.

These integration cases preserve authored direction, structural dependencies,
qualified support, pagination, and unavailable scope. Component tests in tests/component/lenses cover policy rejection. Design Explorer
reuses the same fictional inputs.
"""

from dataclasses import replace

import pytest
import yaml

from continuous_assurance.contract_validation.schemas import validate_payload
from continuous_assurance.corpus_lenses import LensError, LensQuery, LensService
from continuous_assurance.corpus_snapshots import build_corpus
from continuous_assurance.graph_access import GraphAccess, GraphAccessError, GraphQuery
from tests.integration.lenses.compact_support import compact_inputs, PAIRS, endpoint


@pytest.fixture
def lens_inputs(compact_inputs):
    inputs = compact_inputs
    inputs.lens_pairs = {p: tuple(map(endpoint, pair)) for p, pair in PAIRS.items()}
    inputs.lens_pairs["depends-on"] = ("perspective:architecture", "perspective:domain")
    return inputs


@pytest.fixture
def lens_service(lens_inputs):
    build = build_corpus(lens_inputs.selection, tooling_root=lens_inputs.tooling)
    assert build.validation_result["outcome"] == "pass", build.validation_result["diagnostics"]
    return build.snapshot, LensService(GraphAccess(build.snapshot, tooling_root=lens_inputs.tooling),
                                       tooling_root=lens_inputs.tooling)


CASES = [
    ("what-does-this-depend-on", "depends-on", 0),
    ("what-depends-on-this", "depends-on", 1),
    ("how-is-this-realized", "subsystem-design:contributes-to-required-capability", 1),
    ("what-verifies-this", "verification:targets-for-testing", 1),
    ("what-could-be-affected", "depends-on", 1),
]


def test_five_questions_preserve_authored_direction_and_qualification(lens_service, lens_inputs, repository):
    snapshot, service = lens_service
    for lens, predicate, side in CASES:
        focus = lens_inputs.lens_pairs[predicate][side]
        result = service.evaluate(LensQuery(snapshot.id, focus, lens)).to_payload()
        assert validate_payload(repository, "lens-result", result) == []
        assert result["state"] == "matched" and result["complete"]
        assert result["missing_predicates"] == []
        records = [r.get("claim", r.get("edge")) for r in result["records"]]
        claim = next(r for r in records if (r["source"], r["target"]) == lens_inputs.lens_pairs[predicate])
        assert claim["predicate"] == predicate
        if predicate != "depends-on":
            assert claim["context"] and claim["evidence"] and claim["location"]
            assert claim["conditions"] == []
    assert "why-is-this-here" not in {entry.id for entry in service.definitions}


def test_registered_zero_instances_and_inapplicable_kinds_are_distinct(lens_service, repository):
    snapshot, service = lens_service
    result = service.access.query(GraphQuery(snapshot.id, "registry", registry_category="predicate", limit=1))
    assert result.next_cursor and validate_payload(repository, "graph-result", result.to_payload()) == []
    source = endpoint("verification:tests:verification-approach")
    assert service.evaluate(LensQuery(snapshot.id, source, "what-verifies-this")).state == "inapplicable"
    for aspect in ("state-definition", "state-implementation"):
        state = endpoint(f"state-management:state-elements:{aspect}")
        assert service.evaluate(LensQuery(snapshot.id, state, "what-verifies-this")).state == "inapplicable"
    empty = service.evaluate(LensQuery(snapshot.id, "perspective:architecture", "what-verifies-this"))
    assert empty.state == "empty" and empty.graph.complete
    partial = service.evaluate(LensQuery(snapshot.id, "perspective:domain", "what-depends-on-this", max_work=1)).to_payload()
    assert not partial["complete"] and partial["state"] == "incomplete"
    assert validate_payload(repository, "lens-result", partial) == []


def test_aggregation_retains_support_without_promoting_it(lens_service, lens_inputs, repository):
    snapshot, service = lens_service
    predicate = "subsystem-design:contributes-to-required-capability"
    target = lens_inputs.lens_pairs[predicate][1]
    result = service.evaluate(LensQuery(snapshot.id, target, "how-is-this-realized", aggregate=True)).to_payload()
    assert validate_payload(repository, "lens-result", result) == []
    record, = result["records"]
    assert record["category"] == "derived"
    assert record["supports"][0]["claim"]["target"] == target
    assert "context" not in record and "evidence" not in record


def test_cursors_bind_policy_focus_and_request(lens_service, lens_inputs, repository, tmp_path):
    snapshot, original = lens_service
    query = LensQuery(snapshot.id, "perspective:domain", "what-verifies-this", limit=1)
    policy = yaml.safe_load((repository / "contracts/continuous-assurance/lenses.yaml").read_text())
    definition = next(d for d in policy["lenses"] if d["id"] == query.lens_id)
    definition["predicates"].append("subsystem-design:contributes-to-required-capability")
    path = tmp_path / "expanded-policy.yaml"
    path.write_text(yaml.safe_dump(policy))
    service = LensService(original.access, tooling_root=lens_inputs.tooling, policy_path=path)
    first = service.evaluate(query)
    assert first.next_cursor
    second = service.evaluate(replace(query, cursor=first.next_cursor))
    assert second.graph.records != first.graph.records
    assert validate_payload(repository, "lens-result", second.to_payload()) == []
    for change in ({"focus": "perspective:architecture"}, {"aggregate": True}, {"limit": 2}, {"lens_id": "what-could-be-affected"}):
        with pytest.raises(GraphAccessError, match="cursor"):
            service.evaluate(replace(query, cursor=first.next_cursor, **change))
    with pytest.raises(LensError, match="cursor"):
        original.evaluate(replace(query, cursor=first.next_cursor))


def test_references_do_not_supply_typed_support(lens_inputs, repository, tmp_path, monkeypatch):
    inputs = lens_inputs
    target = inputs.lens_pairs["verification:targets-for-testing"][1]
    path = inputs.corpus / "verification/tests/example.md"
    text = path.read_text().split("\n## relationships")[0]
    text = text.replace("### evidence", f"### references\n\n- [Rule](corpus:{target})\n\n### evidence", 1)
    path.write_text(text)
    inputs.commit()
    build = build_corpus(inputs.selection, tooling_root=inputs.tooling)
    assert build.validation_result["outcome"] == "pass", build.validation_result["diagnostics"]
    access = GraphAccess(build.snapshot, tooling_root=inputs.tooling)
    service = LensService(access, tooling_root=inputs.tooling)
    query = LensQuery(access.snapshot_id, target, "what-verifies-this")
    result = service.evaluate(query)
    assert result.state == "empty" and result.graph.complete and not result.graph.records
    assert any(r["target"] == target for r in build.snapshot.graph["content_references"])
    policy = yaml.safe_load((repository / "contracts/continuous-assurance/lenses.yaml").read_text())
    definition = next(d for d in policy["lenses"] if d["id"] == query.lens_id)
    definition["predicates"] = ["unrecognized:examines", "verification:unrecognized", "unrecognized"]
    path = tmp_path / "other-policy.yaml"
    path.write_text(yaml.safe_dump(policy))
    other = LensService(access, tooling_root=inputs.tooling, policy_path=path)
    result = other.evaluate(query)
    assert result.state == "unsupported"
    assert result.missing_predicates == ("verification:unrecognized", "unrecognized")
    assert validate_payload(repository, "lens-result", result.to_payload()) == []
    query_graph = access.query
    def limited_registry(query):
        result = query_graph(query)
        if query.operation == "registry":
            return replace(result, records=(), next_cursor=None, complete=False,
                           truncated=True, limit_reasons=("max-work",))
        return result
    monkeypatch.setattr(access, "query", limited_registry)
    limited = LensService(access, tooling_root=inputs.tooling, policy_path=path)
    result = limited.evaluate(query)
    assert result.state == "incomplete" and not result.scope_complete
    assert result.missing_predicates == ()
    assert result.graph.limit_reasons == ("max-work",)


def test_request_rejections_and_captured_registry(lens_service, lens_inputs, repository):
    snapshot, service = lens_service
    query = LensQuery(snapshot.id, "perspective:architecture", "what-does-this-depend-on")
    for change, code in [({"lens_id": "why-is-this-here"}, "unknown-lens"), ({"limit": 0}, "invalid-lens-query"),
                         ({"focus": "model:system"}, "invalid-lens-query"),
                         ({"snapshot_id": "00000000-0000-4000-8000-000000000000"}, "snapshot-mismatch"),
                         ({"cursor": "garbage"}, "invalid-cursor")]:
        with pytest.raises(GraphAccessError) as error:
            service.evaluate(replace(query, **change))
        assert error.value.code == code
    before = service.catalog(query.focus)
    (lens_inputs.tooling / "contracts/continuous-assurance/lenses.yaml").write_text("bad: [")
    snapshot.graph["registries"].clear()
    assert service.catalog(query.focus) == before
