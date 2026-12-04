"""Qualify connected reader isolation, evidence, coverage and lookup reuse.

Real compiled local models supply the graph and policies. Injected query-index
faults and lens-evaluation failures exercise reader boundaries independently of
the compiler's acceptance rules; browser disclosure has its own smoke suite.
"""

from copy import deepcopy
from types import SimpleNamespace
from continuous_assurance.graph_access.index import GraphIndex
from dataclasses import replace

import pytest
import yaml

from continuous_assurance.corpus_lenses import LensError, LensQuery
from continuous_assurance.graph_access import GraphAccess, GraphAccessError
from continuous_assurance_design_explorer.features.continuous_assurance.reading import CorpusReader
from continuous_assurance_design_explorer.features.continuous_assurance.reading_queries import ReadingQueries
from test_connected_views import connected_runtime, lens_inputs, compact_inputs, validation_inputs, ready, request
from test_snapshot_store import compilation_inputs, workspace_inputs, repository, KEY


def test_missing_availability_does_not_poison_reader_construction(connected_runtime):
    runtime = connected_runtime
    snapshot = runtime.snapshots.load(*KEY).snapshot
    access = runtime.snapshots.access(snapshot.id).graph
    access._index = GraphIndex(SimpleNamespace(graph=snapshot.graph, inputs=snapshot.inputs, availability=[]))
    reader = runtime.snapshots.reader(snapshot.id)
    assert runtime.snapshots.reader(snapshot.id) is reader
    assert reader.connected.service is None
    for view, selector, identity in [
        ("perspective", "perspective_id", "perspective:architecture"),
        ("facet", "facet_id", "perspective:domain:required-capabilities/example"),
        ("facet-connection", "focus_id", "perspective:architecture"),
        ("connected-model", "focus_id", "perspective:architecture"),
    ]:
        options = {selector: identity}
        if view == "connected-model":
            options["lens_id"] = "how-is-this-realized"
        response = request(runtime, snapshot.id, view, **options)
        assert response.status == 409 and response.payload["error"]["code"] == "scope-unavailable"


def test_failed_question_evaluation_preserves_articles_and_general_connections(connected_runtime, monkeypatch):
    runtime = connected_runtime
    snapshot = runtime.snapshots.load(*KEY).snapshot
    reader = runtime.snapshots.reader(snapshot.id)
    evaluate = reader.connected.service.evaluate
    def fail_one(query):
        if query.lens_id == "what-verifies-this":
            raise LensError("invalid-lens-query", "A question could not be evaluated.")
        return evaluate(query)
    monkeypatch.setattr(reader.connected.service, "evaluate", fail_one)
    for view, selector, identity in [
        ("perspective", "perspective_id", "perspective:architecture"),
        ("facet", "facet_id", "perspective:domain:required-capabilities/example"),
        ("facet-connection", "focus_id", "perspective:architecture"),
    ]:
        response = request(runtime, snapshot.id, view, **{selector: identity})
        assert response.status == 200, response.payload
        assert response.payload["lenses"] == []
        assert response.payload["lens_diagnostics"][0]["code"] == "reader.lenses-unavailable"
        assert response.payload["connections_href"]
        if view == "facet":
            assert response.payload["article"]["html"] and response.payload["aspects"]
        if view == "facet-connection":
            assert response.payload["connection_result"]["records"]


def test_claim_evidence_is_resolved_on_both_pages_and_missing_evidence_is_local(connected_runtime, workspace_inputs, monkeypatch):
    inputs = workspace_inputs
    context_path = inputs.model_root / "model/source-references.yaml"
    context = yaml.safe_load(context_path.read_text())
    evidence = {**context["source_reference"][0], "id": "evidence:benchmark", "title": "Independent claim benchmark"}
    context["source_reference"].append(evidence)
    context_path.write_text(yaml.safe_dump(context, sort_keys=False))
    source = inputs.model_root / "model/subsystem-design/local-capabilities/example.md"
    text, table = source.read_text().split("\n## relationships")
    source.write_text(text + "\n## relationships" + table.replace("evidence:put", evidence["id"]))
    inputs.record_validation()
    # The runtime catalog was captured before the edit; Reload captures the
    # authored reference while leaving Aspect evidence unchanged.
    runtime = connected_runtime
    runtime.reload_model()
    status = ready(runtime)
    snapshot = runtime.snapshots.snapshot(status["snapshot_id"])
    facet = "perspective:domain:required-capabilities/example"
    page = request(runtime, snapshot.id, "facet", facet_id=facet)
    assert page.status == 200, page.payload
    assert evidence["id"] not in {e["id"] for a in page.payload["aspects"] for e in a["evidence"]}
    resolved = next(e for e in page.payload["evidence"] if e["id"] == evidence["id"])
    assert resolved["content"]["title"] == evidence["title"]

    # Keep valid claim endpoints but introduce unresolved support into a
    # structurally consistent snapshot, as Graph Access permits for diagnosis.
    graph = snapshot.graph
    claim = next(c for c in graph["claims"] if c["predicate"] == "subsystem-design:contributes-to-required-capability")
    claim["evidence"].extend(["evidence:missing", facet])
    # The reader may expose this recorded locator as text, but never as a browser link.
    recorded = next(n for n in graph["nodes"] if n["id"] == evidence["id"])
    recorded["content"]["uri"] = "javascript:alert(1)"
    access = GraphAccess(snapshot, tooling_root=inputs.tooling)
    access._index = GraphIndex(SimpleNamespace(graph=graph, inputs=snapshot.inputs, availability=snapshot.availability))
    reader = CorpusReader(snapshot, access, tooling_root=inputs.tooling, workspace=status["workspace"])
    monkeypatch.setattr(runtime.snapshots, "reader", lambda identity: reader)
    for view, options in [
        ("facet", {"facet_id": facet}),
        ("facet-connection", {"focus_id": facet}),
        ("connected-model", {"focus_id": facet, "lens_id": "how-is-this-realized", "aggregate": "true"}),
    ]:
        response = request(runtime, snapshot.id, view, **options)
        assert response.status == 200, response.payload
        assert any(e["id"] == evidence["id"] for e in response.payload["evidence"])
        assert not response.payload["complete"]
        assert any(d["code"] == "corpus.graph-reference-unresolved" and d["subject"] == "evidence:missing"
                   for d in response.payload["diagnostics"])

    page = request(runtime, snapshot.id, "system-map", operation="neighbors", focus_id=facet)
    assert page.status == 200, page.payload
    item = next(item for item in page.payload["evidence"] if item["reference"]["id"] == evidence["id"])
    assert item["reference"]["title"] == evidence["title"] and "href" not in item
    assert any(d["subject"] == "evidence:missing" and d["code"] == "corpus.graph-reference-unresolved"
               for d in page.payload["evidence_diagnostics"])
    assert any(d["subject"] == facet and d["code"] == "reader.evidence-unavailable"
               for d in page.payload["evidence_diagnostics"])


