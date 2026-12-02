"""Check journey planning, retained evidence and profile preservation contracts.

These component cases use real schemas and temporary profiles. They do not run
candidate installation commands; process-bound journeys have integration coverage.
"""

from copy import deepcopy
import sys
from pathlib import Path

import pytest

from tools.release_qualification.contracts import QualificationError
from tools.release_qualification.journey_contracts import initial_routes, journey_coverage, overall_outcome, validate_journey_result
from tools.release_qualification.journey_steps import JourneySteps, selected_runtime
from tools.release_qualification.plan import make_plan
from tools.release_qualification.preservation import compare_profiles, seed_profiles, profile_root
from tools.release_qualification.sandbox import Sandbox
from tests.release_qualification_support import doctor_report, setup_reports, smoke_reports


def request(**updates):
    return {"package": "continuous-assurance", "version": "1.2.3", "index": "pypi", "python_versions": ["3.11"],
            "targets": ["Linux-x86_64"], "journeys": {"upgrade": "first-release"}, **updates}


def pending_result(plan):
    return {"scope": "journeys", "plan_id": plan["plan_id"], "case": plan["cases"][0], "run_id": "test-attempt",
            "outcome": "running", "release_qualified": False, "routes": initial_routes(plan)}


@pytest.mark.parametrize("index,previous,expected", [
    ("pypi", None, ["run"] * 3 + ["not-applicable"] * 2),
    ("testpypi", None, ["run", "pending", "pending", "not-applicable", "not-applicable"]),
    ("pypi", "pypi", ["run"] * 5),
    ("pypi", "testpypi", ["run"] * 4 + ["pending"]),
    ("testpypi", "testpypi", ["run", "pending", "pending", "run", "pending"]),
])
def test_planning_distinguishes_public_routes_and_explicit_first_release(index, previous, expected):
    values = request(index=index)
    if previous:
        values.update(previous={"version": "1.0", "index": previous}, journeys={"upgrade": "previous-release"})
    plan = make_plan(values)
    assert [r["disposition"] for r in plan["journeys"]["routes"]] == expected
    assert len(plan["cases"]) == len(make_plan({k: v for k, v in values.items() if k != "journeys"})["cases"])
    assert journey_coverage(plan, [pending_result(plan)])["outcome"] == "incomplete"
    assert journey_coverage(plan, [pending_result(plan)])["release_qualified"] is False


@pytest.mark.parametrize("updates,code", [
    ({"targets": ["Darwin-arm64"]}, "journey-reference"),
    ({"previous": {"version": "1.0", "index": "pypi"}}, "journey-baseline"),
    ({"journeys": {"upgrade": "previous-release"}}, "journey-baseline"),
    ({"version": "2.0rc1", "journeys": {"upgrade": "first-release", "latest_stable": True}}, "journey-latest"),
])
def test_rejected_journey_selections_have_stable_diagnostics(updates, code):
    with pytest.raises(QualificationError, match=code):
        make_plan(request(**updates))


@pytest.mark.parametrize("fault", ["plan", "case", "omit", "duplicate", "order", "stage", "false-pass", "disposition", "smoke", "identity", "failed", "aggregate"])
def test_retained_results_cannot_omit_requirements_or_claim_unobserved_success(fault):
    plan = make_plan(request(index="testpypi"))
    result = pending_result(plan)
    route = result["routes"][0]
    if fault == "plan": result["plan_id"] = "a" * 64
    elif fault == "case": result["case"] = {**result["case"], "python": "3.12"}
    elif fault == "omit": result["routes"].pop()
    elif fault == "duplicate": result["routes"][1] = deepcopy(route)
    elif fault == "order": result["routes"].reverse()
    elif fault == "stage": route["stages"].pop()
    elif fault == "false-pass": route["outcome"] = "passed"
    elif fault == "disposition": result["routes"][1]["outcome"] = "passed"
    elif fault == "failed": route["outcome"] = "failed"
    elif fault == "aggregate": result["outcome"] = "passed"
    else:
        for stage in route["stages"]:
            stage.update(outcome="passed", observed={})
            if stage["id"] == ("identity" if fault == "identity" else "smoke"):
                break
    with pytest.raises(QualificationError):
        validate_journey_result(plan, result)


