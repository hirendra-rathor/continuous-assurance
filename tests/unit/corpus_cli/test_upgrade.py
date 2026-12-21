"""Unit checks for upgrade source selection, pip policy, Windows stashes and failure reporting.

Metadata and processes are substituted; the packaging integration tests
qualify real pip replacement and dependency resolution in disposable runtimes.
"""

import json
import os
from pathlib import Path
import runpy
import shlex
import subprocess
import sys
from types import SimpleNamespace

import pytest

from continuous_assurance.cli import main, upgrade


SOURCE_URL = "https://github.com/example-owner/example-release"


def git_origin(commit="a" * 40, url=SOURCE_URL + ".git"):
    return {"url": url, "vcs_info": {"vcs": "git", "commit_id": commit}}


@pytest.fixture
def runtime(tmp_path, monkeypatch):
    monkeypatch.setenv("PIP_EXTRA_INDEX_URL", "https://test:password@private.invalid/simple/")
    monkeypatch.setenv("PIP_CONFIG_FILE", str(tmp_path / "pip.conf"))

    class SelectedPython(SimpleNamespace):
        @property
        def stderr(self):
            return sys.stderr

    environment = tmp_path / "user's runtime"
    environment.mkdir()
    state = {"origin": json.dumps(git_origin()), "location": environment / "lib", "pip": True,
             "failure": None, "commands": [], "metadata_reads": 0, "changes": {}, "config": "",
             "remote": "b" * 40 + "\trefs/heads/main\n",
             "project_urls": ["Source, " + SOURCE_URL], "reported": "0.11.0",
             "installed_states": [["0.11.0", json.dumps(git_origin("b" * 40))]]}
    monkeypatch.setattr(upgrade, "sys", SelectedPython(
        executable=str(environment / "bin/python"), prefix=str(environment), base_prefix="/base-python"))
    installed = SimpleNamespace(version="0.10.0", files=[], read_text=lambda _: state["origin"],
                                locate_file=lambda _: state["location"],
                                metadata=SimpleNamespace(get_all=lambda *args: state["project_urls"]))
    monkeypatch.setattr(upgrade, "installed_distribution", lambda: installed)
    monkeypatch.setattr(upgrade, "util", SimpleNamespace(find_spec=lambda name: name if state["pip"] else None))

    def run(command, **kwargs):
        state["commands"].append(command)
        assert Path(kwargs["cwd"]).is_absolute()
        if "pip" in command and not any("ls-remote" in c for c in state["commands"]):
            assert kwargs["cwd"] == Path.cwd()
        else:
            assert kwargs["cwd"] != Path.cwd()
        if "ls-remote" in command:
            assert command[-2:] == [SOURCE_URL + ".git", "refs/heads/main"]
            assert kwargs["cwd"] != os.getcwd()
            if state["failure"] == "resolve":
                raise subprocess.CalledProcessError(2, command)
            return subprocess.CompletedProcess(command, 0, state["remote"].encode())
        assert command[:2] == [upgrade.sys.executable, "-I"]
        assert kwargs["stdin"] == subprocess.DEVNULL
        if command[3:4] == ["pip"]:
            assert not {"--isolated", "--index-url", "--extra-index-url", "--no-index"}.intersection(command)
            for name in ("PIP_CONFIG_FILE", "PIP_EXTRA_INDEX_URL"):
                assert kwargs["env"][name] == os.environ[name]
            if "config" in command:
                return subprocess.CompletedProcess(command, int(state["failure"] == "config"), state["config"])
            if "--report" in command:
                report = Path(command[command.index("--report") + 1])
                changes = state["changes"]
                if "--ignore-installed" in command:
                    changes = {"continuous-assurance": state["wheel"]} if state["wheel"] else {}
                report.write_text(json.dumps({"version": "1", "install": [
                    {"metadata": {"name": name, "version": version}} for name, version in changes.items()
                ]}))
        phase = ("refresh" if "--refresh" in command else "metadata" if command[2] == "-c" else
                 "replace" if "--force-reinstall" in command else
                 "discovery" if "--dry-run" in command else
                 "dependencies" if "install" in command else command[3])
        if state["failure"] == phase:
            raise subprocess.CalledProcessError(1, command)
        output = state["reported"]
        if phase == "refresh":
            output = json.dumps({"outcome": "ready", "integrations": [{"assistant": "codex", "changed": False}],
                                 "forgotten": [], "failures": []})
        if phase == "metadata":
            values = state["installed_states"]
            output = json.dumps(values[min(state["metadata_reads"], len(values) - 1)])
            state["metadata_reads"] += 1
        return subprocess.CompletedProcess(command, 0, output)

    monkeypatch.setattr(upgrade, "git_executable", lambda **kwargs: "/usr/bin/git")
    monkeypatch.setattr(upgrade, "run_bounded", run)
    monkeypatch.setattr(upgrade.subprocess, "run", run)
    return state


