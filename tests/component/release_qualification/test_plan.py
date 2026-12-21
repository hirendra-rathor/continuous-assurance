"""Exercise qualification request, plan, and coverage contracts at component scope.

Real repository schemas and wheel declarations govern synthetic inputs and
results. These offline cases never download or qualify a release artifact.
"""

from copy import deepcopy
import json
from pathlib import Path

import pytest

from tools.release_qualification.__main__ import main
from tools.release_qualification.contracts import ROOT, QualificationError, validate
from tools.release_qualification.plan import make_plan, validate_plan, installation_coverage, _compatibility
from tools.validate_schemas import validate as validate_schemas


def request(**changes):
    return {"package": "continuous-assurance", "version": "0.10.0rc1", "index": "testpypi",
            "python_versions": ["3.11", "3.12", "3.13", "3.14", "3.15"], **changes}


def installed_result(plan, case):
    system, architecture = case["target"].split("-")
    os_version = "15.8.3" if system == "Darwin" else ""
    libc = case["environment"] if case["environment"] in {"musl", "glibc"} else ""
    return {"scope": "installation", "plan_id": plan["plan_id"], "case": case,
            "run_id": case["id"], "workspace": "/tmp/example", "stage": "complete", "outcome": "installed",
            "artifact": {"filename": "continuous_assurance-0.10.0rc1-py3-none-" + ".".join(case["wheel_platforms"]) + ".whl", "sha256": "a" * 64, "index": "testpypi",
                         "index_url": "https://test.pypi.org/simple/", "publisher_verified": False},
            "environment": {"system": system, "architecture": architecture, "python": case["python"] + ".1",
                            "implementation": "CPython", "os_version": os_version, "libc_name": libc,
                            "libc_version": case["minimum"] if libc else ""},
            "installed": {"version": "0.10.0rc1", "distribution_root": "/tmp/example/site-packages",
                          "module_paths": {"continuous_assurance": "/tmp/example/site-packages/continuous_assurance"},
                          "dependencies": [], "python": "/tmp/example/bin/python", "pip_version": "25.0"}}


def test_stripes_python_versions_and_retains_advertised_minimums():
    plan = make_plan(request())
    native = [case for case in plan["cases"] if case["environment"] == "native"]
    assert [(case["target"], case["python"]) for case in native] == [
        ("Linux-x86_64", "3.11"), ("Linux-aarch64", "3.12"),
        ("Darwin-x86_64", "3.13"), ("Darwin-arm64", "3.14"), ("Linux-x86_64", "3.15"),
        ("Windows-x86_64", "3.11")]
    assert {(case["target"], case["environment"], case["minimum"]) for case in plan["cases"] if "minimum" in case} == {
        ("Linux-x86_64", "glibc", "2.17"), ("Linux-aarch64", "glibc", "2.17"),
        ("Linux-x86_64", "musl", "1.2"), ("Linux-aarch64", "musl", "1.2"),
        ("Darwin-x86_64", "macos", "15.0"), ("Darwin-arm64", "macos", "15.0")}
    assert plan == make_plan(request())
    validate_plan(plan)


def test_fewer_python_versions_still_cover_each_target_and_windows_is_never_dropped():
    plan = make_plan(request(python_versions=["3.11"], targets=["Linux-x86_64", "Windows-x86_64"]))
    assert [(case["target"], case["wheel_platforms"]) for case in plan["cases"] if case["target"].startswith("Windows")] == [
        ("Windows-x86_64", ["win_amd64"])]
    assert "Darwin-arm64" in {item["target"] for item in plan["exclusions"]}


def test_windows_only_request_covers_each_selected_python_minor():
    plan = make_plan(request(python_versions=["3.11", "3.12"], targets=["Windows-x86_64"]))
    assert [case["id"] for case in plan["cases"]] == ["Windows-x86_64-native-py3.11", "Windows-x86_64-native-py3.12"]


@pytest.mark.parametrize("changes,code", [
    ({"package": "other"}, "invalid-request"),
    ({"index": "https://mirror.example"}, "invalid-request"),
    ({"version": ">=1"}, "invalid-version"),
    ({"version": "1.0+local"}, "invalid-version"),
    ({"python_versions": ["3.12"]}, "python-coverage"),
    ({"python_versions": ["3.11", "3.13"]}, "python-coverage"),
    ({"python_versions": ["3.12", "3.11"]}, "python-coverage"),
    ({"python_versions": ["3.11", "3.11"]}, "invalid-request"),
    ({"python_versions": ["3.11\n"]}, "invalid-request"),
    ({"targets": []}, "invalid-request"),
    ({"targets": ["Linux-x86_64", "Linux-x86_64"]}, "invalid-request"),
    ({"previous": {"version": "0.10.0", "index": "pypi"}}, "invalid-previous"),
    ({"previous": {"version": "latest", "index": "pypi"}}, "invalid-version"),
    ({"expected_artifacts": [{"filename": "other-1-py3-none-any.whl", "sha256": "a" * 64}]}, "invalid-artifact"),
    ({"expected_artifacts": [{"filename": "not-a-wheel.whl", "sha256": "a" * 64}]}, "invalid-artifact"),
    ({"expected_artifacts": [{"filename": "candidate.whl", "sha256": "broken"}]}, "invalid-request"),
])
def test_invalid_requests_fail_before_a_plan_is_created(changes, code):
    with pytest.raises(QualificationError, match="release-qualification." + code):
        make_plan(request(**changes))


