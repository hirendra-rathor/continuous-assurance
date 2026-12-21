"""Qualify the release harness across real pip, venv, and loopback HTTP boundaries.

Tiny wheels substitute application contents. These offline integration cases
establish harness isolation and failure behavior, not public release readiness.
"""

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import platform
import socket
import subprocess
import sys
from zipfile import ZipFile

import pytest

from tools.release_qualification import acquisition, install
from tools.release_qualification.__main__ import main
from tools.release_qualification.contracts import ROOT, QualificationError
from tools.release_qualification.install import install_case, verify_installation
from tools.release_qualification.plan import make_plan
from tools.release_qualification.sandbox import HOST_PROBE, Sandbox, check_host
from tests.integration.release_qualification.index_support import VERSION, wheel, publish, index


@pytest.fixture
def candidate(tmp_path, monkeypatch):
    system = platform.system()
    arch = platform.machine().lower()
    arch = {
        "amd64": "x86_64",
        "arm64": "aarch64" if system == "Linux" else "arm64",
    }.get(arch, arch)
    target = system + "-" + arch
    request = {
        "package": "continuous-assurance",
        "version": VERSION,
        "index": "testpypi",
        "python_versions": [
            f"3.{minor}" for minor in range(11, sys.version_info.minor + 1)
        ],
        "targets": [target],
    }
    plan = make_plan(request)
    if not plan["cases"][0]["wheel_platforms"]:
        pytest.skip("Candidate fixture requires a currently packaged native target.")
    case = next(
        item
        for item in plan["cases"]
        if item["python"] == f"3.{sys.version_info.minor}"
        and item["environment"] == "native"
    )
    candidate_root, dependency_root = tmp_path / "candidate", tmp_path / "dependencies"
    candidate_root.mkdir()
    dependency_root.mkdir()
    selected = wheel(
        candidate_root,
        platform=".".join(case["wheel_platforms"]),
        requires=["qualification-dependency==1.0"],
    )
    publish(candidate_root, selected)
    dependency = wheel(dependency_root, name="qualification-dependency", version="1.0")
    publish(dependency_root, dependency, "qualification-dependency")
    # Same package/version on another index must never replace the selected bytes.
    other = wheel(
        dependency_root,
        platform=".".join(case["wheel_platforms"]),
        requires=["qualification-dependency==1.0"],
        marker="wrong-index",
    )
    publish(dependency_root, other)
    with index(candidate_root) as source, index(dependency_root) as dependencies:
        monkeypatch.setitem(acquisition.INDEX_URLS, "testpypi", source)
        monkeypatch.setitem(acquisition.INDEX_URLS, "pypi", dependencies)
        yield plan, case, selected, dependency_root


def invoke(tmp_path, candidate, **options):
    plan, case, _, _ = candidate
    return install_case(
        plan,
        case["id"],
        interpreter=sys.executable,
        output=tmp_path / "runs",
        **options,
    )


