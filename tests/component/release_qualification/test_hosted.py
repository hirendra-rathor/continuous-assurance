"""Check hosted placement and completion with real plans and retained-data contracts.

Synthetic smoke and journey observations exercise aggregation without installing
public releases. Process and workflow wiring are covered by integration tests.
"""

from copy import deepcopy

import pytest

from tools.release_qualification.completion import complete_execution, summary
from tools.release_qualification.contracts import QualificationError
from tools.release_qualification.hosted import RUNNERS, find_job, make_execution, smoke_placements, validate_execution
from tools.release_qualification.hosted_cli import dispatch_request
from tools.release_qualification.package_smoke import smoke_checks
from tools.release_qualification.plan import make_plan
from tests.component.release_qualification.test_plan import installed_result, request
from tests.component.release_qualification.test_journeys import successful_manual_result


pytestmark = pytest.mark.contract

IDENTITY = {"revision": "a" * 40, "run_id": "123", "attempt": 1}
SUCCESS = {"plan": "success", "qualify": "success"}


def execution(**changes):
    return make_execution(make_plan(request(journeys={"upgrade": "first-release"}, **changes)), **IDENTITY)


def receipts_for(execution):
    """Build synthetic complete evidence, including public routes, for aggregation."""
    plan = execution["plan"]
    _, manual = successful_manual_result()
    receipts = []
    for job in execution["jobs"]:
        case = next(case for case in plan["cases"] if case["id"] == job["case_id"])
        if job["operation"] == "smoke":
            result = installed_result(plan, case)
            result["artifact"].update(index="pypi", index_url="https://pypi.org/simple/",
                                      filename=result["artifact"]["filename"].replace("0.10.0rc1", "1.2.3"))
            result["installed"]["version"] = "1.2.3"
            checks = smoke_checks(None, case=case).checks
            for check in checks:
                check.update(outcome="passed", observed={"fixture": True}, commands=[0])
                check.pop("diagnostic", None)
            result.update(scope="runtime-smoke", outcome="passed", checks=checks, release_qualified=False)
        else:
            result = deepcopy(manual)
            result.update(plan_id=plan["plan_id"], case=case, outcome="passed")
            for index, route in enumerate(plan["journeys"]["routes"][:3]):
                item = deepcopy(manual["routes"][0])
                item["id"] = route["id"]
                for stage in item["stages"]:
                    if stage["id"] == "acquire":
                        stage["observed"]["candidate"].update(index="pypi", index_url="https://pypi.org/simple/")
                    if stage["id"].endswith("identity"):
                        stage["observed"]["artifact"].update(index="pypi", index_url="https://pypi.org/simple/")
                        if index:
                            stage["observed"]["payload"]["origin"] = None
                result["routes"][index] = item
        receipts.append({"execution_id": execution["execution_id"], "job_id": job["id"],
                         "operation": job["operation"], "result": result})
    return receipts


def complete(execution, receipts, jobs=None):
    return complete_execution(execution, receipts, jobs=SUCCESS if jobs is None else jobs, **IDENTITY)


def test_placement_preserves_stripes_and_schedules_each_minimum_separately():
    manifest = execution()
    jobs = manifest["jobs"]
    assert len(jobs) == 13  # Six native, four libc, two macOS, one reference journey.
    assert not manifest["blocked"]
    assert [(job["runner"], job["python"]) for job in jobs if "-native-" in job["id"] and job["operation"] == "smoke"] == [
        ("ubuntu-24.04", "3.11"), ("ubuntu-24.04-arm", "3.12"), ("macos-15-intel", "3.13"),
        ("macos-15", "3.14"), ("ubuntu-24.04", "3.15"), ("windows-2025", "3.11")]
    assert len([job for job in jobs if "@sha256:" in job["container"]]) == 4
    assert {(job["case_id"], job["runner"], job["container"]) for job in jobs if "-macos-" in job["id"]} == {
        ("Darwin-x86_64-macos-py3.13", "macos-15-intel", ""),
        ("Darwin-arm64-macos-py3.14", "macos-15", "")}
    assert jobs[-1]["operation"] == "journey" and jobs[-1]["case_id"] == "Linux-x86_64-native-py3.11"
    validate_execution(manifest, **IDENTITY)


