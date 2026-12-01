"""Unit tests of installed Git selection, offline capability checks and bounded diagnostics.

Benign executable files and controlled process failures check recovery without
running tools. Real repository state remains in the integration suite.
"""

import os
from pathlib import Path
import subprocess
import pytest
from continuous_assurance.process_executable import git_executable
from continuous_assurance import repository_git
from continuous_assurance.model_workspace.checkout import observe_checkout
from continuous_assurance.repository_git import OfflineGitError, git_environment, offline_git_executable, run_git
from continuous_assurance.repository_files import InputError


@pytest.mark.parametrize("capability", ["option", "backport", "unprotected", "timeout"])
def test_inspection_qualifies_git_outside_the_checkout(tmp_path, monkeypatch, capability):
    executable = tmp_path / "installed-git"
    executable.touch()
    source = tmp_path / "source"
    (source / ".git").mkdir(parents=True)
    monkeypatch.setenv("GIT_ALLOW_PROTOCOL", "file")
    monkeypatch.setattr(repository_git, "git_executable", lambda **_: str(executable))
    probes = []

    def controlled(command, *, cwd, env, input, **limits):
        assert "-C" not in command and not cwd.is_relative_to(source)
        assert env["GIT_ALLOW_PROTOCOL"] == "" and env["GIT_NO_LAZY_FETCH"] == "1"
        probes.append(command[1:])
        stdout = stderr = b""
        status = 0
        if capability == "timeout":
            raise subprocess.TimeoutExpired(command, limits["timeout"])
        if "--version" in command:
            status = int(capability != "option")
            stdout = b"git version test"
        elif "cat-file" in command:
            stdout = input.strip() + b" missing\n"
            if capability == "backport":
                stderr = b"warning: lazy fetching disabled; some objects may not be available\n"
        return subprocess.CompletedProcess(command, status, stdout, stderr)

    monkeypatch.setattr(repository_git, "run_bounded", controlled)
    if capability in {"unprotected", "timeout"}:
        with pytest.raises(OfflineGitError, match="local-only"):
            observe_checkout(source)
        return
    assert offline_git_executable() == str(executable)
    count = len(probes)
    assert count == (1 if capability == "option" else 3)
    assert offline_git_executable() == str(executable) and len(probes) == count
    executable.write_bytes(b"replacement")
    assert offline_git_executable() == str(executable) and len(probes) == 2 * count


@pytest.mark.parametrize("location", ["root", "home"])
def test_excluded_installed_git_explains_recovery(tmp_path, monkeypatch, location):
    home = tmp_path / "home"
    tools = home / "installed tools"
    tools.mkdir(parents=True)
    executable = tools / ("git.exe" if os.name == "nt" else "git")
    executable.touch()
    executable.chmod(0o755)
    monkeypatch.setenv("PATH", str(tools))
    monkeypatch.chdir(Path(tmp_path.anchor) if location == "root" else home)
    with pytest.raises(FileNotFoundError, match="Git on PATH is inside an excluded source directory") as caught:
        git_executable(excluded_roots=(Path.cwd(),))
    assert "Run from an empty directory" in str(caught.value)
    retry = tmp_path / "retry"
    retry.mkdir()
    monkeypatch.chdir(retry)
    assert git_executable(excluded_roots=(Path.cwd(),)) == str(executable)


@pytest.mark.parametrize("fault", ["timeout", "long-stderr"])
def test_git_failure_diagnostics_are_bounded(tmp_path, monkeypatch, fault):
    def failed(root, command, input):
        if fault == "timeout":
            raise subprocess.TimeoutExpired(command, 30)
        return subprocess.CompletedProcess(command, 1, b"", b"fatal: " + b"x" * 1000 + b"\nsecond line")
    monkeypatch.setattr("continuous_assurance.repository_git._bounded_git", failed)
    with pytest.raises(InputError) as refused:
        run_git("repo:corpus", tmp_path, "rev-parse", "HEAD", code="corpus.source-unavailable")
    message = str(refused.value)
    assert "rev-parse" in message and refused.value.code == "corpus.source-unavailable"
    if fault == "timeout":
        assert "timed out after 30 seconds" in message
    else:
        assert len(message) < 600 and "second line" not in message


@pytest.mark.skipif(os.name != "nt", reason="Windows executable search and environment")
def test_native_git_ignores_cwd_shims_and_mixed_case_overrides(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "git.exe").touch()
    configured = tmp_path / "Program Files" / "Git" / "cmd"
    configured.mkdir(parents=True)
    (configured / "git.cmd").touch()
    monkeypatch.setenv("PATH", f'.;"{configured}"')
    monkeypatch.setenv("gIt_DiR", "unselected")
    with pytest.raises(FileNotFoundError, match="Git is required"):
        git_executable()
    executable = configured / "git.exe"
    executable.touch()
    assert git_executable() == str(executable)
    env = git_environment(isolate_configuration=True)
    assert "GIT_DIR" not in env and env["GIT_CONFIG_GLOBAL"] == os.devnull
    assert env["SYSTEMROOT"] == os.environ["SystemRoot"]