def test_catalog_coverage_and_work_bounds_are_independent_of_record_paging(connected_runtime, workspace_inputs, monkeypatch):
    runtime = connected_runtime
    snapshot = runtime.snapshots.load(*KEY).snapshot
    # Two distinct claims exercise the one-record catalog probe.
    claim = deepcopy(next(c for c in snapshot.graph["claims"] if c["predicate"] == "subsystem-design:contributes-to-required-capability"))
    claim["id"] += "-second"
    graph = snapshot.graph
    graph["claims"].append(claim)
    access = runtime.snapshots.access(snapshot.id).graph
    access._index = GraphIndex(SimpleNamespace(graph=graph, inputs=snapshot.inputs, availability=snapshot.availability))
    reader = runtime.snapshots.reader(snapshot.id)
    service = reader.connected.service
    focus = "perspective:domain"
    captured = []
    evaluate = service.evaluate
    def record_query(query):
        captured.append(query)
        return evaluate(query)
    monkeypatch.setattr(service, "evaluate", record_query)
    response = request(runtime, snapshot.id, focus_id=focus, lens_id="how-is-this-realized", limit=1)
    assert response.status == 200, response.payload
    assert captured and all(q.max_work == 50000 for q in captured)
    assert response.payload["lens_result"]["next_cursor"] and not response.payload["complete"]
    action = next(a for a in response.payload["lenses"] if a["id"] == "how-is-this-realized")
    assert action["complete"] and action["href"]
    limited = next(e for e in service.catalog(focus, max_work=1) if e.lens.id == "how-is-this-realized")
    assert not limited.scope_complete and limited.state == "incomplete"
    complete = evaluate(LensQuery(snapshot.id, focus, "how-is-this-realized", limit=1, max_work=50000))
    diagnostic = {"code": "corpus.graph-identity-conflict", "message": "Ambiguous support", "severity": "error", "owner": "corpus"}
    qualified = replace(complete, graph=replace(complete.graph, diagnostics=(diagnostic,)))
    assert not qualified.scope_complete
    # Serializing an evaluation cannot mutate its captured graph or policy.
    complete.to_payload()["records"][0]["claim"]["evidence"].clear()
    assert complete.graph.records[0]["claim"]["evidence"]


def test_node_cache_reuses_large_identity_sets_without_exposing_mutable_state(connected_runtime, workspace_inputs, monkeypatch):
    runtime = connected_runtime
    snapshot = runtime.snapshots.load(*KEY).snapshot
    access = GraphAccess(snapshot, tooling_root=workspace_inputs.tooling)
    queries = ReadingQueries(access)
    # Exercise readable corpus subjects. A loaded area definition can exist
    # without any populated Perspective and is not a readable corpus unit.
    identities = [n["id"] for n in snapshot.graph["nodes"]
                  if n["node_kind"] in {"facet", "aspect"}][:20]
    calls = []
    query = access.query
    def counted(request):
        calls.append(request.identity)
        return query(request)
    monkeypatch.setattr(access, "query", counted)
    first = [queries.node(identity) for identity in identities]
    assert len(calls) == len(identities) > 8
    first[0]["content"]["title"] = "Mutated caller value"
    second = [queries.node(identity) for identity in identities]
    assert len(calls) == len(identities)
    assert second[0]["content"].get("title") != "Mutated caller value"
    fresh = ReadingQueries(access)
    assert fresh.node(identities[0]) == second[0]
    assert len(calls) == len(identities) + 1
    for _ in range(2):
        with pytest.raises(GraphAccessError, match="not in this snapshot"):
            queries.node("perspective:missing")
    assert calls[-2:] == ["perspective:missing", "perspective:missing"]
