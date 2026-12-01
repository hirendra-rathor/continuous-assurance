"""Unit checks for Windows wheel CI's registry selection, Claude report and Browse teardown.

Host output and Windows process exits are supplied here. The platform wheel
workflow exercises the installed host and actual process tree on Windows.
"""

import io
from pathlib import Path
import subprocess
import sys
from unittest.mock import MagicMock

import pytest

from tools.windows_workflow import claude_host, model


@pytest.mark.parametrize("registry_succeeds", [True, False])
def test_model_verifier_requires_focused_registry_checks_before_authoring(monkeypatch, tmp_path, registry_succeeds):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "path", list(sys.path))
    exercise = MagicMock()
    load = MagicMock(return_value={"exercise_job_runner": exercise})
    monkeypatch.setattr(model.runpy, "run_path", load)
    sandbox = tmp_path / "installed workflow"
    registry = "tests/component/workspace/test_clone_registry.py"

    def check_registry(args, *, cwd, check):
        assert args == [
            sys.executable, "-I", "-m", "pytest", "-v", "-c", str(sandbox / "pytest.ini"),
            f"{registry}::test_model_directory_respects_platform_staging_name_aliases",
            f"{registry}::test_registry_lock_excludes_another_process_and_recovers_after_exit",
        ]
        assert cwd == sandbox and check
        for name in (registry, "tests/__init__.py", "tests/lifecycle_test_support.py"):
            assert (sandbox / name).read_bytes() == (Path(model.__file__).resolve().parents[2] / name).read_bytes()
        assert (sandbox / "pytest.ini").read_text() == "[pytest]\npythonpath = .\n"
        assert not (sandbox / "conftest.py").exists()
        load.assert_not_called()
        if not registry_succeeds:
            raise subprocess.CalledProcessError(1, args)
        return subprocess.CompletedProcess(args, 0)

    monkeypatch.setattr(model.subprocess, "run", check_registry)
    if registry_succeeds:
        model.main()
        exercise.assert_called_once_with(sandbox, after_reconciliation=model.inspect_baseline)
    else:
        with pytest.raises(subprocess.CalledProcessError):
            model.main()
        load.assert_not_called()
        exercise.assert_not_called()


@pytest.mark.parametrize("value", [b"Connected", "✓ Connected".encode(), "√ Connected".encode(),
                                   "√ Connected".encode("cp437")])
def test_claude_accepts_a_positive_status(value):
    claude_host.check_status(b"  Scope: User\r\n  Status: " + value + b"\r\n  Type: stdio\r\n")


@pytest.mark.parametrize("report", [
    b"  Status: Disconnected\r\n", b"  Status: not connected\r\n",
    b"  Status: temporarily Connected\r\n", b"  Command: C:\\Connected\\python.exe\r\n",
    b"  Status: Connected\r\n  Status: Disconnected\r\n", "  Status: ✗ Connected\r\n".encode(),
])
def test_claude_rejects_a_failed_missing_or_ambiguous_status(report):
    with pytest.raises(ValueError, match="Expected one connected Claude MCP registration"):
        claude_host.check_status(report)


@pytest.mark.parametrize("second_poll,expected", [(1, AssertionError), (None, subprocess.CalledProcessError)])
def test_browse_reports_the_original_failure_when_the_tree_has_already_exited(monkeypatch, tmp_path, second_poll, expected):
    process = MagicMock()
    process.__enter__.return_value = process
    process.pid = 123
    process.stdout = io.StringIO("Browse failed to start\n")
    process.poll.side_effect = [None, second_poll]
    monkeypatch.setattr(model.subprocess, "Popen", lambda *args, **kwargs: process)

    def taskkill(args, **kwargs):
        assert args == ["taskkill", "/T", "/F", "/PID", "123"]
        result = subprocess.CompletedProcess(args, 128 if second_poll is not None else 5)
        if kwargs.get("check"):
            result.check_returncode()
        return result

    monkeypatch.setattr(model.subprocess, "run", taskkill)
    with pytest.raises(expected) as failure:
        model.browse(tmp_path, qualified=False)
    if second_poll is not None:
        assert "start" in str(failure.value)
        process.wait.assert_called_once_with(timeout=15)
    else:
        assert failure.value.returncode == 5