def missing_git(**kwargs):
    raise FileNotFoundError("Git is required")


def use_release(runtime, version="0.11.0"):
    changes = {"continuous_assurance": version} if version != "0.10.0" else {}
    runtime.update(origin=None, installed_states=[[version, None]], reported=version, changes=changes, wheel=version)


def test_git_upgrade_detects_origin_and_reconciles_the_resolved_commit(runtime, capsys):
    assert main(["upgrade"]) == 0
    installs = [c for c in runtime["commands"] if "install" in c]
    assert len(installs) == 2
    assert installs[0][-3:] == ["--force-reinstall", "--no-deps", f"continuous-assurance @ git+{SOURCE_URL}.git@{'b' * 40}"]
    assert installs[1][-1] == f"continuous-assurance @ git+{SOURCE_URL}.git@{'b' * 40}"
    assert "--force-reinstall" not in installs[1]
    assert runtime["commands"][-1][3:] == ["continuous_assurance", "setup", "--refresh", "--format", "json"]
    output = capsys.readouterr()
    assert "Git commit: " + "b" * 40 in output.out
    assert f"Checking the main branch of the GitHub repository:\n  {SOURCE_URL}" in output.out
    assert "Updated package: 0.10.0 to 0.11.0" in output.out
    assert "Start a new session" in output.out
    assert not output.err


@pytest.mark.parametrize("arguments,requirement", [([], "continuous-assurance"),
    (["--version", "0.9.0"], "continuous-assurance==0.9.0")])
def test_release_upgrade_delegates_wheel_resolution_without_requiring_git(runtime, monkeypatch, capsys, arguments, requirement):
    use_release(runtime, "0.9.0" if arguments else "0.11.0")
    monkeypatch.setattr(upgrade, "git_executable", missing_git)
    assert main(["upgrade", *arguments]) == 0
    installs = [c for c in runtime["commands"] if "install" in c and "--dry-run" not in c]
    assert len(installs) == 1
    command = installs[0]
    assert command[-1] == requirement
    assert {"--upgrade", "--only-binary=:all:", "--require-virtualenv", "--report"} <= set(command)
    assert command[command.index("--upgrade-strategy") + 1] == "eager"
    assert not {"--no-deps", "--force-reinstall", "--ignore-installed"}.intersection(command)
    output = capsys.readouterr()
    assert "sources configured for pip" in output.out and "private.invalid" not in output.out
    assert "Git commit" not in output.out


@pytest.mark.parametrize("arguments", [[], ["--version", "0.10.0"]])
def test_current_release_still_refreshes_assistants(runtime, capsys, arguments):
    use_release(runtime, "0.10.0")
    assert main(["upgrade", *arguments]) == 0
    output = capsys.readouterr().out
    assert "already up to date" in output
    assert "CURRENT" in output
    assert "Start a new session" not in output
    assert runtime["commands"][-1][-4:] == ["setup", "--refresh", "--format", "json"]


def test_missing_pip_is_bootstrapped_in_the_same_environment(runtime):
    runtime["pip"] = False
    assert main(["upgrade"]) == 0
    assert runtime["commands"][1][3:] == ["ensurepip", "--default-pip"]


@pytest.mark.parametrize("urls", [[], ["Documentation, " + SOURCE_URL], ["Source, https://example.invalid/repository"]])
def test_unusable_release_source_fails_before_mutation(runtime, capsys, urls):
    runtime["project_urls"] = urls
    assert main(["upgrade"]) == 2
    assert "metadata must name a GitHub Source URL" in capsys.readouterr().err
    assert not runtime["commands"]


@pytest.mark.parametrize("kind,diagnostic", [
    ("system", "system Python cannot be upgraded"), ("editable", "editable development installation"),
    ("outside", "outside this virtual environment"), ("metadata", "Cannot read installation metadata"),
    ("git", "Git is required"), ("unreadable", "Cannot read installation metadata"),
])
def test_invalid_installations_fail_before_subprocesses(runtime, monkeypatch, capsys, kind, diagnostic):
    if kind == "system":
        monkeypatch.setattr(upgrade.sys, "prefix", upgrade.sys.base_prefix)
    elif kind == "editable":
        runtime["origin"] = '{"dir_info": {"editable": true}}'
    elif kind == "unreadable":
        runtime["origin"] = None
        upgrade.installed_distribution().files.append(Path("continuous_assurance-0.10.0.dist-info/direct_url.json"))
    elif kind == "outside":
        runtime["location"] = Path("/elsewhere")
    elif kind == "metadata":
        runtime["origin"] = '{'
    elif kind == "git":
        monkeypatch.setattr(upgrade, "git_executable", missing_git)
    assert main(["upgrade"]) == 2
    assert diagnostic in capsys.readouterr().err
    assert not runtime["commands"]


