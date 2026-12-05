"""Qualify connected HTTP pages through shared captures, lenses and real Rego.

Disposable Git contexts prove dynamic discovery, provenance, paging and
Reload behavior. Shared lenses supply all semantic selection rules.
"""

import shutil
from urllib.parse import urlencode

import pytest
import yaml

from continuous_assurance.contract_validation.schemas import validate_payload
from continuous_assurance_design_explorer.runtime import DesignExplorerRuntime
from tests.integration.lenses.test_corpus_lenses import lens_inputs, compact_inputs, CASES
from test_snapshot_store import compilation_inputs, workspace_inputs, repository
from test_corpus_reading import system, get_link


@pytest.fixture
def validation_inputs(lens_inputs):
    return lens_inputs


@pytest.fixture
def connected_runtime(workspace_inputs, tmp_path):
    return DesignExplorerRuntime(workspace_inputs.tooling, source_root=workspace_inputs.corpus)


def request(runtime, snapshot, view="connected-model", **options):
    return runtime.continuous_assurance_get("/api/design-explorer/continuous-assurance/" + view,
        urlencode({"snapshot_id": snapshot, **options}))


def ready(runtime):
    status = system(runtime)
    assert status.status == 200, status.payload
    assert status.payload["validation"]["outcome"] == "pass", status.payload["validation"]["diagnostics"]
    return status.payload


def test_questions_connections_and_provenance(connected_runtime, workspace_inputs, repository):
    runtime = connected_runtime
    status = ready(runtime)
    for lens, predicate, side in CASES:
        focus = workspace_inputs.lens_pairs[predicate][side]
        response = request(runtime, status["snapshot_id"], focus_id=focus, lens_id=lens)
        assert response.status == 200, response.payload
        payload = response.payload
        assert validate_payload(repository, "design-explorer-reading", payload) == []
        assert payload["connection_options"] == {"aggregate": False}
        invalid = {**payload, "connection_options": {"aggregate": False, "direction": "both", "category": "all"}}
        assert validate_payload(repository, "design-explorer-reading", invalid)
        result = payload["lens_result"]
        assert result["state"] == "matched" and result["records"]
        records = [r.get("claim", r.get("edge")) for r in result["records"]]
        claim = next(r for r in records if (r["source"], r["target"]) == workspace_inputs.lens_pairs[predicate])
        assert (claim["source"], claim["target"]) == workspace_inputs.lens_pairs[predicate]
        if predicate != "depends-on":
            assert claim["context"] and claim["evidence"]
            assert {e["id"] for e in payload["evidence"]} >= set(claim["evidence"])
            assert claim["location"]["path"].startswith("model/")
        assert all("href" in action for action in payload["lenses"] if action["state"] == "matched")
        assert all("href" not in action for action in payload["lenses"] if action["state"] != "matched")
    target = workspace_inputs.lens_pairs["subsystem-design:contributes-to-required-capability"][1]
    aggregate = request(runtime, status["snapshot_id"], focus_id=target, lens_id="how-is-this-realized", aggregate="true")
    assert aggregate.status == 200, aggregate.payload
    support = aggregate.payload["lens_result"]["records"][0]
    assert support["category"] == "derived" and support["supports"][0]["claim"]["target"] == target
    assert get_link(runtime, aggregate.payload["focus"]["href"]).status == 200
    reference_focus = "perspective:architecture:system-context/example:system-boundary-and-context"
    for direction in ("outgoing", "incoming"):
        reference_focus = ("perspective:architecture:system-context/example:system-boundary-and-context" if direction == "outgoing"
                           else "perspective:domain:domain-participants/example:role-and-contribution")
        response = request(runtime, status["snapshot_id"], "facet-connection", focus_id=reference_focus,
                           category="references", direction=direction)
        assert response.status == 200, response.payload
        assert response.payload["connection_options"] == {"aggregate": False, "direction": direction, "category": "references"}
        invalid = {**response.payload, "connection_options": {"aggregate": False}}
        assert validate_payload(repository, "design-explorer-reading", invalid)
        records = response.payload["connection_result"]["records"]
        assert records and {r["category"] for r in records} == {"content-reference"}
        side = "source" if direction == "outgoing" else "target"
        assert all(r["reference"][side] == reference_focus for r in records)
    perspective = next(p for p in status["reading"] if p["id"] == "perspective:domain")
    page = get_link(runtime, perspective["href"]).payload
    facet = next(f for g in page["groups"] for f in g["facets"] if f["id"].endswith("required-capabilities/example"))
    page = get_link(runtime, facet["href"]).payload
    assert page["aspects"][0]["label"] == "Capability description"
    assert get_link(runtime, page["connections_href"]).status == 200
    assert get_link(runtime, page["aspects"][0]["connections_href"]).status == 200