def test_publisher_artifacts_and_previous_index_are_preserved():
    artifact = {"filename": "continuous_assurance-0.10.0rc1-py3-none-manylinux_2_17_x86_64.whl", "sha256": "b" * 64}
    plan = make_plan(request(expected_artifacts=[artifact], previous={"version": "0.9", "index": "pypi"}))
    assert plan["request"]["expected_artifacts"] == [artifact]
    assert plan["request"]["previous"] == {"version": "0.9", "index": "pypi"}
    with pytest.raises(QualificationError, match="duplicate-artifact"):
        make_plan(request(expected_artifacts=[artifact, artifact]))


def test_coverage_distinguishes_missing_failed_and_complete_without_release_approval():
    plan = make_plan(request())
    results = [installed_result(plan, case) for case in plan["cases"]]
    assert installation_coverage(plan, results)["outcome"] == "complete"
    assert installation_coverage(plan, results)["release_qualified"] is False
    assert installation_coverage(plan, results)["exclusions"] == plan["exclusions"]
    assert installation_coverage(plan, results[:-1])["missing"] == [plan["cases"][-1]["id"]]
    results[0].update(outcome="failed", stage="download", diagnostic={"code": "release-qualification.command-failed", "message": "no wheel"})
    assert installation_coverage(plan, results)["outcome"] == "failed"
    results[0].update(outcome="running")
    assert installation_coverage(plan, results)["failed"] == [plan["cases"][0]["id"]]


@pytest.mark.parametrize("fault,code", [("duplicate", "duplicate-result"), ("foreign", "result-mismatch"),
                                        ("changed", "result-mismatch"), ("observed-host", "result-mismatch"), ("missing-evidence", "invalid-result")])
def test_coverage_rejects_evidence_that_cannot_establish_a_case(fault, code):
    plan = make_plan(request())
    result = installed_result(plan, deepcopy(plan["cases"][0]))
    results = [result]
    if fault == "duplicate": results.append(result)
    if fault == "foreign": result["plan_id"] = "a" * 64
    if fault == "changed": result["case"]["python"] = "3.19"
    if fault == "observed-host": result["environment"]["python"] = "3.19.0"
    if fault == "missing-evidence": del result["artifact"]
    with pytest.raises(QualificationError, match=code):
        installation_coverage(plan, results)


def test_plan_content_and_support_drift_require_replanning():
    plan = make_plan(request())
    plan["cases"].pop()
    with pytest.raises(QualificationError, match="plan-mismatch"): validate_plan(plan)
    plan = make_plan(request())
    plan["support_digest"] = "a" * 64
    with pytest.raises(QualificationError, match="plan-mismatch"): validate_plan(plan)


def test_unknown_platform_claims_fail_instead_of_omitting_compatibility():
    with pytest.raises(QualificationError, match="unsupported-wheel-tag"):
        list(_compatibility(["manylinux_unknown"]))
    assert list(_compatibility(["win_amd64"])) == []


@pytest.mark.parametrize("field,value", [("version", "0.9.0"), ("version", "invalid"), ("index", "pypi"),
                                        ("filename", "bad.whl"), ("index_url", "https://wrong.invalid"), ("publisher_verified", True)])
def test_coverage_checks_the_installed_candidate_identity(field, value):
    plan = make_plan(request())
    result = installed_result(plan, plan["cases"][0])
    result["installed" if field == "version" else "artifact"][field] = value
    with pytest.raises(QualificationError, match="result-mismatch"):
        installation_coverage(plan, [result])


def test_contracts_and_embedded_examples_validate():
    assert validate_schemas(ROOT, [Path("contracts/release-qualification")]) == []
    validate("request", request())


def test_cli_plan_is_offline_and_does_not_overwrite(tmp_path, capsys):
    path, output = tmp_path / "request.yaml", tmp_path / "plan.json"
    path.write_text(json.dumps(request()))
    assert main(["plan", "--request", str(path), "--output", str(output)]) == 0
    original = output.read_bytes()
    assert json.loads(original)["request"]["version"] == "0.10.0rc1"
    assert main(["plan", "--request", str(path), "--output", str(output)]) == 2
    assert output.read_bytes() == original
    assert main(["coverage", "--plan", str(output)]) == 1
    capsys.readouterr()
    path.write_text("package: continuous-assurance\npackage: duplicate\n")
    assert main(["plan", "--request", str(path)]) == 2
    assert "release-qualification.unreadable-input" in capsys.readouterr().err


def test_coverage_compares_normalized_installed_versions():
    plan = make_plan(request())
    results = [installed_result(plan, case) for case in plan["cases"]]
    results[0]["installed"]["version"] = "0.10.0RC1"
    assert installation_coverage(plan, results)["outcome"] == "complete"
