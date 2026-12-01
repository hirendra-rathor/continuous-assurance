"""Verify the snapshot HTTP boundary with real OpenAPI and shared report schemas.

Temporary Git corpora supply real build results. Faults are injected into response
producers or packaged contract loading; no substitute validator grants a pass.
"""

from copy import deepcopy
from http import HTTPStatus
import json
from types import SimpleNamespace
from urllib.error import HTTPError
from urllib.parse import urlencode

import pytest
import yaml

from continuous_assurance_design_explorer import runtime as runtime_module
from continuous_assurance.graph_access import GraphAccessError
from continuous_assurance_design_explorer.features.continuous_assurance import api
from continuous_assurance_design_explorer.resources import DEFAULT_OPENAPI_CONTRACT
from continuous_assurance_design_explorer.runtime import DesignExplorerRuntime
from test_design_explorer_corpus import _make_corpus
from design_explorer_test_support import REPO_ROOT, running_server


@pytest.fixture(scope="module")
def recorded_source(tmp_path_factory):
    # Response faults never edit model files, so one real validation supplies
    # every independent runtime in this HTTP-boundary suite.
    return _make_corpus(tmp_path_factory.mktemp("recorded-http-source"))


@pytest.fixture
def runtime(recorded_source):
    return DesignExplorerRuntime(REPO_ROOT, source_root=recorded_source)


def request(runtime, path):
    with running_server(runtime=runtime) as base:
        try:
            response = base.client.open(path)
        except HTTPError as error:
            response = error
        with response:
            return response.status, json.load(response)


def system_path():
    return api.SYSTEM_ROUTE


def test_snapshot_and_error_responses_satisfy_the_real_contract(runtime):
    status, payload = request(runtime, system_path())
    assert status == HTTPStatus.OK
    assert len(payload["availability"]) == len(payload["reading"]) == 6
    assert payload["qualification"]["method"] == "recorded-model-lifecycle"
    status, payload = request(runtime, api.SYSTEM_ROUTE + "?repository_id=retired")
    assert status == HTTPStatus.BAD_REQUEST
    assert payload["error"]["code"] == "invalid-request"


@pytest.mark.parametrize("error_code,status,code", [
    ("identity-not-found", 404, "resource-not-found"),
    ("content-unavailable", 404, "resource-not-found"),
    ("scope-unavailable", 409, "scope-unavailable"),
    ("invalid-lens-policy", 503, "view-unavailable"),
    ("invalid-selection", 400, "invalid-request"),
    ("invalid-cursor", 400, "invalid-request"),
    ("invalid-snapshot", 500, "invalid-response"),
    ("snapshot-mismatch", 500, "invalid-response"),
])
def test_graph_failures_have_consistent_http_meaning(runtime, monkeypatch, error_code, status, code):
    def fail(*args):
        raise GraphAccessError(error_code, "Fixture graph failure")

    reader = SimpleNamespace(get=fail, system_map=SimpleNamespace(page=fail), connected=SimpleNamespace(page=fail))
    monkeypatch.setattr(runtime.snapshots, "reader", lambda snapshot: reader)
    for route, selector in [("perspective", "perspective_id"), ("system-map", None), ("facet-connection", "focus_id")]:
        params = {"snapshot_id": "fixture"}
        if selector:
            params[selector] = "fixture:subject"
        result = runtime.continuous_assurance_get(f"/api/design-explorer/continuous-assurance/{route}", urlencode(params))
        assert result.status == status, (route, result.payload)
        assert result.payload["error"]["code"] == code


@pytest.mark.parametrize("success_status", [False, True])
def test_response_kind_must_agree_with_http_status(runtime, monkeypatch, success_status):
    if success_status:
        payload = runtime.responses.not_found().payload
        status = HTTPStatus.OK
    else:
        payload = runtime.continuous_assurance_get(api.SYSTEM_ROUTE, "").payload
        assert payload["kind"] == "continuous-assurance-snapshot-status"
        status = HTTPStatus.BAD_REQUEST
    monkeypatch.setattr(runtime, "_continuous_assurance_get", lambda *args: api.HttpResult(status, payload))
    result = runtime.continuous_assurance_get(api.SYSTEM_ROUTE, "")
    assert result.status == HTTPStatus.INTERNAL_SERVER_ERROR
    assert result.payload["error"]["code"] == "invalid-response"


