"""Component checks for private directory creation, protection and cleanup on the host OS."""

import os
from pathlib import Path
import stat

import pytest

from continuous_assurance import private_workspace
from continuous_assurance.private_workspace import private_directory


def test_private_workspace_is_independent_of_temp_and_cwd(tmp_path, monkeypatch):
    for name in ("TMPDIR", "TMP", "TEMP"):
        monkeypatch.setenv(name, str(tmp_path))
    monkeypatch.chdir(tmp_path)
    with private_directory(prefix="ca-work-") as first, private_directory(prefix="ca-work-") as second:
        assert first.is_absolute() and first.name.startswith("ca-work-") and first != second
        assert not first.is_relative_to(tmp_path)
        if os.name != "nt":
            assert stat.S_IMODE(first.stat().st_mode) == 0o700
        (first / "child").mkdir()
        (first / "child" / "result").write_text("private")
    assert not first.exists() and not second.exists()


def test_cleanup_preserves_caller_failure():
    with pytest.raises(RuntimeError, match="interrupted"):
        with private_directory(prefix="ca-work-") as directory:
            raise RuntimeError("interrupted")
    assert not directory.exists()


def test_cleanup_retries_a_released_windows_file_handle(tmp_path, monkeypatch):
    directory = tmp_path / "child"
    directory.mkdir()
    (directory / "profile").touch()
    remove = private_workspace.shutil.rmtree
    error = PermissionError("sharing violation")
    error.winerror = 32
    calls = []

    def release_after_first_attempt(path):
        calls.append(path)
        if len(calls) == 1:
            raise error
        remove(path)

    monkeypatch.setattr(private_workspace.shutil, "rmtree", release_after_first_attempt)
    private_workspace._remove(directory)
    assert calls == [directory, directory] and not directory.exists()


@pytest.mark.parametrize("prefix", ["../child", "/absolute", r"C:\temp", "x/y"])
def test_prefix_cannot_change_parent(prefix):
    with pytest.raises(ValueError, match="filename prefix"), private_directory(prefix=prefix):
        pytest.fail("unexpected workspace")


@pytest.mark.skipif(os.name == "nt", reason="POSIX directory ownership")
def test_unsafe_parent_fails_before_creation(tmp_path, monkeypatch):
    parent = tmp_path / "shared"
    parent.mkdir()
    parent.chmod(0o777)
    monkeypatch.setattr(private_workspace, "Path", lambda _: Path(parent))
    with pytest.raises(OSError, match="Check /tmp ownership and permissions"), private_directory(prefix="ca-work-"):
        pytest.fail("unexpected workspace")
    assert not list(parent.iterdir())