@pytest.mark.parametrize("origin", [{}, {"url": "file:///wheel.whl", "archive_info": {}},
    {"url": "file:///source", "dir_info": {}}, git_origin(url="https://github.com/other/fork.git"),
    git_origin(commit="main"), {"url": SOURCE_URL, "vcs_info": []},
    {**git_origin(), "archive_info": {}}, {**git_origin(), "dir_info": {}}])
def test_unknown_origins_never_fall_back_to_an_index(runtime, capsys, origin):
    runtime["origin"] = json.dumps(origin)
    assert main(["upgrade"]) == 2
    output = capsys.readouterr().err
    assert "Cannot upgrade this installation automatically" in output
    assert "ca setup --refresh" in output
    assert not runtime["commands"]


@pytest.mark.parametrize("recorded", ["null", "[]", '"text"', "{"])
def test_malformed_origin_is_not_an_index_install(runtime, capsys, recorded):
    runtime["origin"] = recorded
    assert main(["upgrade"]) == 2
    assert "Cannot read installation metadata" in capsys.readouterr().err
    assert not runtime["commands"]


@pytest.mark.parametrize("phase", ["ensurepip", "replace", "dependencies", "continuous_assurance", "metadata"])
def test_failures_report_partial_update_and_development_recovery(runtime, capsys, phase):
    runtime.update(pip=phase != "ensurepip", failure=phase)
    assert main(["upgrade"]) == 2
    output = capsys.readouterr()
    assert "Upgrade did not complete" in output.err
    if phase == "ensurepip":
        assert "The package was not changed" in output.err
        assert "To try again:" in output.err
        return
    assert "Package installation may be incomplete" in output.err
    assert "Updated package:" not in output.out
    replace, reconcile, refresh = [shlex.split(line) for line in output.err.splitlines() if line.startswith("  ")]
    assert replace[-1] == reconcile[-1] == f"continuous-assurance @ git+{SOURCE_URL}.git@{'b' * 40}"
    assert "--force-reinstall" in replace and "--no-deps" in replace
    assert replace[:3] == reconcile[:3]
    script = Path(replace[2])
    assert script.name == "pip_repair.py" and "private.invalid" not in script.read_text()
    script.unlink()
    script.parent.rmdir()
    assert refresh == [upgrade.sys.executable, "-I", "-m", "continuous_assurance", "setup", "--refresh"]


def test_release_recovery_retains_version_selection(runtime, capsys):
    use_release(runtime)
    runtime["failure"] = "dependencies"
    assert main(["upgrade", "--version", "0.9.0"]) == 2
    assert "continuous-assurance==0.9.0" in capsys.readouterr().err


@pytest.mark.parametrize("replace", [True, False])
def test_unpinned_repair_never_forces_the_rejected_newest_wheel(runtime, capsys, replace):
    use_release(runtime, "0.11.0" if replace else "0.10.0")
    runtime.update(wheel="2.0", failure="dependencies")
    runtime["changes"]["ca-leaf"] = "1.0"
    assert main(["upgrade"]) == 2
    error = capsys.readouterr().err
    assert ("--force-reinstall" in error) == replace
    if replace:
        assert "continuous-assurance==0.11.0" in error
    assert "continuous-assurance==2.0" not in error


def test_git_repair_preserves_failure_when_private_storage_is_unavailable(runtime, monkeypatch, capsys):
    def unavailable(**kwargs):
        raise OSError("No space left")
    monkeypatch.setattr(upgrade, "create_private_directory", unavailable)
    runtime["failure"] = "replace"
    assert main(["upgrade"]) == 2
    error = capsys.readouterr().err
    assert "Package installation may be incomplete" in error
    assert "No space left" in error and "retry ca upgrade --dev" in error
    assert "b" * 40 in error


def test_windows_git_repair_restores_filtered_path_and_ignores_checkout(tmp_path, monkeypatch):
    monkeypatch.setattr(upgrade, "create_private_directory", lambda **kwargs: tmp_path)
    monkeypatch.setattr(upgrade, "os", SimpleNamespace(name="nt"))
    selected = r"C:\Git Tools\cmd;C:\Windows\System32"
    launcher = upgrade.git_repair_launcher({"PATH": selected, "PIP_INDEX_URL": "https://secret.invalid"})
    script = Path(launcher[-1])
    assert "secret.invalid" not in script.read_text()
    monkeypatch.setenv("PATH", "another-git")
    monkeypatch.setenv("PIP_CONFIG_FILE", "relative.ini")
    monkeypatch.setenv("PIP_INDEX_URL", "https://configured.invalid")
    for key in (*upgrade.GIT_CONTEXT, "GIT_EXEC_PATH"):
        monkeypatch.setenv(key, "unrelated")
    monkeypatch.setattr(sys, "argv", [str(script), "install", "project"])
    # The launcher changes only its own process environment in production.
    monkeypatch.setattr(os, "environ", os.environ.copy())

    def call(command, *, cwd):
        assert command == [sys.executable, "-I", "-m", "pip", "install", "project"]
        assert Path(cwd) == tmp_path and os.environ["PATH"] == selected
        assert os.environ["NoDefaultCurrentDirectoryInExePath"] == "1"
        assert not any(key in os.environ for key in (*upgrade.GIT_CONTEXT, "GIT_EXEC_PATH"))
        assert os.environ["PIP_CONFIG_FILE"] == str(Path.cwd() / "relative.ini")
        assert os.environ["PIP_INDEX_URL"] == "https://configured.invalid"
        return 7

    monkeypatch.setattr(subprocess, "call", call)
    with pytest.raises(SystemExit) as result:
        runpy.run_path(str(script))
    assert result.value.code == 7