def test_coverage_requires_one_selected_attempt_and_journey_plan():
    plan = make_plan(request())
    assert journey_coverage(plan, [])["missing"] == [plan["journeys"]["case_id"]]
    with pytest.raises(QualificationError, match="duplicate-result"):
        journey_coverage(plan, [pending_result(plan)] * 2)
    plain = request()
    plain.pop("journeys")
    with pytest.raises(QualificationError, match="journeys-not-selected"):
        journey_coverage(make_plan(plain), [])
    assert overall_outcome([{"outcome": "passed"}, {"outcome": "not-applicable"}]) == "passed"
    assert overall_outcome([{"outcome": "passed"}, {"outcome": "pending"}]) == "incomplete"
    assert overall_outcome([{"outcome": "failed"}, {"outcome": "blocked"}]) == "failed"


@pytest.mark.parametrize("host,damage", [(h, d) for h in ("codex", "claude") for d in ("settings", "skill")])
def test_preservation_detects_unrelated_settings_or_skill_changes(tmp_path, host, damage):
    sandbox = Sandbox(tmp_path, 5)
    before = seed_profiles(sandbox)
    assert compare_profiles(sandbox, before) == before
    root = profile_root(sandbox, host)
    path = root / ("config.toml" if host == "codex" else ".claude.json") if damage == "settings" else root / "skills/personal-note/SKILL.md"
    path.write_text(path.read_text().replace("keep this value", "changed") if damage == "settings" else "changed")
    with pytest.raises(QualificationError, match="journey-preservation"):
        compare_profiles(sandbox, before)


@pytest.mark.parametrize("route,expected", [("manual-upgrade", ["pip-install", "manual-refresh"]),
                                           ("automatic-upgrade", ["automatic-upgrade"])])
def test_upgrade_command_selection_never_repairs_automatic_refresh(tmp_path, monkeypatch, route, expected):
    sandbox = Sandbox(tmp_path, 5)
    calls = []
    def run(stage, args):
        calls.append((stage, [str(a) for a in args]))
        return "done"
    monkeypatch.setattr(sandbox, "run", run)
    steps = JourneySteps(sandbox, {"request": request()}, {}, route, sys.executable, lambda value: None)
    monkeypatch.setattr(steps, "install", lambda **kw: {"output": run("pip-install", [])})
    steps.upgrade()
    assert [c[0] for c in calls] == expected
    assert calls[-1][1][-2:] == (["--version", "1.2.3"] if route == "automatic-upgrade" else ["setup", "--refresh"])


def test_runtime_selection_restores_state_on_failure(tmp_path):
    sandbox = Sandbox(tmp_path, 5)
    original = sandbox.venv, sandbox.python, sandbox.env
    with pytest.raises(RuntimeError), selected_runtime(sandbox, tmp_path / "new runtime"):
        assert sandbox.venv == tmp_path / "new runtime"
        raise RuntimeError("operation failed")
    assert (sandbox.venv, sandbox.python, sandbox.env) == original