@pytest.mark.parametrize("runner", ["macos-26", "macos-latest", "macos-15-intel"])
def test_different_or_unpinned_runner_cannot_cover_the_mac_minimum(monkeypatch, runner):
    monkeypatch.setitem(RUNNERS, "Darwin-arm64", runner)
    plan = make_plan(request(targets=["Darwin-arm64"], python_versions=["3.11"]))
    jobs, blocked = smoke_placements(plan)
    assert [job["case_id"] for job in jobs] == ["Darwin-arm64-native-py3.11"]
    assert [item["case_id"] for item in blocked] == ["Darwin-arm64-macos-py3.11"]


def test_windows_smoke_runs_natively_and_omitted_targets_remain_excluded():
    manifest = execution(targets=["Linux-x86_64", "Windows-x86_64"], python_versions=["3.11"])
    assert not manifest["blocked"]
    windows = [job for job in manifest["jobs"] if job["runner"] == "windows-2025"]
    assert [(job["case_id"], job["operation"], job["container"]) for job in windows] == [
        ("Windows-x86_64-native-py3.11", "smoke", "")]
    assert "Darwin-arm64" in {item["target"] for item in manifest["plan"]["exclusions"]}


@pytest.mark.parametrize("field,value", [("revision", "b" * 40), ("run_id", "124"), ("attempt", 2)])
def test_another_revision_run_or_partial_rerun_cannot_reuse_the_plan(field, value):
    with pytest.raises(QualificationError, match="execution-attempt"):
        validate_execution(execution(), **{**IDENTITY, field: value})


@pytest.mark.parametrize("fault,code", [("placement", "execution-mismatch"), ("digest", "execution-mismatch"),
                                       ("shape", "invalid-execution"), ("plan", "plan-mismatch")])
def test_modified_manifests_are_rejected(fault, code):
    manifest = execution()
    if fault == "placement": manifest["jobs"].pop()
    elif fault == "digest": manifest["execution_id"] = "0" * 64
    elif fault == "shape": manifest["attempt"] = 0
    else: manifest["plan"]["cases"].pop()
    with pytest.raises(QualificationError, match=code):
        validate_execution(manifest, **IDENTITY)


def test_missing_journeys_and_unknown_jobs_are_rejected():
    with pytest.raises(QualificationError, match="hosted-journeys"):
        make_execution(make_plan(request()), **IDENTITY)
    with pytest.raises(QualificationError, match="unknown-job"):
        find_job(execution(), "missing")


def test_missing_reference_placement_has_a_stable_diagnostic(monkeypatch):
    monkeypatch.delitem(RUNNERS, "Linux-x86_64")
    with pytest.raises(QualificationError, match="hosted-reference"):
        execution()


@pytest.mark.parametrize("jobs", [None, [], {}, {"plan": [], "qualify": "success"},
                                  {"plan": "unknown", "qualify": "success"}])
def test_malformed_actions_conclusions_fail_before_receipt_checks(jobs):
    with pytest.raises(QualificationError, match="hosted-job-status"):
        complete_execution(execution(), [{}], jobs=jobs, **IDENTITY)


def test_complete_selected_scope_never_claims_release_qualification():
    manifest = execution(index="pypi", version="1.2.3", targets=["Linux-x86_64"], python_versions=["3.11"])
    receipts = receipts_for(manifest)
    result = complete(manifest, receipts)
    assert result["outcome"] == "complete" and result["release_qualified"] is False
    assert result["exclusions"] == manifest["plan"]["exclusions"]
    assert complete(manifest, receipts[:-1])["outcome"] == "incomplete"
    assert "missing" in summary(complete(manifest, receipts[:-1]))


def test_unavailable_hosts_and_public_routes_remain_incomplete(monkeypatch):
    monkeypatch.delitem(RUNNERS, "Darwin-arm64")
    manifest = execution(index="pypi", version="1.2.3")
    assert {item["case_id"] for item in manifest["blocked"]} == {
        "Darwin-arm64-native-py3.14", "Darwin-arm64-macos-py3.14"}
    assert complete(manifest, receipts_for(manifest))["outcome"] == "incomplete"
    plan, result = successful_manual_result()
    manifest = make_execution(plan, **IDENTITY)
    receipt = {"execution_id": manifest["execution_id"], "job_id": manifest["jobs"][-1]["id"],
               "operation": "journey", "result": result}
    assert complete(manifest, [receipt])["incomplete"] == [receipt["job_id"]]


@pytest.mark.parametrize("state", ["failure", "cancelled", "skipped"])
def test_unsuccessful_actions_jobs_cannot_be_hidden_by_complete_receipts(state):
    manifest = execution(index="pypi", version="1.2.3", targets=["Linux-x86_64"], python_versions=["3.11"])
    result = complete(manifest, receipts_for(manifest), {"plan": "success", "qualify": state})
    assert result["outcome"] == "failed" and result["job_failures"] == ["qualify"]