@pytest.mark.parametrize("origin", [None, json.dumps(git_origin("main")), json.dumps(git_origin(url="https://github.com/other/fork"))])
def test_unverifiable_replacement_stops_before_dependency_reconciliation(runtime, capsys, origin):
    runtime["installed_states"] = [["0.11.0", origin]]
    assert main(["upgrade"]) == 2
    assert "does not match the verified main commit" in capsys.readouterr().err
    assert len([c for c in runtime["commands"] if "install" in c]) == 1


def test_reconciliation_cannot_report_a_different_installed_commit(runtime, capsys):
    runtime["installed_states"].append(["0.11.0", json.dumps(git_origin("c" * 40))])
    assert main(["upgrade"]) == 2
    assert "installed Git commit changed" in capsys.readouterr().err


@pytest.mark.parametrize("mismatch", ["origin", "version"])
def test_release_result_must_match_metadata(runtime, capsys, mismatch):
    use_release(runtime)
    if mismatch == "origin":
        runtime["installed_states"] = [["0.11.0", json.dumps(git_origin())]]
    else:
        runtime["reported"] = "0.9.0"
    assert main(["upgrade"]) == 2
    assert "Upgrade did not complete" in capsys.readouterr().err
    assert runtime["commands"][-1][-1] != "--refresh"


@pytest.mark.parametrize("failure,exit_code", [(OSError("unavailable interpreter"), 2), (KeyboardInterrupt(), 130)])
def test_assistant_failure_keeps_package_success_and_simple_retry(runtime, monkeypatch, capsys, failure, exit_code):
    monkeypatch.setenv("PATH", "/another-runtime/bin")
    run = upgrade.subprocess.run
    def fail_refresh(command, **kwargs):
        if "--refresh" in command:
            raise failure
        return run(command, **kwargs)
    monkeypatch.setattr(upgrade.subprocess, "run", fail_refresh)
    assert main(["upgrade"]) == exit_code
    output = capsys.readouterr()
    assert "Updated package: 0.10.0 to 0.11.0" in output.out
    assert "You do not need to reinstall it" in output.err
    retry = next(line.strip() for line in output.err.splitlines() if line.startswith("  "))
    assert shlex.split(retry) == [upgrade.sys.executable, "-I", "-m", "continuous_assurance", "setup", "--refresh"]
    assert "shell installer" not in output.err and "profile-specific" not in output.err


@pytest.mark.parametrize("failure,exit_code", [(OSError("unavailable interpreter"), 2), (KeyboardInterrupt(), 130)])
def test_process_failure_and_interruption_are_actionable(runtime, monkeypatch, capsys, failure, exit_code):
    def fail(*args, **kwargs):
        raise failure
    use_release(runtime)
    monkeypatch.setattr(upgrade.subprocess, "run", fail)
    assert main(["upgrade"]) == exit_code
    assert ("Upgrade cancelled" if exit_code == 130 else "Upgrade did not complete") in capsys.readouterr().err


@pytest.mark.parametrize("arguments", [["--dev", "--version", "1"], *[["--ref", ref] for ref in ("main", "refs/pull/1/head", "a" * 40, "v1.0", "other-branch")], ["--version"],
    ["--version", "1.*"], ["--version", "1.0;echo"], ["--version", "1.0,>=2"], ["--version", ""]])
def test_invalid_options_fail_before_inspection(runtime, arguments):
    with pytest.raises(SystemExit) as result:
        main(["upgrade", *arguments])
    assert result.value.code == 2 and not runtime["commands"]


def test_upgrade_help_does_not_inspect_the_installation(monkeypatch, capsys):
    def fail():
        raise AssertionError("Help must work in any installation")
    monkeypatch.setattr(upgrade, "check_installation", fail)
    with pytest.raises(SystemExit) as result:
        main(["upgrade", "--help"])
    assert result.value.code == 0
    output = capsys.readouterr().out
    assert "--version" in output and "--ref" not in output and "--dev" in output and "--check" in output
    assert "main branch of the GitHub repository" in " ".join(output.split())
    assert "finish Design Graph tasks" in output