def test_real_installation_ignores_ambient_configuration_and_records_selected_bytes(
    tmp_path, candidate, monkeypatch, capsys
):
    plan, case, selected, _ = candidate
    original_profile = tmp_path / "personal-profile"
    original_profile.mkdir()
    (original_profile / "sentinel").write_text("preserve")
    hostile_config = tmp_path / "pip.conf"
    hostile_config.write_text("[global]\nno-index = true\n")
    for key, value in {
        "PIP_CONFIG_FILE": str(hostile_config),
        "PIP_NO_INDEX": "1",
        "PIP_EXTRA_INDEX_URL": "http://wrong.invalid",
        "PIP_CONSTRAINT": "/does/not/exist",
        "PYTHONPATH": str(ROOT / "src"),
        "CODEX_HOME": str(original_profile),
        "CLAUDE_CONFIG_DIR": str(original_profile),
        "OPA": "/host/opa",
        "PIP_FIND_LINKS": str(tmp_path),
    }.items():
        monkeypatch.setenv(key, value)
    expected = {
        "filename": selected.name,
        "sha256": hashlib.sha256(selected.read_bytes()).hexdigest(),
    }
    plan = make_plan({**plan["request"], "expected_artifacts": [expected]})
    plan_path = tmp_path / "plan.json"
    plan_path.write_text(json.dumps(plan))
    assert (
        main(
            [
                "install",
                "--plan",
                str(plan_path),
                "--case",
                case["id"],
                "--python",
                sys.executable,
                "--output",
                str(tmp_path / "runs"),
                "--keep-workspace",
            ]
        )
        == 0
    )
    reported = json.loads(capsys.readouterr().out)
    path = Path(reported.pop("result_path"))
    result = json.loads(path.read_text())
    assert reported == result
    assert result["outcome"] == "installed", result
    assert result["artifact"]["sha256"] == expected["sha256"]
    assert result["artifact"]["publisher_verified"] is True
    with ZipFile(selected) as archive:
        candidate_module = archive.read("continuous_assurance/__init__.py")
    installed_module = Path(result["installed"]["module_paths"]["continuous_assurance"])
    assert installed_module.read_bytes() == candidate_module
    packages = {
        item["name"].lower(): item["version"]
        for item in result["installed"]["dependencies"]
    }
    assert packages["qualification-dependency"] == "1.0"
    assert not {"pytest", "jsonschema", "pyyaml"}.intersection(packages)
    assert Path(result["workspace"]).is_dir()
    assert (original_profile / "sentinel").read_text() == "preserve"
    commands = json.loads((path.parent / "commands.json").read_text())
    install = next(command for command in commands if command["stage"] == "install")
    assert "--no-deps" not in install["argv"]
    assert all(not Path(command["cwd"]).is_relative_to(ROOT) for command in commands)
    assert (path.parent / "pip-install.json").is_file()
    assert (
        not list((Path(result["workspace"]) / "codex").iterdir())
        or (Path(result["workspace"]) / "codex/skills").is_dir()
    )


def test_install_probe_records_search_paths_resolved_on_the_producer(tmp_path, candidate, monkeypatch):
    alias = tmp_path / "python-minor-version"
    alias.symlink_to(sys.base_prefix, target_is_directory=True)
    monkeypatch.setattr(install, "INSTALL_PROBE", f"import sys\nsys.path.append({str(alias)!r})\n" + install.INSTALL_PROBE)
    path, result = invoke(tmp_path, candidate)
    assert result["outcome"] == "installed", result
    commands = json.loads((path.parent / "commands.json").read_text())
    probe = next(command for command in commands if command["stage"] == "installed-identity")
    observation = json.loads((path.parent / probe["stdout"]).read_text())
    assert observation["sys_path"][-1] == observation["base_prefix"] == str(alias.resolve())
    assert Path(observation["python"]).is_relative_to(observation["prefix"])


def test_success_removes_only_workspace_and_repetition_creates_new_state(
    tmp_path, candidate
):
    first, a = invoke(tmp_path, candidate)
    second, b = invoke(tmp_path, candidate)
    assert a["outcome"] == b["outcome"] == "installed", (a, b)
    assert first != second and a["run_id"] != b["run_id"]
    for path, result in [(first, a), (second, b)]:
        assert not Path(result["workspace"]).exists()
        assert (path.parent / "artifacts" / result["artifact"]["filename"]).is_file()
        assert (path.parent / "commands.json").is_file()


def test_pypi_route_uses_the_same_acquisition_protocol(tmp_path, candidate):
    plan, case, _, _ = candidate
    plan = make_plan({**plan["request"], "index": "pypi"})
    _, result = install_case(
        plan, case["id"], interpreter=sys.executable, output=tmp_path / "runs"
    )
    assert result["outcome"] == "installed", result
    assert result["artifact"]["index"] == "pypi"


