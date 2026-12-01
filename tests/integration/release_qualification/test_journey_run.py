"""Exercise journey commands through real pip, venv, indexes and shell installation.

Small wheels carry the production upgrade adapter. Assistant setup, smoke and
plugin steps are substitutes here; the shared packaging test observes the real
installed application. Local-host plans deliberately bypass public reference-host
planning, so these offline fixtures cannot qualify a release.
"""

import hashlib
import json
from pathlib import Path
import platform
import sys
from zipfile import ZipFile

import pytest
import tomlkit

from tools.release_qualification import acquisition, journey_steps
from tools.release_qualification.contracts import ROOT, QualificationError
from tools.release_qualification.journey_contracts import initial_routes, validate_journey_result
from tools.release_qualification.journeys import _run_route, run_journeys
from tools.release_qualification.plan import make_plan
from tools.release_qualification.sandbox import Sandbox
from tools.release_qualification.preservation import HOSTS, config_path, profile_root, read_config, server_key, retain_options, plugin_inventory
from tools.release_qualification.skills_smoke import SERVER, SERVER_ARGS
from tests.integration.release_qualification.index_support import wheel, index
from tests.release_qualification_support import doctor_report, setup_reports, smoke_reports


@pytest.fixture
def journey(tmp_path, monkeypatch, request):
    arch = platform.machine().lower()
    arch = {"amd64": "x86_64", "arm64": "aarch64" if sys.platform == "linux" else "arm64"}.get(arch, arch)
    local = make_plan({"package": "continuous-assurance", "version": "0.10.0", "index": "pypi",
                      "python_versions": [f"3.{n}" for n in range(11, sys.version_info.minor + 1)],
                      "targets": [platform.system() + "-" + arch]})
    case = next(c for c in local["cases"] if c["environment"] == "native" and c["python"] == f"3.{sys.version_info.minor}")
    plan = make_plan({"package": "continuous-assurance", "version": "0.10.0", "index": "pypi",
                     "python_versions": ["3.11"], "targets": ["Linux-x86_64"],
                     "previous": {"version": "0.9.0", "index": "pypi"},
                     "journeys": {"upgrade": "previous-release", "latest_stable": True}})
    plan["cases"] = [case]
    plan["journeys"]["case_id"] = case["id"]
    root = tmp_path / "index"
    root.mkdir()
    with index(root) as url:
        monkeypatch.setitem(acquisition.INDEX_URLS, "pypi", url)
        monkeypatch.setitem(acquisition.INDEX_URLS, "testpypi", url)
        channel = root / "releases"
        channel.mkdir()
        helper = root / "managed_release.py"
        original = ROOT / "src/continuous_assurance/managed_release.py"
        helper.write_text(original.read_text().replace(
            'CHANNEL = f"https://raw.githubusercontent.com/{REPOSITORY}/refs/heads/main/distribution/releases"',
            f"CHANNEL = {channel.as_uri()!r}").replace('PYPI_INDEX = "https://pypi.org/simple/"', f"PYPI_INDEX = {url!r}"))
        for version in getattr(request, "param", ("0.9.0", "0.10.0")):
            path = wheel(root, version=version, platform=".".join(case["wheel_platforms"]))
            with ZipFile(path) as archive:
                files = {n: archive.read(n) for n in archive.namelist()}
            info = f"continuous_assurance-{version}.dist-info/"
            files[info + "METADATA"] += b"Project-URL: Source, https://github.com/hirendra-rathor/continuous-assurance\n"
            files["continuous_assurance/upgrade.py"] = (ROOT / "src/continuous_assurance/cli/upgrade.py").read_text().replace(
                'PYPI_INDEX = "https://pypi.org/simple/"', 'PYPI_INDEX = ' + repr(url)).encode()
            files["continuous_assurance/presentation.py"] = (ROOT / "src/continuous_assurance/cli/presentation.py").read_bytes()
            files["continuous_assurance/managed_release.py"] = helper.read_bytes()
            for module in ("process_executable.py", "private_workspace.py", "protected_state.py", "process_execution.py", "shell_commands.py"):
                files["continuous_assurance/" + module] = (ROOT / "src/continuous_assurance" / module).read_bytes()
            files["continuous_assurance/__main__.py"] = b'''import json
import sys
from pathlib import Path
from importlib.metadata import version
from .upgrade import main as upgrade

def main():
    if sys.argv[1:2] == ["upgrade"]:
        return upgrade(sys.argv[2:])
    if sys.argv[1:3] == ["setup", "--refresh"]:
        Path(sys.prefix, "refreshed").write_text(version("continuous-assurance"))
        print(json.dumps({"outcome": "ready", "integrations": [], "forgotten": [], "failures": []}))
        return 0
    print(version("continuous-assurance"))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
'''
            files[info + "entry_points.txt"] = b"[console_scripts]\nca = continuous_assurance.__main__:main\n"
            files[info + "RECORD"] = "".join(f"{n},,\n" for n in files).encode()
            with ZipFile(path, "w") as archive:
                for name, content in files.items():
                    archive.writestr(name, content)
            record = {"package": "continuous-assurance", "version": version, "dependencies": [],
                      "source": {"repository": "hirendra-rathor/continuous-assurance", "ref": "refs/heads/main",
                                 "workflow": ".github/workflows/publish-testpypi.yml", "revision": "a" * 40,
                                 "run_id": 12, "run_attempt": 1},
                      "wheels": {"native": {"filename": path.name, "version": version,
                                            "platform": ".".join(case["wheel_platforms"]), "artifact_id": 123,
                                            "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}}}
            (channel / (version + ".json")).write_text(json.dumps(record))
            if "rc" not in version:
                (channel / "stable.json").write_text(json.dumps({"version": version}))
        project = root / "simple/continuous-assurance"
        project.mkdir(parents=True)
        (project / "index.html").write_text("\n".join(
            f'<a href="/{p.name}#sha256={hashlib.sha256(p.read_bytes()).hexdigest()}">{p.name}</a>'
            for p in root.glob("*.whl")))
        installer = root / "installer.sh"
        installer.write_text((ROOT / "install.sh").read_text().replace("ca_index=https://pypi.org/simple/", "ca_index=" + url)
                             .replace("https://raw.githubusercontent.com/hirendra-rathor/continuous-assurance/refs/heads/main/src/continuous_assurance/managed_release.py",
                                      helper.as_uri()).replace(hashlib.sha256(original.read_bytes()).hexdigest(),
                                                               hashlib.sha256(helper.read_bytes()).hexdigest()))
        monkeypatch.setattr(journey_steps, "INSTALLER_URL", url.removesuffix("simple/") + "installer.sh")
        # These replacements are limited to assistant interactions, not install,
        # upgrade, activation, identity, preservation, process or evidence code.
        def setup(self, *, version=None, initial=False):
            for host in HOSTS:
                profile = profile_root(self.sandbox, host)
                settings = read_config(profile, host)
                settings[server_key(host)].setdefault(SERVER, {"command": str(self.sandbox.python), "args": SERVER_ARGS})
                config_path(profile, host).write_text(tomlkit.dumps(settings) if host == "codex" else json.dumps(settings))
            if initial:
                self.preserved = retain_options(self.sandbox)
            return setup_reports(version or self.request["version"])
        monkeypatch.setattr(journey_steps.JourneySteps, "setup", setup)

        def plugin(self, name, *, version=None):
            directory = self.sandbox.workspace / "plugins" / name
            directory.mkdir(parents=True)
            (directory / "fixture.txt").write_text(version or self.request["version"])
            files = self.plugins[str(directory)] = plugin_inventory(directory)
            return {"doctor": doctor_report(version or self.request["version"], self.sandbox.python, directory / "skills"), "files": files}
        monkeypatch.setattr(journey_steps.JourneySteps, "plugin", plugin)

        def smoke(self, *, role="candidate"):
            if role == "candidate" and self.route.endswith("upgrade"):
                assert (self.sandbox.venv / "refreshed").read_text() == "0.10.0"
            return smoke_reports(case, self.sandbox.venv, self.sandbox.workspace,
                                 self.request["version"] if role == "candidate" else self.request["previous"]["version"])
        monkeypatch.setattr(journey_steps.JourneySteps, "smoke", smoke)
        yield plan, case, root


@pytest.mark.parametrize("route_id", ["manual", "installer-default", "installer-custom", "installer-latest", "manual-upgrade", "automatic-upgrade"])
def test_documented_commands_reuse_runtime_and_keep_accurate_origins(tmp_path, journey, route_id):
    plan, case, _ = journey
    output_alias = tmp_path / "linked-output"
    output_alias.symlink_to(tmp_path, target_is_directory=True)
    attempt = Sandbox(output_alias / "runs", 60)
    result = {"scope": "journeys", "plan_id": plan["plan_id"], "case": case, "run_id": attempt.root.name,
              "outcome": "running", "routes": initial_routes(plan), "release_qualified": False}
    route = next(r for r in result["routes"] if r["id"] == route_id)
    def save():
        validate_journey_result(plan, result)
    _run_route(route, attempt, plan, case, sys.executable, 60, True, result, save)
    assert route["outcome"] == "passed", json.dumps(route, indent=2)
    output_alias.unlink()
    assert Path(route["workspace"]).is_relative_to(tmp_path.resolve() / "runs")
    validate_journey_result(plan, result)
    identities = [s["observed"] for s in route["stages"] if s["id"].endswith("identity")]
    assert len({s["runtime"] for s in identities}) == 1
    assert identities[-1]["installation"]["version"] == "0.10.0"
    assert all(s["artifact"]["sha256"] for s in identities)
    if route_id.endswith("upgrade"):
        assert identities[0]["installation"]["version"] == "0.9.0"
    assert all(s["payload"]["origin"] is None for s in identities) == (route_id.startswith("installer") or route_id == "automatic-upgrade")


def test_failed_route_retains_workspace_and_blocks_dependent_stages(tmp_path, journey):
    plan, case, root = journey
    for path in root.glob("*0.9.0*.whl"):
        path.unlink()
    attempt = Sandbox(tmp_path / "runs", 60)
    result = {"scope": "journeys", "plan_id": plan["plan_id"], "case": case, "run_id": attempt.root.name,
              "outcome": "running", "routes": initial_routes(plan), "release_qualified": False}
    route = next(r for r in result["routes"] if r["id"] == "automatic-upgrade")
    _run_route(route, attempt, plan, case, sys.executable, 60, False, result, lambda: validate_journey_result(plan, result))
    assert route["outcome"] == "failed"
    assert route["stages"][1]["outcome"] == "failed"
    assert route["stages"][1]["observed"]["candidate"]["filename"].startswith("continuous_assurance-0.10.0-")
    assert all(s["outcome"] == "blocked" for s in route["stages"][2:])
    assert Path(route["workspace"]).exists()
    assert (Path(route["evidence_directory"]) / "commands.json").is_file()


@pytest.mark.parametrize("journey", [("0.9.0", "0.10.0", "0.11.0", "0.12.0rc1")], indirect=True)
def test_latest_installer_rejects_a_newer_stable_selection(tmp_path, journey):
    plan, case, _ = journey
    attempt = Sandbox(tmp_path / "runs", 60)
    result = {"scope": "journeys", "plan_id": plan["plan_id"], "case": case, "run_id": attempt.root.name,
              "outcome": "running", "routes": initial_routes(plan), "release_qualified": False}
    route = next(r for r in result["routes"] if r["id"] == "installer-latest")
    _run_route(route, attempt, plan, case, sys.executable, 60, False, result, lambda: validate_journey_result(plan, result))
    stages = {stage["id"]: stage for stage in route["stages"]}
    assert route["outcome"] == "failed"
    assert stages["identity"]["diagnostic"]["code"] == "release-qualification.installation-identity"
    assert stages["identity"]["observed"]["installation"]["version"] == "0.11.0"
    assert all(stage["outcome"] == "blocked" for stage in route["stages"][4:])
    assert Path(route["workspace"]).exists()


def test_noop_activation_cannot_pass_from_the_harness_environment(tmp_path, journey, monkeypatch):
    plan, case, _ = journey
    activation = journey_steps.JourneySteps.activation
    def broken_activation(self):
        (self.sandbox.venv / "bin/activate").write_text(":\n")
        original = self.sandbox.env
        try:
            return activation(self)
        finally:
            assert self.sandbox.env is original
    monkeypatch.setattr(journey_steps.JourneySteps, "activation", broken_activation)
    attempt = Sandbox(tmp_path / "runs", 60)
    result = {"scope": "journeys", "plan_id": plan["plan_id"], "case": case, "run_id": attempt.root.name,
              "outcome": "running", "routes": initial_routes(plan), "release_qualified": False}
    route = result["routes"][0]
    _run_route(route, attempt, plan, case, sys.executable, 60, False, result, lambda: validate_journey_result(plan, result))
    assert route["outcome"] == "failed"
    assert route["stages"][4]["diagnostic"]["code"] == "release-qualification.journey-activation"
    assert all(stage["outcome"] == "blocked" for stage in route["stages"][5:])
    assert Path(route["workspace"]).exists()


def test_cli_attempt_rejects_unusable_host_independently_and_retries_fresh(tmp_path):
    plan = make_plan({"package": "continuous-assurance", "version": "0.10.0", "index": "pypi",
                      "python_versions": ["3.11"], "targets": ["Linux-x86_64"], "journeys": {"upgrade": "first-release"}})
    attempts = [run_journeys(plan, plan["journeys"]["case_id"], interpreter="/missing/python", output=tmp_path) for _ in range(2)]
    assert attempts[0][0] != attempts[1][0]
    for path, result in attempts:
        assert json.loads(path.read_text()) == result
        assert result["outcome"] == "failed"
        assert [r["outcome"] for r in result["routes"]] == ["failed"] * 3 + ["not-applicable"] * 2
        assert all(Path(r["workspace"]).exists() for r in result["routes"][:3])
    with pytest.raises(QualificationError, match="journey-reference"):
        run_journeys(plan, "wrong", interpreter=sys.executable, output=tmp_path)