@pytest.mark.parametrize("arguments", [[], ["--version", "0.10.0"]])
def test_unavailable_index_never_reports_up_to_date_or_refreshes(runtime, capsys, arguments):
    use_release(runtime, "0.10.0")
    runtime["failure"] = "discovery"
    assert main(["upgrade", *arguments]) == 2
    output = capsys.readouterr()
    assert "up to date" not in output.out
    assert "The package was not changed" in output.err
    assert output.err.rstrip().endswith(shlex.join(["ca", "upgrade", *arguments]))
    discovery = runtime["commands"][-1]
    assert {"--dry-run", "--ignore-installed", "--no-deps", "--only-binary=:all:"} <= set(discovery)
    assert not any("--refresh" in command for command in runtime["commands"])


@pytest.mark.parametrize("verbose", [False, True])
def test_package_output_is_quiet_or_verbose_and_failures_retain_details(monkeypatch, capsys, verbose):
    monkeypatch.setattr(upgrade.subprocess, "run", lambda command, **kwargs:
                        subprocess.CompletedProcess(command, 0, "Downloading package\n", "installer warning\n"))
    upgrade.run_package_command(["python", "-m", "pip"], verbose=verbose)
    output = capsys.readouterr()
    assert ("Downloading package" in output.err) == verbose
    assert not output.out
    monkeypatch.setattr(upgrade.subprocess, "run", lambda command, **kwargs:
                        subprocess.CompletedProcess(command, 1, "full diagnostic\n", "ERROR: Cannot connect\n"))
    with pytest.raises(RuntimeError, match="ERROR: Cannot connect") as error:
        upgrade.run_package_command(["python", "-m", "pip"])
    log = Path(str(error.value).split("Details: ", 1)[1])
    try:
        assert "full diagnostic" in log.read_text()
    finally:
        log.unlink()


def test_assistant_failure_does_not_repeat_profile_repair_messages(runtime, monkeypatch, capsys):
    run = upgrade.subprocess.run
    def fail_refresh(command, **kwargs):
        if "--refresh" in command:
            return subprocess.CompletedProcess(command, 2)
        return run(command, **kwargs)
    monkeypatch.setattr(upgrade.subprocess, "run", fail_refresh)
    assert main(["upgrade"]) == 2
    output = capsys.readouterr()
    assert "package update is complete" in output.err
    assert "Reason:" not in output.err and "curl" not in output.err


def test_cancel_during_package_install_has_no_empty_reason_and_preserves_selection(runtime, monkeypatch, capsys):
    use_release(runtime)
    run = upgrade.subprocess.run
    def interrupt_install(command, **kwargs):
        if "install" in command and "--dry-run" not in command:
            raise KeyboardInterrupt()
        return run(command, **kwargs)
    monkeypatch.setattr(upgrade.subprocess, "run", interrupt_install)
    assert main(["upgrade", "--version", "0.9.0"]) == 130
    output = capsys.readouterr()
    assert "Upgrade cancelled." in output.err and "Reason:" not in output.err
    replace, reconcile, refresh = [shlex.split(line) for line in output.err.splitlines() if line.startswith("  ")]
    for command in (replace, reconcile):
        assert command[:4] == [upgrade.sys.executable, "-I", "-m", "pip"]
        assert command[-1] == "continuous-assurance==0.9.0" and "--index-url" not in command
    assert refresh == [upgrade.sys.executable, "-I", "-m", "continuous_assurance", "setup", "--refresh"]


@pytest.mark.parametrize("status,expected", [(1, 2), (2, 2), (-2, 130), (130, 130)])
def test_unexpected_refresh_exit_still_has_concrete_repair(runtime, monkeypatch, capsys, status, expected):
    run = upgrade.subprocess.run
    def fail_refresh(command, **kwargs):
        return subprocess.CompletedProcess(command, status) if "--refresh" in command else run(command, **kwargs)
    monkeypatch.setattr(upgrade.subprocess, "run", fail_refresh)
    assert main(["upgrade"]) == expected
    output = capsys.readouterr()
    assert "You do not need to reinstall it" in output.err
    command = next(line.strip() for line in output.err.splitlines() if line.startswith("  "))
    assert shlex.split(command) == [upgrade.sys.executable, "-I", "-m", "continuous_assurance", "setup", "--refresh"]


@pytest.mark.parametrize("cause", ["Failed to establish a new connection: Connection refused",
                                    "SSLError: certificate verify failed", "ReadTimeoutError"])
def test_network_failure_does_not_masquerade_as_a_missing_release(monkeypatch, cause):
    monkeypatch.setattr(upgrade.subprocess, "run", lambda command, **kwargs:
        subprocess.CompletedProcess(command, 1, "", cause + "\nERROR: No matching distribution found"))
    with pytest.raises(RuntimeError, match="Could not reach the package source") as error:
        upgrade.run_package_command(["python", "-m", "pip"])
    log = Path(str(error.value).split("Details: ", 1)[1])
    try:
        assert cause in log.read_text()
        assert "No matching distribution" not in str(error.value)
    finally:
        log.unlink()


