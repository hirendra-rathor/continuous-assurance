"""Check the pip-installed Windows wheel from its activated Command Prompt."""

from email import message_from_string
from contextlib import closing
import hashlib
from importlib import import_module
from importlib import metadata
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import sysconfig
from tempfile import TemporaryDirectory
from threading import Timer
from unittest.mock import patch

from packaging.requirements import Requirement
import win32api
import win32con
import win32security
import win32file
import pywintypes

from continuous_assurance._tools.runtime_checks import check_opa, selected_wheel
from continuous_assurance.private_workspace import private_directory
from continuous_assurance.process_executable import git_executable
from continuous_assurance.repository_git import run_git


def check_installed_git():
    """Exercise Git for Windows' dispatcher after -C, including a real submodule helper."""
    with TemporaryDirectory() as fixture:
        base = Path(fixture)
        project, child, linked = (base / name for name in ("source project", "child project", "linked tree"))
        git = git_executable()

        def setup(*args):
            subprocess.run([git, "-c", "user.name=Fixture", "-c", "user.email=test@example.invalid",
                            "-c", "protocol.file.allow=always", *map(str, args)],
                           cwd=base, check=True, capture_output=True)

        for path in (child, project):
            setup("init", "-b", "main", path)
            setup("-C", path, "commit", "--allow-empty", "-m", "Initialize fixture")
        setup("-C", project, "submodule", "add", child, "nested project")
        setup("-C", project, "commit", "-am", "Record the submodule")
        setup("-C", project, "worktree", "add", "--detach", linked)
        original = Path.cwd()
        os.chdir(project)
        try:
            with patch.dict(os.environ, {"PATH": os.pathsep.join((".", str(project), os.environ["PATH"])),
                                         "GIT_EXEC_PATH": "relative helper path"}):
                def inspect(path, *args):
                    return run_git("repo:fixture", path, *args, code="fixture.git")

                assert not inspect(project, "status", "--porcelain")
                assert inspect(project, "rev-parse", "HEAD") == inspect(linked, "rev-parse", "HEAD")
                assert b"nested project" in inspect(project, "submodule", "status")
                helper_dir = Path(os.fsdecode(inspect(project, "--exec-path")).strip())
                assert helper_dir.is_absolute() and not helper_dir.is_relative_to(base)
        finally:
            os.chdir(original)
    print("Installed Git inspected an ordinary checkout, linked worktree and submodule from a path with spaces.")


def check_private_directory():
    with closing(win32security.OpenProcessToken(win32api.GetCurrentProcess(), win32con.TOKEN_QUERY)) as token:
        user = win32security.GetTokenInformation(token, win32security.TokenUser)[0]
    with TemporaryDirectory() as fixture:
        shared = Path(fixture) / "shared"
        access = pywintypes.SECURITY_ATTRIBUTES()
        access.SECURITY_DESCRIPTOR = win32security.ConvertStringSecurityDescriptorToSecurityDescriptor(
            "D:P(A;OICI;FA;;;BU)", win32security.SDDL_REVISION_1)
        win32file.CreateDirectory(str(shared), access)
        with patch.dict(os.environ, {"TEMP": str(shared), "TMP": str(shared)}):
            with private_directory(prefix="ca-wheel-") as workspace:
                assert workspace.is_absolute() and not workspace.is_relative_to(shared)
                file = workspace / "result"
                file.touch()
                for path in (workspace, file):
                    descriptor = win32security.GetNamedSecurityInfo(
                        str(path), win32security.SE_FILE_OBJECT, win32security.DACL_SECURITY_INFORMATION)
                    acl = descriptor.GetSecurityDescriptorDacl()
                    assert acl is not None and acl.GetAceCount() == 1
                    (kind, flags), mask, sid = acl.GetAce(0)
                    assert kind == win32security.ACCESS_ALLOWED_ACE_TYPE and sid == user and mask
                    if path == workspace:
                        assert descriptor.GetSecurityDescriptorControl()[0] & win32security.SE_DACL_PROTECTED
                        assert flags & win32con.OBJECT_INHERIT_ACE and flags & win32con.CONTAINER_INHERIT_ACE
                # Browser descendants may still hold a file while their job exits.
                handle = win32file.CreateFile(str(file), win32con.GENERIC_READ, win32con.FILE_SHARE_READ,
                                              None, win32con.OPEN_EXISTING, 0, None)
                release = Timer(0.15, handle.Close)
                release.start()
            release.join()
            assert not workspace.exists()
        # Selecting a profile another ordinary account can modify must fail
        # before creating anything in it, even if it is on local NTFS.
        with patch("win32profile.GetUserProfileDirectory", return_value=str(shared)):
            try:
                with private_directory(prefix="ca-wheel-"):
                    raise AssertionError("Accepted a shared profile directory")
            except OSError as exc:
                assert "Cannot create a private workspace" in str(exc)
        assert not list(shared.iterdir())
        print("Private NTFS workspace and child DACL verified with a shared TEMP.")


def main():
    assert platform.system() == "Windows" and platform.machine().lower() == "amd64"
    assert sys.implementation.name == "cpython" and sysconfig.get_platform() == "win-amd64"
    venv = Path(sys.prefix)
    assert win32api.GetVolumeInformation(Path.cwd().anchor)[4] == "NTFS"
    git = subprocess.check_output(["git", "--version"], text=True).strip()
    assert ".windows." in git, git
    print(platform.platform(), sys.version, "NTFS", git)
    checkout = Path(__file__).resolve().parents[1]
    assert not Path.cwd().is_relative_to(checkout) and not venv.is_relative_to(checkout)
    cli = shutil.which("ca")
    assert sys.prefix != sys.base_prefix and cli and Path(cli) == venv / "Scripts/ca.exe"
    assert shutil.which("opa") is None, "OPA must be absent from PATH"

    distribution = metadata.distribution("continuous-assurance")
    built, = (checkout / "dist").glob("*.whl")
    assert built.name == f"continuous_assurance-{distribution.version}-py3-none-win_amd64.whl"
    wheel = message_from_string(distribution.read_text("WHEEL"))
    assert wheel.get_all("Tag") == ["py3-none-win_amd64"] and wheel["Root-Is-Purelib"] == "false"
    requires = [Requirement(entry) for entry in distribution.requires]
    pywin32, = (req for req in requires if req.name == "pywin32")
    assert pywin32.marker.evaluate() and not pywin32.marker.evaluate({"sys_platform": "linux"})
    assert metadata.version("pywin32") in pywin32.specifier
    # The NTFS and process implementations load these extensions from the venv.
    for module in ("pywintypes", "win32file", "win32event", "win32job", "win32process"):
        import_module(module)
    assert win32api.GetCurrentProcessId() == os.getpid()
    check_private_directory()
    check_installed_git()

    # Doctor's OPA check launches the installed evaluator and verifies its version
    # and Rego language. The separate modeler check requires native file capture.
    executable = Path(check_opa())
    assert Path(check_opa(selected_wheel())) == executable
    assert executable.is_relative_to(venv)
    assert executable == distribution.locate_file("continuous_assurance/_bin/opa.exe")
    manifest = checkout / "distribution/opa/release.json"
    target = json.loads(manifest.read_text(encoding="utf-8"))["targets"]["Windows-x86_64"]
    with executable.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    assert digest == target["sha256"]
    print(f"{built.name} | {cli} | {executable} | SHA-256 {digest}")


if __name__ == "__main__":
    main()