def successful_manual_result():
    """Retained-data fixture only; no commands or public qualification took place."""
    from tools.release_qualification.preservation import RETAINED_OPTIONS
    plan = make_plan(request(index="testpypi"))
    result = pending_result(plan)
    route = result["routes"][0]
    route.update(outcome="passed", workspace="/qualification/workspace")
    runtime = route["workspace"] + "/runtime"
    artifact = {"filename": f"continuous_assurance-1.2.3-py3-none-{result['case']['wheel_platforms'][0]}.whl",
                "sha256": "a" * 64, "index": "testpypi", "index_url": "https://test.pypi.org/simple/", "publisher_verified": False}
    host = {"system": "Linux", "architecture": "x86_64", "python": "3.11.0", "implementation": "CPython",
            "os_version": "fixture", "libc_name": "glibc", "libc_version": "2.35"}
    installed = {"version": "1.2.3", "prefix": runtime, "base_prefix": "/base", "user_site": False, "editable": False,
                 "distribution_root": runtime + "/lib", "module_paths": {"continuous_assurance": runtime + "/lib/module.py"},
                 "package_roots": [runtime + "/lib"], "sys_path": [runtime + "/lib"],
                 "dependencies": [], "python": runtime + "/bin/python", "pip_version": "25"}
    identity = {"artifact": artifact, "runtime": runtime, "runtime_host": host, "installation": installed,
                "expected_files": {"module.py": "b" * 64}, "payload": {"files": {"module.py": "b" * 64},
                "origin": {"archive_info": {"hashes": {"sha256": "a" * 64}}}}}
    profiles = {host: {"settings": {"personal": True}, "skill_files": {"SKILL.md": "c" * 64}, "personal_options": {}}
                for host in ("codex", "claude")}
    expected_profiles = deepcopy(profiles)
    for name in expected_profiles:
        expected_profiles[name]["personal_options"] = RETAINED_OPTIONS[name]
    plugins = {}
    for stage in route["stages"]:
        stage.update(outcome="passed", commands=[0], observed={"fixture": True})
        if stage["id"] == "environment": stage["observed"] = {"host": host, "profiles_before": profiles}
        elif stage["id"] == "acquire": stage["observed"] = {"candidate": artifact}
        elif stage["id"].endswith("identity"): stage["observed"] = deepcopy(identity)
        elif stage["id"] == "activation":
            stage["observed"] = {"shell": {"python": installed["python"], "prefix": runtime, "virtual_env": runtime},
                                 "command": runtime + "/bin/ca", "version": "1.2.3"}
        elif stage["id"].endswith("setup"): stage["observed"] = setup_reports("1.2.3")
        elif stage["id"].endswith("smoke"): stage["observed"] = smoke_reports(result["case"], runtime, route["workspace"], "1.2.3")
        elif stage["id"].endswith("plugin"):
            directory = Path(route["workspace"]) / "plugins" / ("repeated" if stage["id"] == "repeat-plugin" else "portable")
            files = plugins[str(directory)] = {"plugin.json": "d" * 64}
            stage["observed"] = {"doctor": doctor_report("1.2.3", installed["python"], directory / "skills"), "files": files}
        elif "preservation" in stage["id"]:
            stage["observed"] = {"expected_profiles": deepcopy(expected_profiles), "profiles": deepcopy(expected_profiles),
                                 "expected_plugins": deepcopy(plugins), "plugins": deepcopy(plugins)}
    result["outcome"] = "incomplete"  # Public routes on this TestPyPI plan remain pending.
    validate_journey_result(plan, result)
    return plan, result


def test_retained_journey_validation_does_not_access_producer_paths(monkeypatch):
    plan, result = successful_manual_result()
    route = result["routes"][0]
    stage = next(stage for stage in route["stages"] if stage["id"] == "identity")
    installation = stage["observed"]["installation"]
    base = Path(installation["base_prefix"])
    workspace = Path(route["workspace"])
    installation["sys_path"].append(str(base / "lib/python3.11/lib-dynload"))

    def guard(operation):
        def checked(path, *args, **kwargs):
            if path.is_relative_to(workspace) or path.is_relative_to(base):
                pytest.fail(f"Reporter called {operation.__name__} on producer path {path}")
            return operation(path, *args, **kwargs)
        return checked

    for name in ("resolve", "stat", "open", "exists", "is_file", "is_dir"):
        monkeypatch.setattr(Path, name, guard(getattr(Path, name)))
    validate_journey_result(plan, result)


@pytest.mark.parametrize("path", ["/base/../outside", "relative/lib", "/base/lib/site-packages", "/other-base/lib"])
def test_retained_search_path_must_belong_to_the_recorded_runtime_or_standard_library(path):
    plan, result = successful_manual_result()
    stage = next(stage for stage in result["routes"][0]["stages"] if stage["id"] == "identity")
    stage["observed"]["installation"]["sys_path"].append(path)
    with pytest.raises(QualificationError, match="journey-result-mismatch"):
        validate_journey_result(plan, result)