def test_installation_rejects_wheel_bytes_replaced_after_identification(tmp_path, candidate, monkeypatch):
    _, _, selected, dependency_root = candidate
    original_hash = hashlib.sha256(selected.read_bytes()).hexdigest()

    def replace_verified_wheel(path, request, case, host):
        artifact = acquisition.identify(path, request, case, host)
        # This is another valid wheel with the same name, version, and platforms.
        path.write_bytes((dependency_root / path.name).read_bytes())
        return artifact

    monkeypatch.setattr("tools.release_qualification.install.identify", replace_verified_wheel)
    path, result = invoke(tmp_path, candidate)
    assert result["outcome"] == "failed" and result["stage"] == "install", result
    assert result["diagnostic"]["code"] == "release-qualification.command-failed"
    assert result["artifact"]["sha256"] == original_hash
    assert "installed" not in result and Path(result["workspace"]).is_dir()
    commands = json.loads((path.parent / "commands.json").read_text())
    assert not any(command["stage"] == "installed-identity" for command in commands)


def test_cleanup_failure_preserves_installation_evidence_and_workspace(
    tmp_path, candidate, monkeypatch
):
    def denied(sandbox):
        raise OSError("cannot remove workspace")

    monkeypatch.setattr(Sandbox, "cleanup", denied)
    path, result = invoke(tmp_path, candidate)
    assert result["outcome"] == "failed" and result["stage"] == "cleanup"
    assert result["diagnostic"]["code"] == "release-qualification.stage-failed"
    assert result["installed"]["version"] == candidate[0]["request"]["version"]
    assert Path(result["workspace"]).is_dir() and path.is_file()


def test_interruption_records_the_unfinished_stage(tmp_path, candidate, monkeypatch):
    def interrupted(sandbox, interpreter):
        raise KeyboardInterrupt()

    monkeypatch.setattr(Sandbox, "create_environment", interrupted)
    path, result = invoke(tmp_path, candidate)
    assert result["outcome"] == "failed" and result["stage"] == "environment"
    assert result["diagnostic"]["code"] == "release-qualification.interrupted"
    assert Path(result["workspace"]).is_dir() and path.is_file()


@pytest.mark.parametrize(
    "fault,stage,code",
    [
        ("missing-wheel", "download", "command-failed"),
        ("source-only", "download", "command-failed"),
        ("hash", "identity", "publisher-mismatch"),
        ("dependency", "install", "command-failed"),
        ("interpreter", "environment", "interpreter-unavailable"),
        ("environment", "environment", "environment-mismatch"),
    ],
)
def test_failure_retains_stage_and_does_not_run_dependent_commands(
    tmp_path, candidate, fault, stage, code
):
    plan, case, selected, dependency_root = candidate
    interpreter = sys.executable
    if fault == "missing-wheel":
        selected.unlink()
    if fault == "source-only":
        source = selected.with_name(f"continuous_assurance-{VERSION}.tar.gz")
        source.write_bytes(b"source build must not run")
        publish(selected.parent, source)
        selected.unlink()
    if fault == "hash":
        plan = make_plan(
            {
                **plan["request"],
                "expected_artifacts": [{"filename": selected.name, "sha256": "0" * 64}],
            }
        )
    if fault == "dependency":
        (dependency_root / "qualification_dependency-1.0-py3-none-any.whl").unlink()
    if fault == "interpreter":
        interpreter = "/missing/python"
    if fault == "environment":
        plan = make_plan(
            {
                **plan["request"],
                "python_versions": [
                    f"3.{minor}" for minor in range(11, sys.version_info.minor + 2)
                ],
            }
        )
        case = next(
            item
            for item in plan["cases"]
            if item["environment"] == "native"
            and item["python"] != f"3.{sys.version_info.minor}"
        )
    path, result = install_case(
        plan, case["id"], interpreter=interpreter, output=tmp_path / "runs"
    )
    assert result["outcome"] == "failed" and result["stage"] == stage, result
    assert result["diagnostic"]["code"] == "release-qualification." + code
    assert Path(result["workspace"]).is_dir()
    commands = (
        json.loads((path.parent / "commands.json").read_text())
        if (path.parent / "commands.json").exists()
        else []
    )
    assert not any(command["stage"] == "installed-identity" for command in commands)