@pytest.mark.parametrize("fault,code", [("attempt", "receipt-attempt"), ("duplicate", "duplicate-receipt"),
    ("job", "unknown-job"), ("operation", "receipt-operation"), ("case", "receipt-result"),
    ("version", "result-mismatch"), ("host", "result-mismatch"), ("checks", "invalid-receipt"),
    ("status", "hosted-job-status")])
def test_inconsistent_evidence_cannot_satisfy_completion(fault, code):
    manifest = execution(index="pypi", version="1.2.3", targets=["Linux-x86_64"], python_versions=["3.11"])
    receipts = receipts_for(manifest)
    jobs = SUCCESS
    if fault == "attempt": receipts[0]["execution_id"] = "0" * 64
    elif fault == "duplicate": receipts.append(deepcopy(receipts[0]))
    elif fault == "job": receipts[0]["job_id"] = "unknown"
    elif fault == "operation": receipts[0]["job_id"] = manifest["jobs"][-1]["id"]
    elif fault == "case": receipts[0]["result"]["plan_id"] = "0" * 64
    elif fault == "version": receipts[0]["result"]["installed"]["version"] = "9.0"
    elif fault == "host": receipts[0]["result"]["environment"]["architecture"] = "aarch64"
    elif fault == "checks": receipts[0]["result"]["checks"].pop()
    else: jobs = {"plan": "success"}
    with pytest.raises(QualificationError, match=code):
        complete(manifest, receipts, jobs)


def test_independent_failures_and_missing_evidence_are_all_reported():
    manifest = execution()
    receipts = [{"execution_id": manifest["execution_id"], "job_id": job["id"], "operation": job["operation"],
                 "diagnostic": {"code": "release-qualification.fixture", "message": "Startup failed."}}
                for job in manifest["jobs"][:2]]
    result = complete(manifest, receipts)
    assert len(result["failed"]) == 2 and len(result["missing"]) == 11
    assert not result["blocked"] and result["outcome"] == "failed"


def test_dispatch_translation_preserves_explicit_selection_and_artifact_input():
    value = dispatch_request({"version": "1.2.3", "index": "testpypi", "python_versions": "3.11, 3.12",
        "targets": "Linux-x86_64, Linux-aarch64", "upgrade": "previous-release", "previous_version": "1.0",
        "previous_index": "pypi", "latest_stable": False,
        "expected_artifacts": '[{"filename":"continuous_assurance-1.2.3-py3-none-manylinux_2_17_x86_64.whl","sha256":"' + "a" * 64 + '"}]'})
    plan = make_plan(value)
    assert plan["request"]["previous"] == {"version": "1.0", "index": "pypi"}
    assert plan["request"]["python_versions"] == ["3.11", "3.12"]
    assert plan["request"]["expected_artifacts"] == value["expected_artifacts"]


@pytest.mark.parametrize("targets,versions,valid", [
    ("", "3.11,3.12,3.13,3.14,3.15", True),
    ("Linux-x86_64", "3.11,3.12,3.13,3.14,3.15", True),
    ("Linux-x86_64,Linux-aarch64", "3.11,3.12,3.13,3.14,3.15", True),
    ("Linux-aarch64,Linux-x86_64", "3.11", True),
    ("Linux-aarch64", "3.11,3.12,3.13,3.14,3.15", False),
    ("Darwin-arm64", "3.11,3.12,3.13,3.14,3.15", False),
    ("Linux-aarch64,Linux-x86_64", "3.11,3.12,3.13,3.14,3.15", False),
])
def test_hosted_target_selection_explains_how_to_include_the_reference_case(targets, versions, valid):
    values = dispatch_request({"version": "1.2.3", "index": "testpypi", "python_versions": versions,
                               "targets": targets, "upgrade": "first-release"})
    if valid:
        manifest = make_execution(make_plan(values), **IDENTITY)
        assert manifest["jobs"][-1]["case_id"] == "Linux-x86_64-native-py3.11"
        if targets:
            assert manifest["plan"]["request"]["targets"] == targets.split(",")
    else:
        with pytest.raises(QualificationError, match="journey-reference.*Linux-x86_64.*first"):
            make_plan(values)


@pytest.mark.parametrize("inputs", [[], {}, {"unexpected": True}, {"version": "1", "index": "pypi", "python_versions": 3}])
def test_invalid_dispatch_form_has_a_stable_diagnostic(inputs):
    with pytest.raises(QualificationError, match="dispatch-inputs"):
        dispatch_request(inputs)