@pytest.mark.parametrize("error", ["ERROR: Failed building wheel for example", "ERROR: Wheel 'example' is invalid."])
def test_recovered_network_warning_does_not_hide_the_terminal_error(monkeypatch, error):
    output = "WARNING: Retrying after Connection refused\nDownloading example.whl\n" + error
    monkeypatch.setattr(upgrade.subprocess, "run", lambda command, **kwargs:
        subprocess.CompletedProcess(command, 1, "", output))
    with pytest.raises(RuntimeError) as caught:
        upgrade.run_package_command(["python", "-m", "pip"])
    log = Path(str(caught.value).split("Details: ", 1)[1])
    try:
        assert error in str(caught.value)
        assert "Could not reach the package source" not in str(caught.value)
        assert output in log.read_text()
    finally:
        log.unlink()


def test_windows_partial_update_repairs_selected_version_before_refresh(runtime, monkeypatch, capsys):
    from continuous_assurance import shell_commands

    use_release(runtime)
    runtime["failure"] = "dependencies"
    monkeypatch.setattr(upgrade, "os", SimpleNamespace(name="nt", environ=os.environ, devnull=os.devnull, path=os.path))
    monkeypatch.setattr(shell_commands, "os", SimpleNamespace(name="nt"))
    run = upgrade.subprocess.run

    def check_pip_environment(command, **kwargs):
        if "pip" in command and "install" in command and "--dry-run" not in command:
            directory = str(Path(upgrade.sys.prefix) / ".ca-tmp")
            assert all(kwargs["env"][key] == directory for key in ("TMPDIR", "TEMP", "TMP"))
        return run(command, **kwargs)

    monkeypatch.setattr(upgrade.subprocess, "run", check_pip_environment)
    assert main(["upgrade", "--version", "0.9.0"]) == 2
    error = capsys.readouterr().err
    assert "Package installation may be incomplete" in error and "Close assistant sessions" in error
    commands = [line.strip() for line in error.splitlines() if line.startswith("  ")]
    assert len(commands) == 3
    assert all("continuous-assurance==0.9.0" in command for command in commands[:2])
    assert "--force-reinstall" in commands[0] and "--force-reinstall" not in commands[1]
    assert commands[-1] == upgrade.powershell_command([upgrade.sys.executable, "-I", "-m", "continuous_assurance",
                                                      "setup", "--refresh"])


def test_windows_metadata_discovery_skips_launcher_but_keeps_other_paths(tmp_path, monkeypatch):
    from zipfile import ZipFile

    launcher = tmp_path / "ca.exe"
    with ZipFile(launcher, "w") as archive:
        archive.writestr("__main__.py", "")
    packages = tmp_path / "packages.zip"
    with ZipFile(packages, "w") as archive:
        archive.writestr("continuous_assurance-1.0.dist-info/METADATA",
                         "Metadata-Version: 2.1\nName: continuous-assurance\nVersion: 1.0\n")
    constructor = ZipFile.__init__

    def observe(archive, file, *args, **kwargs):
        assert Path(file) != launcher, "Opened the running launcher during metadata discovery"
        constructor(archive, file, *args, **kwargs)

    monkeypatch.setattr(ZipFile, "__init__", observe)
    monkeypatch.setattr(upgrade, "os", SimpleNamespace(name="nt"))
    paths = [str(launcher), str(packages)]
    monkeypatch.setattr(upgrade, "sys", SimpleNamespace(executable=str(tmp_path / "python.exe"), path=paths))
    assert upgrade.installed_distribution().version == "1.0"
    paths.remove(str(packages))
    with pytest.raises(upgrade.metadata.PackageNotFoundError, match="continuous-assurance"):
        upgrade.installed_distribution()


def test_windows_reclaims_only_replaced_launcher_stashes(tmp_path):
    scripts = tmp_path / "Scripts"
    scripts.mkdir()
    current = scripts / "ca.exe"
    current.write_bytes(b"current")
    directory = Path(upgrade.windows_pip_temp(tmp_path))
    retired = directory / "pip-uninstall-retired"
    retired.mkdir()
    (retired / "ca.exe").write_bytes(b"retired")
    active = directory / "pip-uninstall-active"
    active.mkdir()
    (active / "ca.exe").hardlink_to(current)
    partial = directory / "pip-uninstall-partial"
    partial.mkdir()
    for name in ("ca.exe", "agent-tools.exe"):
        (partial / name).write_bytes(b"rollback")
    upgrade.windows_pip_temp(tmp_path)
    assert not retired.exists()
    assert (active / "ca.exe").samefile(current)
    assert {p.name for p in partial.iterdir()} == {"ca.exe", "agent-tools.exe"}