@pytest.mark.parametrize("fault", ["acquisition", "runtime", "module", "smoke-missing", "smoke-shape", "smoke-failed", "origin", "payload"])
def test_coverage_rechecks_the_acquired_bytes_isolation_and_smoke_shape(fault):
    plan, result = successful_manual_result()
    stages = {s["id"]: s for s in result["routes"][0]["stages"]}
    identity = stages["identity"]["observed"]
    if fault == "acquisition": identity["artifact"]["sha256"] = "c" * 64
    elif fault == "runtime": identity["runtime"] = "/other-runtime"
    elif fault == "module": identity["installation"]["module_paths"]["continuous_assurance"] = "/checkout/module.py"
    elif fault == "origin": identity["payload"]["origin"] = None
    elif fault == "payload": identity["payload"]["files"] = {}
    elif fault == "smoke-missing": stages["smoke"]["observed"] = {}
    elif fault == "smoke-shape": stages["smoke"]["observed"]["checks"] = [4]
    else:
        check = stages["smoke"]["observed"]["checks"][0]
        check.update(outcome="failed", diagnostic={"code": "release-qualification.fixture", "message": "Failure"})
    with pytest.raises(QualificationError):
        validate_journey_result(plan, result)


@pytest.mark.parametrize("fault", ["missing", "python", "architecture"])
def test_runtime_host_must_be_recorded_and_match_the_case(fault):
    plan, result = successful_manual_result()
    observed = result["routes"][0]["stages"][3]["observed"]
    if fault == "missing":
        observed.pop("runtime_host")
    else:
        observed["runtime_host"][fault] = "3.12.0" if fault == "python" else "aarch64"
    with pytest.raises(QualificationError, match="journey-result-mismatch"):
        validate_journey_result(plan, result)


def test_runtime_host_failure_retains_observation_before_installation_probe(tmp_path, monkeypatch):
    import json
    plan = make_plan(request())
    sandbox = Sandbox(tmp_path, 5)
    observations, calls = [], []
    steps = JourneySteps(sandbox, plan, plan["cases"][0], "installer-default", sys.executable, observations.append)
    steps.wheels["candidate"] = None, {}, request()
    host = {"system": "Linux", "architecture": "x86_64", "python": "3.12.0", "implementation": "CPython"}
    def run(stage, args):
        calls.append(stage)
        return json.dumps(host)
    monkeypatch.setattr(sandbox, "run", run)
    with pytest.raises(QualificationError, match="environment-mismatch"):
        steps.identity(index=True)
    assert calls == ["observe-runtime"]
    assert observations[0]["runtime_host"] == host
    assert "installation" not in observations[0]


@pytest.mark.parametrize("stage_id", ["activation", "setup", "plugin", "preservation"])
def test_passed_stages_require_their_actual_observation_fields(stage_id):
    plan, result = successful_manual_result()
    stage = next(s for s in result["routes"][0]["stages"] if s["id"] == stage_id)
    stage["observed"] = {"fixture": True}
    with pytest.raises(QualificationError, match="journey-result-mismatch"):
        validate_journey_result(plan, result)


@pytest.mark.parametrize("fault", ["activation", "setup-host", "setup-version", "plugin-outcome", "plugin-checks",
    "plugin-version", "plugin-python", "plugin-files", "profiles", "profile-options", "profile-baseline",
    "plugins", "plugin-baseline", "earlier-export", "registration-prefix", "registration-command", "doctor-python", "doctor-config"])