@pytest.mark.parametrize("fault", ["wrapper", "kind", "missing-perspectives", "report-outcome"])
def test_malformed_snapshot_response_becomes_a_sanitized_error(runtime, monkeypatch, fault):
    original = runtime_module.snapshot_payload

    def corrupt(*args):
        payload = deepcopy(original(*args))
        if fault == "wrapper":
            payload["loading"] = "unknown"
        elif fault == "kind":
            payload["kind"] = []
        elif fault == "missing-perspectives":
            del payload["validation"]["perspectives"]
        else:
            payload["validation"]["outcome"] = "unknown"
        return payload

    monkeypatch.setattr(runtime_module, "snapshot_payload", corrupt)
    status, payload = request(runtime, system_path())
    assert status == HTTPStatus.INTERNAL_SERVER_ERROR
    assert payload["error"]["code"] == "invalid-response"
    assert "unknown" not in payload["error"]["message"]


@pytest.mark.parametrize("target", ["active", "replacement"])
@pytest.mark.parametrize("fault", ["qualification", "availability", "report"])
def test_recorded_evidence_is_checked_for_active_and_failed_builds(runtime, monkeypatch, target, fault):
    original = runtime_module.snapshot_payload

    def corrupt(*args):
        payload = original(*args)
        evidence = payload
        if target == "replacement":
            evidence = {key: deepcopy(value) for key, value in payload.items() if key not in {"kind", "workspace"}}
            payload["replacement_attempt"] = evidence
        if fault == "qualification":
            del evidence["qualification"]["validation"]["source_revision"]
        elif fault == "availability":
            evidence["availability"][0]["available"] = "yes"
        else:
            evidence["validation"]["execution"]["software_release"] = None
        return payload

    monkeypatch.setattr(runtime_module, "snapshot_payload", corrupt)
    status, payload = request(runtime, system_path())
    assert status == HTTPStatus.INTERNAL_SERVER_ERROR
    assert payload["error"]["code"] == "invalid-response"


@pytest.mark.parametrize("producer", ["runtime", "transport"])
def test_malformed_errors_are_also_checked(runtime, monkeypatch, producer):
    if producer == "runtime":
        original = runtime.responses.error

        def corrupt(*args):
            result = original(*args)
            del result.payload["error"]["message"]
            return result

        monkeypatch.setattr(runtime.responses, "error", corrupt)
        path = api.SYSTEM_ROUTE + "?repository_id=retired"
    else:
        original = api._error_payload

        def corrupt(code, message):
            payload = original(code, message)
            if code != "invalid-response":
                del payload["error"]["message"]
            return payload

        monkeypatch.setattr(api, "_error_payload", corrupt)
        path = api.SYSTEM_ROUTE + "/unknown"
    status, payload = request(runtime, path)
    assert status == HTTPStatus.INTERNAL_SERVER_ERROR
    assert payload["error"]["code"] == "invalid-response"


@pytest.mark.parametrize("fault", ["missing", "yaml", "schema", "reference", "missing-reading", "renamed-reading", "missing-paths"])
def test_unusable_packaged_contract_is_detected_at_startup(tmp_path, monkeypatch, caplog, fault):
    path = tmp_path / "openapi.yaml"
    if fault == "yaml":
        path.write_text("[broken")
    elif fault != "missing":
        document = yaml.safe_load(DEFAULT_OPENAPI_CONTRACT.read_text())
        if fault == "schema":
            document["components"]["schemas"]["CorpusSnapshotStatus"]["type"] = "invalid-type"
        elif fault == "missing-paths":
            del document["paths"]
        elif fault == "missing-reading":
            del document["components"]["schemas"]["ReadingResult"]
        elif fault == "renamed-reading":
            document = yaml.safe_load(yaml.safe_dump(document).replace("ReadingResult", "RenamedReadingResult"))
        else:
            document["components"]["schemas"]["SystemResult"]["$ref"] = "#/components/schemas/Missing"
        path.write_text(yaml.safe_dump(document))
    monkeypatch.setattr(api, "DEFAULT_OPENAPI_CONTRACT", path)
    runtime = DesignExplorerRuntime(REPO_ROOT, source_root=tmp_path)
    assert "OpenAPI contract could not be loaded" in caplog.text
    status, payload = request(runtime, api.SYSTEM_ROUTE)
    assert status == HTTPStatus.INTERNAL_SERVER_ERROR
    assert payload["error"]["code"] == "invalid-response"


@pytest.mark.parametrize("window", ["load", "reader"])
def test_overview_rejects_a_generation_retired_during_acquisition(runtime, monkeypatch, window):
    original = getattr(runtime.snapshots, window)
    def replaced(*args, **kwargs):
        result = original(*args, **kwargs)
        runtime.snapshots.reload()
        return result
    monkeypatch.setattr(runtime.snapshots, window, replaced)
    result = runtime.continuous_assurance_get(api.SYSTEM_ROUTE, "")
    assert result.status == 503
    assert result.payload["error"]["code"] == "snapshot-unavailable"