def test_unsupported_target_and_unknown_case_do_not_download(tmp_path, monkeypatch):
    # Exercise a missing wheel declaration independently of the current release.
    manifest = Path("distribution/opa/release.json")
    release = json.loads((ROOT / manifest).read_text())
    del release["targets"]["Windows-x86_64"]
    (tmp_path / manifest).parent.mkdir(parents=True)
    (tmp_path / manifest).write_text(json.dumps(release))
    monkeypatch.setattr("tools.release_qualification.plan.ROOT", tmp_path)
    plan = make_plan(
        {
            "package": "continuous-assurance",
            "version": "0.10.0rc1",
            "index": "testpypi",
            "python_versions": ["3.11"],
            "targets": ["Windows-x86_64"],
        }
    )
    with pytest.raises(QualificationError, match="unknown-case"):
        install_case(plan, "unknown", interpreter=sys.executable, output=tmp_path)
    path, result = install_case(
        plan, plan["cases"][0]["id"], interpreter=sys.executable, output=tmp_path
    )
    assert result["diagnostic"]["code"] == "release-qualification.unavailable-target"
    assert not (path.parent / "commands.json").exists()


@pytest.mark.serial  # Interpreter startup shares the real process deadline.
def test_process_failures_preserve_logs_and_time_out(tmp_path):
    sandbox = Sandbox(tmp_path, timeout=5)
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        listener.settimeout(5)
        address = listener.getsockname()
        descendant = (
            "import socket; "
            f"connection = socket.create_connection({address!r}, timeout=5); "
            "connection.settimeout(None); print('started', flush=True); "
            "connection.sendall(b'R'); connection.recv(1)"
        )
        parent = f"import subprocess,sys,time; subprocess.Popen([sys.executable, '-I', '-c', {descendant!r}]); time.sleep(60)"
        for arguments, code in [
            (["/not/a/program"], "command-start"),
            ([sys.executable, "-I", "-c", parent], "command-timeout"),
        ]:
            with pytest.raises(QualificationError, match=code):
                sandbox.run("probe", arguments)
        connection, _ = listener.accept()
        with connection:
            connection.settimeout(5)
            assert connection.recv(1) == b"R"
            # The descendant stays blocked until killed or this connection closes.
            # EOF proves cleanup without guessing when a delayed child would run.
            assert connection.recv(1) == b""
    commands = json.loads((sandbox.root / "commands.json").read_text())
    assert commands[0]["returncode"] is None
    assert commands[1]["timed_out"]
    assert "started" in (sandbox.root / commands[1]["stdout"]).read_text()
    assert sandbox.workspace.exists()


@pytest.mark.parametrize(
    "fault,code",
    [
        ("version", "installation-identity"),
        ("editable", "installation-identity"),
        ("module", "installation-leakage"),
        ("search", "installation-leakage"),
    ],
)
def test_observation_cannot_hide_wrong_version_or_checkout_imports(
    tmp_path, fault, code
):
    sandbox = Sandbox(tmp_path, timeout=1)
    root = str(sandbox.venv)
    observation = {
        "version": "0.10.0rc1",
        "prefix": root,
        "base_prefix": "/base",
        "user_site": False,
        "editable": False,
        "distribution_root": root,
        "module_paths": {"continuous_assurance": root},
        "package_roots": [root],
        "sys_path": [root],
        "dependencies": [],
        "python": str(sandbox.python),
        "pip_version": "25",
    }
    if fault == "version":
        observation["version"] = "0.9"
    if fault == "editable":
        observation["editable"] = True
    if fault == "module":
        observation["module_paths"]["continuous_assurance"] = str(ROOT / "src")
    if fault == "search":
        observation["sys_path"].append(str(ROOT))
    with pytest.raises(QualificationError, match=code):
        verify_installation(observation, {"version": "0.10.0rc1"}, sandbox.venv)