def test_coverage_rejects_contradictory_stage_observations(fault):
    plan, result = successful_manual_result()
    observed = {s["id"]: s["observed"] for s in result["routes"][0]["stages"]}
    preserved = observed["preservation"]
    checks = {c["id"]: c["observed"] for c in observed["smoke"]["checks"]}
    if fault == "activation": observed["activation"]["shell"]["virtual_env"] = "/other"
    elif fault == "setup-host": observed["setup"].pop("claude")
    elif fault == "setup-version": observed["setup"]["codex"]["software_release"] = "0.1.0"
    elif fault == "plugin-outcome": observed["plugin"]["doctor"]["outcome"] = "fail"
    elif fault == "plugin-checks": observed["plugin"]["doctor"]["checks"].pop()
    elif fault == "plugin-version": observed["plugin"]["doctor"]["software_release"] = "0.1.0"
    elif fault == "plugin-python": observed["plugin"]["doctor"]["python"] = "/other/bin/python"
    elif fault == "plugin-files": observed["plugin"]["files"] = {}
    elif fault == "profiles": preserved["profiles"]["codex"]["settings"] = {}
    elif fault == "profile-options": preserved["profiles"]["claude"]["personal_options"] = {}
    elif fault == "profile-baseline":
        for field in ("profiles", "expected_profiles"):
            preserved[field]["codex"]["settings"] = {"replaced": True}
    elif fault == "plugins": preserved["plugins"] = {}
    elif fault == "plugin-baseline":
        for field in ("plugins", "expected_plugins"):
            preserved[field] = {"another-directory": {"plugin.json": "e" * 64}}
    elif fault == "earlier-export":
        for field in ("plugins", "expected_plugins"):
            observed["repeat-preservation"][field].pop("/qualification/workspace/plugins/portable")
    elif fault == "registration-prefix": checks["codex-registration"]["python_prefix"] = "/other"
    elif fault == "registration-command": checks["claude-registration"]["registration"]["command"] = "/other/bin/python"
    elif fault == "doctor-python": checks["codex-doctor"]["python"] = "/other/bin/python"
    else: checks["claude-doctor"]["mcp"]["config_file"] = "/other/.claude.json"
    with pytest.raises(QualificationError, match="journey-result-mismatch"):
        validate_journey_result(plan, result)


def test_preservation_observation_does_not_gain_later_exports(tmp_path):
    sandbox = Sandbox(tmp_path, 5)
    steps = JourneySteps(sandbox, {"request": request()}, {}, "manual", sys.executable, lambda value: None)
    steps.preserved = seed_profiles(sandbox)
    first = steps.preservation()
    steps.plugins["later-export"] = {"file": "digest"}
    assert first["expected_plugins"] == {}


def test_repeated_identity_cannot_switch_to_another_isolated_runtime():
    import json
    plan, result = successful_manual_result()
    stage = next(s for s in result["routes"][0]["stages"] if s["id"] == "repeat-identity")
    original = stage["observed"]["runtime"]
    stage["observed"] = json.loads(json.dumps(stage["observed"]).replace(original, original + "-replacement"))
    with pytest.raises(QualificationError, match="must reuse the route's runtime"):
        validate_journey_result(plan, result)


def test_interrupted_attempt_records_failure_and_does_not_start_later_routes(tmp_path, monkeypatch):
    from tools.release_qualification.journeys import run_journeys
    def interrupt(self):
        raise KeyboardInterrupt
    monkeypatch.setattr(JourneySteps, "environment", interrupt)
    plan = make_plan(request())
    _, result = run_journeys(plan, plan["journeys"]["case_id"], interpreter=sys.executable, output=tmp_path)
    assert result["outcome"] == "failed"
    assert [r["outcome"] for r in result["routes"]] == ["failed", "blocked", "blocked", "not-applicable", "not-applicable"]
    assert result["routes"][0]["stages"][0]["diagnostic"]["code"] == "release-qualification.interrupted"


@pytest.mark.parametrize("operation,code", [("activation", "journey-activation"), ("setup", "journey-setup"),
                                           ("plugin", "journey-plugin"), ("smoke", "journey-smoke")])