def test_windows_discovery_retry_preserves_an_epoch_version(runtime, monkeypatch, capsys):
    from continuous_assurance import shell_commands

    use_release(runtime)
    runtime["failure"] = "discovery"
    monkeypatch.setattr(upgrade, "os", SimpleNamespace(name="nt", environ=os.environ, devnull=os.devnull, path=os.path))
    monkeypatch.setattr(shell_commands, "os", SimpleNamespace(name="nt"))
    assert main(["upgrade", "--version", "1!2.0"]) == 2
    error = capsys.readouterr().err
    assert "run in PowerShell" in error
    assert error.splitlines()[-1].strip() == upgrade.powershell_command(
        [upgrade.sys.executable, "-I", "-m", "continuous_assurance", "upgrade", "--version", "1!2.0"])


@pytest.mark.parametrize("quote", ["'", "\u2018", "\u2019", "\u201a", "\u201b"])
def test_powershell_preserves_each_single_quote_character(quote):
    path = f"C:/Users/D{quote}Angelo/Python $tools/python.exe"
    assert upgrade.powershell_command([path]) == "& '" + path.replace(quote, quote * 2) + "'"


@pytest.mark.parametrize("outcome", ["exit", "malformed"])
def test_windows_refresh_retry_identifies_its_shell(runtime, monkeypatch, capsys, outcome):
    use_release(runtime)
    monkeypatch.setattr(upgrade, "os", SimpleNamespace(name="nt", environ=os.environ, devnull=os.devnull, path=os.path))
    run = upgrade.subprocess.run

    def failed_refresh(command, **kwargs):
        if "--refresh" in command:
            return subprocess.CompletedProcess(command, 1 if outcome == "exit" else 0, "invalid result")
        return run(command, **kwargs)

    monkeypatch.setattr(upgrade.subprocess, "run", failed_refresh)
    assert main(["upgrade"]) == 2
    assert "retry in PowerShell" in capsys.readouterr().err


@pytest.mark.parametrize("payload", ["", "not json", "[]", "{}"])
def test_unusable_assistant_result_does_not_hide_completed_package_update(runtime, monkeypatch, capsys, payload):
    run = upgrade.subprocess.run
    def invalid_result(command, **kwargs):
        return subprocess.CompletedProcess(command, 0, payload) if "--refresh" in command else run(command, **kwargs)
    monkeypatch.setattr(upgrade.subprocess, "run", invalid_result)
    assert main(["upgrade"]) == 2
    output = capsys.readouterr()
    assert "Updated package" in output.out
    assert "You do not need to reinstall it" in output.err
    assert output.err.count("setup --refresh") == 1


def test_git_advertisement_accepts_windows_line_ending(runtime, capsys):
    runtime["remote"] = "b" * 40 + "\trefs/heads/main\r\n"
    assert main(["upgrade"]) == 0
    assert "Git commit: " + "b" * 40 in capsys.readouterr().out


@pytest.mark.parametrize("advertisement", ["", "c" * 40 + "\trefs/pull/1/head\n", "main\trefs/heads/main\n",
    "c" * 40 + "\trefs/heads/main\n" + "b" * 40 + "\trefs/heads/main\n"])
def test_unverified_main_never_runs_pip(runtime, capsys, advertisement):
    runtime["remote"] = advertisement
    assert main(["upgrade"]) == 2
    assert "verify the main branch of the GitHub repository" in capsys.readouterr().err
    assert len(runtime["commands"]) == 1 and "ls-remote" in runtime["commands"][0]


def test_remote_failure_does_not_mutate_the_environment(runtime, capsys):
    runtime["failure"] = "resolve"
    assert main(["upgrade"]) == 2
    output = capsys.readouterr().err
    assert "verify the main branch of the GitHub repository" in output and "environment may have changed" not in output
    assert len(runtime["commands"]) == 1


def test_cancel_during_main_verification_does_not_start_package_installation(runtime, monkeypatch, capsys):
    def interrupt(source, executable):
        raise KeyboardInterrupt()
    monkeypatch.setattr(upgrade, "verified_main_commit", interrupt)
    assert main(["upgrade"]) == 130
    error = capsys.readouterr().err
    assert "Upgrade cancelled." in error and "The package was not changed." in error
    assert error.rstrip().endswith("  ca upgrade")
    assert not runtime["commands"]


def test_valid_but_unselected_replacement_stops_before_dependencies(runtime, capsys):
    runtime["installed_states"] = [["0.11.0", json.dumps(git_origin("c" * 40))]]
    assert main(["upgrade"]) == 2
    assert "does not match the verified main commit" in capsys.readouterr().err
    assert len([c for c in runtime["commands"] if "install" in c]) == 1