def test_pagination_errors_and_corpus_reload(connected_runtime, monkeypatch):
    runtime = connected_runtime
    status = ready(runtime)
    snapshot = status["snapshot_id"]
    options = dict(focus_id="perspective:state-management", category="all", limit=1)
    first = request(runtime, snapshot, "facet-connection", **options)
    assert first.status == 200, first.payload
    cursor = first.payload["connection_result"]["next_cursor"]
    assert cursor and not first.payload["complete"]
    second = request(runtime, snapshot, "facet-connection", **options, cursor=cursor)
    assert second.status == 200 and second.payload["connection_result"]["records"] != first.payload["connection_result"]["records"]
    for changes in ({"focus_id": "perspective:architecture"}, {"limit": 2}, {"aggregate": "true"}, {"category": "claims"}):
        response = request(runtime, snapshot, "facet-connection", **{**options, **changes}, cursor=cursor)
        assert response.status == 400 and response.payload["error"]["code"] == "invalid-request"
    for changes in ({"aggregate": "yes"}, {"limit": 0}, {"support_limit": 2001}, {"cursor": "broken"},
                    {"unexpected": "value"}, {"direction": "reverse"}, {"category": "links"}):
        assert request(runtime, snapshot, "facet-connection", **{**options, **changes}).status == 400
    for options, expected in [({"focus_id": "model:system", "lens_id": "how-is-this-realized"}, 400),
                              ({"focus_id": "perspective:architecture", "lens_id": "missing"}, 400),
                              ({"focus_id": "perspective:missing", "lens_id": "how-is-this-realized"}, 404),
                              ({"focus_id": "perspective:architecture"}, 400)]:
        assert request(runtime, snapshot, **options).status == expected
    reader = runtime.snapshots.reader(snapshot)
    with monkeypatch.context() as patch:
        def broken(*args):
            raise ValueError("private failure detail")
        patch.setattr(reader.connected, "page", broken)
        failure = request(runtime, snapshot, "facet-connection", focus_id="perspective:architecture")
        assert failure.status == 500 and "private" not in str(failure.payload)
    assert request(runtime, snapshot, focus_id="perspective:architecture", lens_id="how-is-this-realized").status == 200
    runtime.reload_model()
    assert request(runtime, snapshot, "facet-connection", focus_id="perspective:architecture", cursor=cursor).status == 503
    new = ready(runtime)
    page = get_link(runtime, new["reading"][0]["href"])
    assert page.status == 200 and page.payload["lens_diagnostics"] == []
    assert get_link(runtime, page.payload["connections_href"]).status == 200
    assert request(runtime, new["snapshot_id"], focus_id="perspective:architecture", lens_id="how-is-this-realized").status == 200


def test_unusable_lens_policy_keeps_articles_and_reports_unavailable_questions(
    workspace_inputs, tmp_path
):
    (workspace_inputs.tooling / "contracts/continuous-assurance/lenses.yaml").write_text("broken: [")
    runtime = DesignExplorerRuntime(
        workspace_inputs.tooling, source_root=workspace_inputs.corpus,
    )
    status = ready(runtime)
    page = get_link(runtime, status["reading"][0]["href"])
    assert page.status == 200
    assert {d["code"] for d in page.payload["lens_diagnostics"]} == {"reader.lenses-unavailable"}
    assert get_link(runtime, page.payload["connections_href"]).status == 200
    rejected = request(runtime, status["snapshot_id"],
                       focus_id="perspective:architecture", lens_id="how-is-this-realized")
    assert rejected.status == 503
    assert rejected.payload["error"]["code"] == "view-unavailable"