def test_command_postconditions_reject_invalid_reports(tmp_path, monkeypatch, operation, code):
    from tools.release_qualification import journey_steps
    sandbox = Sandbox(tmp_path, 5)
    observations = []
    plan = make_plan(request())
    steps = JourneySteps(sandbox, plan, plan["cases"][0], "manual", sys.executable, observations.append)
    monkeypatch.setattr(sandbox, "run", lambda *args: "[]")
    def failed_smoke(*args, **kwargs):
        checks = [{"outcome": "failed"}]
        kwargs["checker"].progress(checks)
        return checks
    monkeypatch.setattr(journey_steps, "run_smoke_checks", failed_smoke)
    with pytest.raises(QualificationError, match=code):
        getattr(steps, operation)("export") if operation == "plugin" else getattr(steps, operation)()
    assert observations


@pytest.mark.parametrize("fault,code", [("layout", "journey-wheel-layout"), ("payload", "journey-payload"), ("origin", "journey-origin")])
def test_installed_payload_rejections_retain_available_observations(tmp_path, monkeypatch, fault, code):
    import hashlib
    import json
    from zipfile import ZipFile
    sandbox = Sandbox(tmp_path, 5)
    observations = []
    plan = make_plan(request())
    steps = JourneySteps(sandbox, plan, plan["cases"][0], "manual", sys.executable, observations.append)
    root = str(sandbox.venv)
    installation = {"version": "1.2.3", "prefix": root, "base_prefix": "/base", "user_site": False, "editable": False,
                    "distribution_root": root, "module_paths": {"module": root + "/module.py"}, "package_roots": [root],
                    "sys_path": [root], "dependencies": [], "python": str(sandbox.python), "pip_version": "25"}
    wheel_path = sandbox.root / "fixture.whl"
    with ZipFile(wheel_path, "w") as archive:
        archive.writestr("../escape.py" if fault == "layout" else "module.py", "content")
    artifact = {"sha256": "a" * 64}
    steps.wheels["candidate"] = wheel_path, artifact, request()
    payload = {"files": {"module.py": "wrong" if fault == "payload" else hashlib.sha256(b"content").hexdigest()},
               "origin": None if fault == "origin" else {"archive_info": {"hashes": {"sha256": "a" * 64}}}}
    host = {"system": "Linux", "architecture": "x86_64", "python": "3.11.0", "implementation": "CPython"}
    reports = {"observe-runtime": host, "installed-identity": installation, "compare-payload": payload}
    monkeypatch.setattr(sandbox, "run", lambda stage, args: json.dumps(reports[stage]))
    with pytest.raises(QualificationError, match=code):
        steps.identity()
    assert observations[0]["installation"] == installation
    if fault != "layout":
        assert observations[-1]["payload"] == payload


def test_changed_portable_export_fails_preservation_with_both_inventories(tmp_path):
    from tools.release_qualification.preservation import plugin_inventory
    sandbox = Sandbox(tmp_path, 5)
    observations = []
    steps = JourneySteps(sandbox, {"request": request()}, {}, "manual", sys.executable, observations.append)
    steps.preserved = seed_profiles(sandbox)
    export = sandbox.workspace / "export"
    export.mkdir()
    member = export / "plugin.json"
    member.write_text("previous release")
    steps.plugins[str(export)] = plugin_inventory(export)
    member.write_text("unexpected update")
    with pytest.raises(QualificationError, match="journey-preservation"):
        steps.preservation()
    assert observations[-1]["plugins"][str(export)] != observations[-1]["expected_plugins"][str(export)]


def test_setup_requests_json_for_each_preserved_assistant_profile(tmp_path, monkeypatch):
    import json
    sandbox = Sandbox(tmp_path, 5)
    observations, calls = [], []
    steps = JourneySteps(sandbox, {"request": request()}, {}, "manual", sys.executable, observations.append)
    steps.preserved = seed_profiles(sandbox)
    reports = setup_reports("1.2.3")

    def run(stage, arguments):
        host = arguments[arguments.index("--assistant") + 1]
        calls.append((stage, host))
        assert arguments[-2:] == ["--format", "json"]
        assert arguments[arguments.index("--profile-root") + 1] == profile_root(sandbox, host)
        return json.dumps(reports[host])

    monkeypatch.setattr(sandbox, "run", run)
    assert steps.setup() == reports
    assert calls == [("setup-codex", "codex"), ("setup-claude", "claude")]
    assert observations[-1] == reports