def test_acquired_overview_can_finish_after_replacement_without_losing_context(runtime, monkeypatch):
    original = runtime_module.snapshot_payload
    def replaced(*args):
        runtime.snapshots.reload()
        return original(*args)
    monkeypatch.setattr(runtime_module, "snapshot_payload", replaced)
    result = runtime.continuous_assurance_get(api.SYSTEM_ROUTE, "")
    assert result.status == 200
    assert result.payload["snapshot_id"] != runtime.snapshots.load().snapshot.id
    assert result.payload["reading"] and result.payload["source_status"]
    assert result.payload["reload"] == {"state": "idle", "error": None}


@pytest.mark.parametrize("failure", [OSError("PRIVATE-LOAD-CAUSE"), KeyError("PRIVATE-LOAD-CAUSE")])
def test_unexpected_load_and_refresh_failures_are_coded_logged_and_retained(runtime, monkeypatch, caplog, failure):
    from continuous_assurance_design_explorer import snapshots
    from continuous_assurance_design_explorer.runtime import DesignExplorerRuntimeError

    def fail(*args, **kwargs):
        raise failure
    monkeypatch.setattr(snapshots, "read_workspace", fail)
    result = runtime.continuous_assurance_get(api.SYSTEM_ROUTE, "")
    assert result.status == 503 and result.payload["error"]["code"] == "snapshot-load-failed"
    assert "design-explorer.load-failed" in result.payload["error"]["message"]
    assert "PRIVATE-LOAD-CAUSE" not in json.dumps(result.payload)
    assert any(record.exc_info and "snapshot loading failed" in record.message for record in caplog.records)
    assert "PRIVATE-LOAD-CAUSE" in caplog.text
    # The captured failure is reused, rather than re-executing a failing load.
    caplog.clear()
    runtime.continuous_assurance_get(api.SYSTEM_ROUTE, "")
    assert not caplog.records
    monkeypatch.setattr(type(runtime.workspace), "refresh", fail)
    with pytest.raises(DesignExplorerRuntimeError, match="design-explorer.load-failed"):
        runtime.reload_model()
    retained = runtime.workspace_payload()["reload"]
    assert retained["state"] == "failed" and "design-explorer.load-failed" in retained["error"]
    assert "PRIVATE-LOAD-CAUSE" not in retained["error"]
    assert any(record.exc_info and "snapshot reload failed" in record.message for record in caplog.records)


@pytest.mark.parametrize("code", ["corpus.source-unavailable", "lifecycle.invalid-metadata"])
def test_reload_preserves_shared_input_diagnostics(runtime, monkeypatch, caplog, code):
    from continuous_assurance.repository_files import InputError
    from continuous_assurance_design_explorer import snapshots
    from continuous_assurance_design_explorer.runtime import DesignExplorerRuntimeError

    first = runtime.continuous_assurance_get(api.SYSTEM_ROUTE, "").payload
    def reject(*args, **kwargs):
        raise InputError(code, "Correct the model through its owning workflow.")
    monkeypatch.setattr(snapshots, "read_workspace", reject)
    with pytest.raises(DesignExplorerRuntimeError) as rejected:
        runtime.reload_model()
    message = f"{code}: Correct the model through its owning workflow."
    assert str(rejected.value) == message
    retained = runtime.continuous_assurance_get(api.SYSTEM_ROUTE, "").payload
    assert retained["build_id"] == first["build_id"]
    assert retained["reload"] == {"state": "failed", "error": message}
    assert not any(record.exc_info for record in caplog.records)


def test_expected_load_rejection_keeps_guidance_and_is_retained(runtime, monkeypatch, caplog):
    from continuous_assurance_design_explorer import snapshots

    attempts = []
    guidance = "The selected capture is no longer available. Reopen the workspace."
    def reject(*args, **kwargs):
        attempts.append(True)
        raise snapshots.SnapshotLoadError(guidance)
    monkeypatch.setattr(snapshots, "read_workspace", reject)
    for _ in range(2):
        response = runtime.continuous_assurance_get(api.SYSTEM_ROUTE, "")
        assert response.status == 503
        assert response.payload["error"]["code"] == "snapshot-load-failed"
        assert response.payload["error"]["message"] == f"design-explorer.load-rejected: {guidance}"
    assert len(attempts) == 1
    assert not any(record.exc_info for record in caplog.records)