def test_sandbox_refuses_checkout_and_unbounded_commands(tmp_path):
    with pytest.raises(QualificationError, match="workspace-in-checkout"):
        Sandbox(ROOT / "temporary", 1)
    with pytest.raises(QualificationError, match="invalid-timeout"):
        Sandbox(tmp_path, 0)


@pytest.mark.parametrize("observed,accepted", [
    ("15.0", True), ("15.0.1", True), ("15.8.3", True),
    ("14.7.1", False), ("26.0", False), ("", False), ("15.bad", False),
])
def test_mac_minimum_requires_the_advertised_major_release(observed, accepted):
    case = {"python": "3.14", "target": "Darwin-arm64", "environment": "macos", "minimum": "15.0"}
    host = {"implementation": "CPython", "python": "3.14.0", "system": "Darwin",
            "architecture": "arm64", "os_version": observed}
    if accepted:
        check_host(case, host)
    else:
        with pytest.raises(QualificationError, match="compatibility-mismatch"):
            check_host(case, host)


@pytest.mark.parametrize("family,version,newer", [("glibc", "2.17", "2.18"), ("musl", "1.2", "1.3")])
def test_minimum_libc_requires_the_advertised_minor(family, version, newer):
    case = {
        "python": "3.11",
        "target": "Linux-x86_64",
        "environment": family,
        "minimum": version,
    }
    host = {
        "implementation": "CPython",
        "python": "3.11.9",
        "system": "Linux",
        "architecture": "x86_64",
        "libc_name": family,
        "libc_version": version + ".1",
        "os_version": version + ".1",
    }
    check_host(case, host)
    for key, value in (("libc_name", "unknown"), ("libc_version", newer)):
        broken = deepcopy(host)
        broken[key] = value
        with pytest.raises(QualificationError, match="compatibility-mismatch"):
            check_host(case, broken)


@pytest.mark.parametrize("tag,architecture", [("win-amd64", "x86_64"), ("win32", "x86"), ("win-arm64", "arm64")])
def test_windows_probe_identifies_interpreter_when_machine_is_empty(tag, architecture):
    observations = (
        "import platform, sysconfig\n"
        "platform.system = lambda: 'Windows'\n"
        "platform.machine = lambda: ''\n"
        "platform.win32_edition = lambda: 'ServerDatacenter'\n"
        f"sysconfig.get_platform = lambda: {tag!r}\n"
    )
    result = subprocess.run([sys.executable, "-I", "-c", observations + HOST_PROBE],
                            check=True, text=True, capture_output=True)
    assert json.loads(result.stdout)["architecture"] == architecture


@pytest.mark.parametrize("process,native", [("AMD64", None), ("x86", "AMD64")])
def test_candidate_inherits_windows_processor_environment(tmp_path, monkeypatch, process, native):
    monkeypatch.setenv("PROCESSOR_ARCHITECTURE", process)
    if native is None:
        monkeypatch.delenv("PROCESSOR_ARCHITEW6432", raising=False)
    else:
        monkeypatch.setenv("PROCESSOR_ARCHITEW6432", native)
    monkeypatch.setenv("PYTHONPATH", "ambient-path")
    sandbox = Sandbox(tmp_path, timeout=10)
    observation = sandbox.run("processor-environment", [sys.executable, "-I", "-c",
        "import json, os; print(json.dumps([os.getenv(key) for key in "
        "('PROCESSOR_ARCHITECTURE', 'PROCESSOR_ARCHITEW6432', 'PYTHONPATH')]))"])
    assert json.loads(observation) == [process, native, None]
