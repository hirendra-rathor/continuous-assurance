"""Own disposable qualification state and bounded child processes on native hosts."""

from __future__ import annotations

from contextlib import contextmanager, suppress
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import tempfile
import time
from datetime import datetime, timezone

from .contracts import ROOT, QualificationError, write_document

# This probe runs with the selected interpreter and uses only its standard library.
HOST_PROBE = r"""
import glob, json, os, platform, re, subprocess, sysconfig
system = platform.system()
architecture = platform.machine().lower()
architecture = {"amd64": "x86_64", "arm64": "aarch64" if system == "Linux" else "arm64"}.get(architecture, architecture)
libc_name, libc_version = platform.libc_ver()
if system == "Linux":
    try:
        libc_name, libc_version = os.confstr("CS_GNU_LIBC_VERSION").split()
    except (AttributeError, OSError, ValueError):
        for loader in glob.glob("/lib/ld-musl-*.so.1"):
            result = subprocess.run([loader], capture_output=True, text=True, timeout=5)
            match = re.search(r"Version (\d+\.\d+(?:\.\d+)?)", result.stderr + result.stdout)
            if match:
                libc_name, libc_version = "musl", match[1]
                break
os_version = platform.mac_ver()[0] if system == "Darwin" else platform.release()
if system == "Windows":
    # The Windows process can report a different native architecture under emulation.
    # The interpreter's build tag determines which wheel pip can install.
    tag = sysconfig.get_platform()
    architecture = {"win-amd64": "x86_64", "win-arm64": "arm64", "win32": "x86"}.get(tag, tag)
    os_version = f"{platform.win32_edition()} {platform.version()}"
print(json.dumps(dict(system=system, architecture=architecture, python=platform.python_version(),
 implementation=platform.python_implementation(), os_version=os_version,
 libc_name=libc_name, libc_version=libc_version)))
"""


def check_host(case: dict, host: dict) -> None:
    if (
        host["implementation"] != "CPython"
        or ".".join(host["python"].split(".")[:2]) != case["python"]
        or host["system"] + "-" + host["architecture"] != case["target"]
    ):
        raise QualificationError(
            "environment-mismatch",
            f"Case requires {case['target']} CPython {case['python']}; observed {host}.",
        )
    family = case["environment"]
    if family == "native":
        return
    if family == "macos":
        # macOS 11 and later use one wheel compatibility tag per major release.
        observed = host["os_version"]
        release = re.fullmatch(r"([0-9]+)\.[0-9]+(?:\.[0-9]+)?", observed)
        if host["system"] != "Darwin" or not release or f"{release[1]}.0" != case["minimum"]:
            raise QualificationError(
                "compatibility-mismatch",
                f"Requires the macOS release series for {case['minimum']}. Observed {host['system']} {observed}.",
            )
        return
    name, observed = host["libc_name"], host["libc_version"]
    if name != family or ".".join(observed.split(".")[:2]) != case["minimum"]:
        raise QualificationError(
            "compatibility-mismatch",
            f"Requires {family} {case['minimum']}.x; observed {name} {observed}. A newer host does not test the minimum.",
        )


def assistant_paths():
    """Include installed assistant commands and the Git and Node launchers they use."""
    return list(dict.fromkeys(str(Path(path).parent) for command in ("git", "codex", "claude", "node")
                              if (path := shutil.which(command)) and Path(path).is_absolute()))


def isolated_environment(workspace: Path, scripts: Path) -> dict[str, str]:
    # Preserve OS launch and explicit network trust/proxy facilities, not user
    # package configuration, interpreter paths, credentials, or assistant profiles.
    keep = {
        "SYSTEMROOT",
        "WINDIR",
        "COMSPEC",
        "PATHEXT",
        "PROCESSOR_ARCHITECTURE",
        "PROCESSOR_ARCHITEW6432",
        "LANG",
        "LC_ALL",
        "TZ",
        "SSL_CERT_FILE",
        "SSL_CERT_DIR",
        "HTTPS_PROXY",
        "HTTP_PROXY",
        "NO_PROXY",
        "https_proxy",
        "http_proxy",
        "no_proxy",
    }
    env = {key: value for key, value in os.environ.items() if key in keep}
    for key, folder in {
        "HOME": "home",
        "USERPROFILE": "home",
        "XDG_CONFIG_HOME": "config",
        "XDG_CACHE_HOME": "cache",
        "XDG_DATA_HOME": "data",
        "XDG_STATE_HOME": "state",
        "APPDATA": "config",
        "LOCALAPPDATA": "cache",
        "CODEX_HOME": "codex",
        "CLAUDE_CONFIG_DIR": "claude",
        "TMPDIR": "tmp",
        "TMP": "tmp",
        "TEMP": "tmp",
    }.items():
        path = workspace / folder
        path.mkdir(parents=True, exist_ok=True)
        env[key] = str(path)
    system_paths = (
        [str(Path(env.get("SYSTEMROOT", "C:/Windows")) / "System32")]
        if os.name == "nt"
        else ["/usr/bin", "/bin"]
    )
    env.update(
        PATH=os.pathsep.join([str(scripts), *assistant_paths(), *system_paths]),
        PIP_CONFIG_FILE=os.devnull,
        PIP_NO_CACHE_DIR="1",
        PIP_DISABLE_PIP_VERSION_CHECK="1",
        PIP_NO_INPUT="1",
        PIP_KEYRING_PROVIDER="disabled",
        PYTHONNOUSERSITE="1",
    )
    return env