@pytest.mark.parametrize("check", [False, True])
def test_dependency_only_change_is_visible_without_claiming_a_package_update(runtime, capsys, check):
    use_release(runtime, "0.10.0")
    runtime["changes"] = {"example-dependency": "3.0"}
    assert main(["upgrade", *(["--check"] if check else [])]) == 0
    output = capsys.readouterr().out
    assert "example-dependency 3.0" in output and "up to date" not in output and "Updated package" not in output
    if check:
        assert "Package version 0.10.0 would stay the same." in output
        assert "Would install dependency: example-dependency 3.0" in output
    assert ("Start a new session" in output) == (not check)
    assert any("--refresh" in command for command in runtime["commands"]) == (not check)
    plans = [c for c in runtime["commands"] if "--report" in c and "--ignore-installed" not in c]
    assert ["--dry-run" in c for c in plans] == ([True] if check else [True, False])


def test_preview_without_pip_leaves_environment_untouched(runtime, capsys):
    use_release(runtime)
    runtime["pip"] = False
    assert main(["upgrade", "--check"]) == 2
    assert "Preview requires pip" in capsys.readouterr().err
    assert not runtime["commands"]


def test_windows_preview_never_creates_or_cleans_launcher_stashes(runtime, monkeypatch, capsys):
    use_release(runtime)
    monkeypatch.setattr(upgrade, "os", SimpleNamespace(name="nt", environ=os.environ, devnull=os.devnull, path=os.path))
    assert main(["upgrade", "--check", "--version", "0.11.0"]) == 0
    assert "Would install continuous-assurance 0.11.0" in capsys.readouterr().out
    assert not (Path(upgrade.sys.prefix) / ".ca-tmp").exists()
    assert all("--dry-run" in c for c in runtime["commands"] if "install" in c)
    assert all("--refresh" not in c for c in runtime["commands"])


@pytest.mark.parametrize("setting", ["install.target", "global.prefix", ":env:.python", "global.root", "install.user",
                                     "install.dry-run", "install.no-deps", "install.requirement", "install.editable"])
def test_pip_settings_cannot_redirect_or_fake_an_upgrade(runtime, capsys, setting):
    use_release(runtime)
    runtime["config"] = f"{setting}='1'"
    assert main(["upgrade"]) == 2
    assert "Disable pip's --" + setting.split(".")[-1] in capsys.readouterr().err
    assert all("install" not in c and "--refresh" not in c for c in runtime["commands"])


@pytest.mark.parametrize("report", ["invalid", "[]", '{"version": "0", "install": []}',
    '{"version":"1","install":{}}', '{"version":"1","install":[{}]}',
    '{"version":"1","install":[{"metadata":{"name":"bad name","version":"1"}}]}'])
def test_bad_report_cannot_look_like_a_noop(tmp_path, report):
    path = tmp_path / "report.json"
    path.write_text(report)
    with pytest.raises(ValueError, match="Cannot read the installation report"):
        upgrade.install_report(path)


@pytest.mark.parametrize("url", [None, "relative.whl", "https://index.invalid/file.whl\n--extra-index-url other"])
def test_unusable_wheel_reference_cannot_change_pip_settings(tmp_path, url):
    probe = tmp_path / "probe.json"
    wheel = tmp_path / "wheel.txt"
    probe.write_text(json.dumps({"version": "1", "install": [
        {"metadata": {"name": "continuous-assurance", "version": "1"}, "download_info": {"url": url}}]}))
    with pytest.raises(ValueError, match="Cannot read the installation report"):
        upgrade.install_report(probe, wheel_requirement=wheel)
    assert not wheel.exists()


def test_pip_urls_are_omitted_from_verbose_errors_and_retained_logs(monkeypatch, capsys):
    url = "https://user:password@private.invalid/simple/?token=secret"
    monkeypatch.setattr(upgrade.subprocess, "run", lambda command, **kwargs:
                        subprocess.CompletedProcess(command, 1, "Index " + url, "ERROR: Cannot connect to " + url))
    with pytest.raises(RuntimeError) as error:
        upgrade.run_package_command(["python", "-m", "pip"], verbose=True)
    log = Path(str(error.value).split("Details: ", 1)[1])
    try:
        for text in (str(error.value), capsys.readouterr().err, log.read_text()):
            assert "password" not in text and "secret" not in text and "private.invalid" not in text
    finally:
        log.unlink()


@pytest.mark.parametrize("failure,diagnostic", [
    ("config", "Cannot read pip configuration"), ("wheel", "could not find a compatible"),
    ("selection", "does not match the selected wheel"), ("report", "does not match pip's installation report"),
])
def test_inconsistent_pip_results_prevent_success_and_refresh(runtime, capsys, failure, diagnostic):
    use_release(runtime)
    if failure == "config":
        runtime.update(failure="config", config="https://token@private.invalid/simple/")
    elif failure == "wheel":
        runtime["wheel"] = None
    elif failure == "selection":
        runtime["wheel"] = "0.12.0"
    else:
        runtime["changes"] = {}
    assert main(["upgrade", "--version", "0.12.0"] if failure == "selection" else ["upgrade"]) == 2
    output = capsys.readouterr()
    assert diagnostic in output.err and "private.invalid" not in output.err
    assert "Updated package" not in output.out
    assert not any("--refresh" in c for c in runtime["commands"])