def test_new_corpus_units_appear_after_reload_without_application_configuration(workspace_inputs, tmp_path):
    inputs = workspace_inputs
    root = inputs.model_root
    path = root / "model/corpus-context.yaml"
    context = yaml.safe_load(path.read_text())
    verification = next(p for p in context["perspective"] if p["id"] == "perspective:verification")
    context["perspective"].remove(verification)
    files = {p.relative_to(root): p.read_bytes() for p in (root / "model/verification").rglob("*.md")}
    shutil.rmtree(root / "model/verification")
    path.write_text(yaml.safe_dump(context, sort_keys=False))
    inputs.record_validation()
    runtime = DesignExplorerRuntime(inputs.tooling, source_root=inputs.corpus)
    before = ready(runtime)
    assert verification["id"] not in {p["id"] for p in before["reading"]}
    policy = inputs.tooling / "contracts/continuous-assurance/lenses.yaml"
    policy_before = policy.read_bytes()
    context["perspective"].append(verification)
    for relative, content in files.items():
        destination = root / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(content)
    path.write_text(yaml.safe_dump(context, sort_keys=False))
    facet = root / "model/architecture/architectural-participants/adapter.md"
    added = facet.with_name("additional.md")
    added.write_text(facet.read_text().split("\n## relationships")[0])
    inputs.record_validation()
    assert system(runtime).payload["reading"] == before["reading"]
    runtime.reload_model()
    after = ready(runtime)
    assert verification["id"] in {p["id"] for p in after["reading"]}
    page = get_link(runtime, next(p["href"] for p in after["reading"] if p["id"] == "perspective:architecture")).payload
    new_facet = next(f for g in page["groups"] for f in g["facets"] if f["id"].endswith("/additional"))
    assert {a["id"].rsplit(":", 1)[1] for a in new_facet["aspects"]} == {"role-and-scope"}
    page = get_link(runtime, new_facet["href"]).payload
    assert all(a["connections_href"] for a in page["aspects"])
    domain_page = get_link(runtime, next(p["href"] for p in after["reading"] if p["id"] == "perspective:domain")).payload
    state_page = get_link(runtime, next(p["href"] for p in after["reading"] if p["id"] == "perspective:state-management")).payload
    assert any(l["id"] == "what-verifies-this" and l.get("href") for l in domain_page["lenses"])
    assert not any(l["id"] == "what-verifies-this" and l.get("href") for l in state_page["lenses"])
    assert policy.read_bytes() == policy_before


def test_rejected_replacement_keeps_previous_connections(workspace_inputs, tmp_path):
    from continuous_assurance_design_explorer.runtime import DesignExplorerRuntimeError
    inputs = workspace_inputs
    runtime = DesignExplorerRuntime(inputs.tooling, source_root=inputs.corpus)
    first = ready(runtime)
    facet = inputs.model_root / "model/state-management/state-elements/example.md"
    facet.write_text(facet.read_text().replace("## state-definition", "## undeclared", 1))
    inputs.record_validation()
    with pytest.raises(DesignExplorerRuntimeError, match="lifecycle.not-qualified"):
        runtime.reload_model()
    status = system(runtime).payload
    assert status["snapshot_id"] == first["snapshot_id"]
    retained = request(runtime, status["snapshot_id"], focus_id="perspective:state-management", lens_id="what-verifies-this")
    assert retained.status == 200
    available = request(runtime, status["snapshot_id"], focus_id="perspective:architecture", lens_id="what-does-this-depend-on")
    assert available.status == 200 and available.payload["lens_result"]["records"]