class Sandbox:
    """One owned workspace with durable logs beside its disposable environment."""

    def __init__(self, output: Path, timeout: int):
        output = output.expanduser().resolve()
        if output.is_relative_to(ROOT):
            raise QualificationError(
                "workspace-in-checkout",
                "Choose an evidence directory outside the repository checkout.",
            )
        if timeout < 1:
            raise QualificationError(
                "invalid-timeout", "Timeout must be a positive number of seconds."
            )
        output.mkdir(parents=True, exist_ok=True)
        self.root = Path(tempfile.mkdtemp(prefix="ca-qualification-", dir=output))
        self.workspace = self.root / "workspace"
        self.cwd = self.workspace / "working"
        self.cwd.mkdir(parents=True)
        self.venv = self.workspace / "venv"
        self.scripts = self.venv / ("Scripts" if os.name == "nt" else "bin")
        self.python = self.scripts / ("python.exe" if os.name == "nt" else "python")
        self.env = isolated_environment(self.workspace, self.scripts)
        self.timeout = timeout
        self.commands = []
        (self.root / "artifacts").mkdir()

    @contextmanager
    def process(self, stage: str, arguments: list, *, interactive=False):
        """Retain command evidence and stop any process still alive on context exit.

        Interactive consumers own protocol reads and natural shutdown assertions;
        this owner still supplies isolation, logs and emergency process cleanup.
        """
        arguments = [str(argument) for argument in arguments]
        number = len(self.commands)
        stdout, stderr = (
            self.root / f"{number:02}-{stage}.stdout.log",
            self.root / f"{number:02}-{stage}.stderr.log",
        )
        record = {
            "stage": stage,
            "argv": arguments,
            "cwd": str(self.cwd),
            "started_at": datetime.now(timezone.utc).isoformat(),
            "stdout": stdout.name,
            "stderr": stderr.name,
            "returncode": None,
            "timed_out": False,
        }
        started = time.monotonic()
        self.commands.append(record)
        # Retain the attempted command even if the parent process is interrupted.
        write_document(self.root / "commands.json", self.commands)
        process = None
        try:
            with stdout.open("wb") as out, stderr.open("wb") as err:
                options = (
                    {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
                    if os.name == "nt"
                    else {"start_new_session": True}
                )
                process = subprocess.Popen(
                    arguments,
                    cwd=self.cwd,
                    env=self.env,
                    stdin=subprocess.PIPE if interactive else subprocess.DEVNULL,
                    stdout=subprocess.PIPE if interactive else out,
                    stderr=err,
                    **options,
                )
                completed = False
                try:
                    yield process, out, record
                    completed = True
                finally:
                    if process.poll() is None or (interactive and not completed):
                        if self._stop(process):
                            record["forced_termination"] = True
                    if interactive:
                        # A killed peer can leave buffered writes behind. Their
                        # close error must not replace the original diagnostic.
                        for stream in (process.stdin, process.stdout):
                            with suppress(OSError):
                                stream.close()
        except OSError as exc:
            raise QualificationError(
                "command-start", f"Cannot start {stage}: {exc}"
            ) from exc
        finally:
            record["returncode"] = process.returncode if process is not None else None
            record["duration_seconds"] = round(time.monotonic() - started, 3)
            write_document(self.root / "commands.json", self.commands)

    def run(self, stage: str, arguments: list, *, timeout: int | None = None) -> str:
        with self.process(stage, arguments) as (process, out, record):
            try:
                process.wait(timeout=timeout or self.timeout)
            except subprocess.TimeoutExpired as exc:
                record["timed_out"] = True
                raise QualificationError("command-timeout", f"{stage} exceeded its deadline; see {record['stderr']}.") from exc
            if process.returncode:
                raise QualificationError("command-failed", f"{stage} exited {process.returncode}; see {record['stderr']}.")
        return (self.root / record["stdout"]).read_text(encoding="utf-8", errors="replace")

    def _stop(self, process):
        signaled = False
        if os.name == "nt":
            taskkill = (
                Path(self.env.get("SYSTEMROOT", "C:/Windows")) / "System32/taskkill.exe"
            )
            try:
                result = subprocess.run(
                    [str(taskkill), "/PID", str(process.pid), "/T", "/F"],
                    capture_output=True,
                    timeout=10,
                    check=False,
                )
                signaled = result.returncode == 0
            finally:
                if process.poll() is None:
                    process.kill()
                    signaled = True
        else:
            try:
                os.killpg(process.pid, signal.SIGKILL)
                signaled = True
            except ProcessLookupError:
                pass
        process.wait(timeout=10)
        return signaled

    def create_environment(self, interpreter: str) -> dict:
        selected = shutil.which(interpreter)
        if selected is None:
            raise QualificationError("interpreter-unavailable", interpreter)
        selected = os.path.abspath(
            selected
        )  # Preserve a venv launcher rather than resolving its symlink.
        self.run("create-venv", [selected, "-I", "-m", "venv", self.venv])
        self.env["VIRTUAL_ENV"] = str(self.venv)
        return json.loads(
            self.run("observe-host", [self.python, "-I", "-c", HOST_PROBE])
        )

    def cleanup(self) -> None:
        # Only this newly created workspace is disposable. Evidence is its sibling.
        shutil.rmtree(self.workspace)
