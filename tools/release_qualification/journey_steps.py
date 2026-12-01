"""Execute documented user commands and observe their resulting installation.

All application behavior runs in the candidate environment. Acquisition uses a
separate empty venv so the convenience installer still creates its own runtime.
"""

from contextlib import contextmanager
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shlex
import shutil
from zipfile import ZipFile

from .acquisition import INDEX_URLS, download, identify, pip_command
from .contracts import QualificationError, write_document
from .install import observe_installation, verify_installation
from .journey_observations import verify_activation, verify_doctor, verify_setup
from .package_smoke import require, run_smoke_checks, smoke_checks, smoke_environment
from .preservation import HOSTS, compare_profiles, plugin_inventory, profile_root, retain_options, seed_profiles, snapshot
from .sandbox import HOST_PROBE, assistant_paths, check_host

INSTALLER_URL = "https://raw.githubusercontent.com/hirendra-rathor/continuous-assurance/main/install.sh"
PAYLOAD_PROBE = r'''
import hashlib, importlib.metadata as md, json, pathlib, sys, sysconfig
package = md.distribution("continuous-assurance")
root = pathlib.Path(package.locate_file("")).resolve()
expected = json.loads(pathlib.Path(sys.argv[1]).read_text())
files = {}
for name in expected:
    member = pathlib.PurePosixPath(name)
    base = root
    if member.parts[0].endswith(".data"):
        base = pathlib.Path(sysconfig.get_path("data")).resolve()
        member = pathlib.PurePosixPath(*member.parts[2:])
    path = base / member
    if not path.resolve().is_relative_to(base) or not path.is_file():
        files[name] = None
    else:
        with path.open("rb") as stream:
            files[name] = hashlib.file_digest(stream, "sha256").hexdigest()
print(json.dumps({"files": files, "origin": json.loads(package.read_text("direct_url.json") or "null")}))
'''


@contextmanager
def selected_runtime(sandbox, runtime):
    previous = sandbox.venv, sandbox.scripts, sandbox.python, sandbox.env
    sandbox.venv = runtime
    sandbox.scripts = runtime / ("Scripts" if os.name == "nt" else "bin")
    sandbox.python = sandbox.scripts / ("python.exe" if os.name == "nt" else "python")
    sandbox.env = {**sandbox.env, "VIRTUAL_ENV": str(runtime), "PATH": os.pathsep.join([str(sandbox.scripts), *assistant_paths(), "/usr/bin", "/bin"])}
    try:
        yield
    finally:
        sandbox.venv, sandbox.scripts, sandbox.python, sandbox.env = previous


class JourneySteps:
    def __init__(self, sandbox, plan, case, route, interpreter, observe):
        self.sandbox, self.plan, self.case = sandbox, plan, case
        self.route, self.interpreter, self.observe = route, interpreter, observe
        self.request = plan["request"]
        self.wheels = {}
        self.plugins = {}
        self.preserved = None

    def environment(self):
        sandbox = self.sandbox
        # Only the downloader environment is prepared here. A fresh shell route
        # must not accidentally test reuse of a harness-created runtime.
        with selected_runtime(sandbox, sandbox.workspace / "acquisition"):
            self.host = sandbox.create_environment(self.interpreter)
        self.observe(self.host)
        check_host(self.case, self.host)
        self.preserved = seed_profiles(sandbox)
        return {"host": self.host, "profiles_before": self.preserved}

    def acquire(self):
        sandbox = self.sandbox
        requests = {"candidate": self.request}
        if self.route.endswith("upgrade"):
            requests["previous"] = {"package": self.request["package"], **self.request["previous"]}
        observed = {}
        with selected_runtime(sandbox, sandbox.workspace / "acquisition"):
            for role, request in requests.items():
                wheel = download(sandbox, request, directory=sandbox.root / "artifacts" / role)
                artifact = identify(wheel, request, self.case, self.host)
                self.wheels[role] = wheel, artifact, request
                observed[role] = artifact
                self.observe(observed)
        if self.route.startswith("installer") or self.route == "automatic-upgrade":
            self.script = sandbox.root / "installer.sh"
            sandbox.run("fetch-installer", ["/usr/bin/curl", "--fail", "--location", "--silent", "--show-error",
                                            "--max-time", str(sandbox.timeout), "--output", self.script, INSTALLER_URL])
            observed["installer"] = {"url": INSTALLER_URL, "sha256": hashlib.sha256(self.script.read_bytes()).hexdigest()}
        return observed

    def install(self, *, role="candidate", index=False, repeat=False):
        sandbox = self.sandbox
        wheel, artifact, request = self.wheels[role]
        if self.route.startswith("installer") or index:
            sandbox.env["CA_PYTHON"] = os.path.abspath(shutil.which(self.interpreter) or self.interpreter)
            if self.route != "installer-default":
                sandbox.env["CA_RUNTIME"] = str(sandbox.venv)
            arguments = [] if self.route == "installer-latest" else ["--version", request["version"]]
            output = sandbox.run("installer", ["/bin/sh", self.script, *arguments])
            self.observe({"output": output})
            require(". " + shlex.quote(str(sandbox.venv / "bin/activate")) in output,
                    "journey-activation", "Installer did not print the activation command for its runtime.")
            return {"output": output}
        if not repeat:
            sandbox.create_environment(self.interpreter)
        requirement = wheel.as_uri() + "#sha256=" + artifact["sha256"]
        report = sandbox.root / ("pip-" + role + ("-repeat" if repeat else "") + ".json")
        output = sandbox.run("pip-install", pip_command(sandbox, "install", "--index-url", INDEX_URLS["pypi"],
                             "--only-binary=continuous-assurance", "--report", report, requirement))
        return {"output": output, "pip_report": json.loads(report.read_text())}

    def upgrade(self):
        sandbox = self.sandbox
        if self.route == "automatic-upgrade":
            output = sandbox.run("automatic-upgrade", [sandbox.python, "-I", "-m", "continuous_assurance",
                                 "upgrade", "--version", self.request["version"]])
            return {"output": output, "refresh": "automatic"}
        observed = self.install(repeat=True)
        self.observe(observed)
        observed["refresh_output"] = sandbox.run("manual-refresh", [sandbox.python, "-I", "-m",
                                                      "continuous_assurance", "setup", "--refresh"])
        return observed

    def identity(self, *, role="candidate", index=False):
        sandbox = self.sandbox
        wheel, artifact, request = self.wheels[role]
        observed = {"artifact": artifact, "runtime": str(sandbox.venv),
                    "runtime_host": json.loads(sandbox.run("observe-runtime", [sandbox.python, "-I", "-c", HOST_PROBE]))}
        self.observe(observed)
        check_host(self.case, observed["runtime_host"])
        observed["installation"] = observe_installation(sandbox, request["version"])
        self.observe(observed)
        verify_installation(observed["installation"], request, sandbox.venv)
        with ZipFile(wheel) as archive:
            expected = {}
            for name in archive.namelist():
                if name.endswith("/") or name.endswith(".dist-info/RECORD"):
                    continue
                path = PurePosixPath(name)
                data_member = path.parts[0].endswith(".data")
                require(not path.is_absolute() and ".." not in path.parts and
                        (not data_member or path.parts[1:] == ("data", "share", "continuous-assurance", "marketplace",
                                                               ".claude-plugin", "marketplace.json")),
                        "journey-wheel-layout", "Unexpected path in the wheel payload.")
                expected[name] = hashlib.sha256(archive.read(name)).hexdigest()
        payload = sandbox.root / (role + "-payload.json")
        write_document(payload, expected)
        observed["expected_files"] = expected
        observed["payload"] = json.loads(sandbox.run("compare-payload", [sandbox.python, "-I", "-c", PAYLOAD_PROBE, payload]))
        self.observe(observed)
        require(observed["payload"]["files"] == expected, "journey-payload", "Installed files differ from the selected wheel payload.")
        origin = observed["payload"]["origin"]
        require(origin is None if index else isinstance(origin, dict) and origin.get("archive_info", {}).get("hashes", {}).get("sha256") == artifact["sha256"],
                "journey-origin", "Installed origin does not match this route; local-wheel metadata cannot qualify automatic upgrades.")
        return observed

    def activation(self):
        sandbox = self.sandbox
        script = '. "$1/bin/activate"\npython -I -c \'import json,os,sys; print(json.dumps({"python":sys.executable,"prefix":sys.prefix,"virtual_env":os.environ.get("VIRTUAL_ENV")}))\'\ncommand -v ca\nca --version'
        original = sandbox.env
        sandbox.env = {key: value for key, value in original.items() if key != "VIRTUAL_ENV"}
        sandbox.env["PATH"] = "/usr/bin:/bin"
        try:
            output = sandbox.run("activate", ["/bin/sh", "-eu", "-c", script, "activate", sandbox.venv])
        except QualificationError as exc:
            raise QualificationError("journey-activation", f"The activation command failed: {exc}") from exc
        finally:
            sandbox.env = original
        observed = {"output": output}
        self.observe(observed)
        lines = output.splitlines()
        require(len(lines) == 3, "journey-activation", "Activated shell did not report Python, command and release.")
        observed.update(shell=json.loads(lines[0]), command=lines[1], version=lines[2])
        self.observe(observed)
        verify_activation(observed, sandbox.venv, sandbox.python, self.request["version"])
        return observed

    def setup(self, *, version=None, initial=False):
        reports = {}
        for host in HOSTS:
            root = profile_root(self.sandbox, host)
            output = self.sandbox.run("setup-" + host, [self.sandbox.python, "-I", "-m", "continuous_assurance", "setup",
                                      "--assistant", host, "--profile-root", root, "--format", "json"])
            report = reports[host] = json.loads(output)
            self.observe(reports)
            verify_setup(report, version or self.request["version"])
        compare_profiles(self.sandbox, self.preserved)
        if initial:
            self.preserved = retain_options(self.sandbox)
        return reports

    def smoke(self, *, role="candidate"):
        def progress(checks):
            self.observe({"checks": checks})
        checker = smoke_checks(self.sandbox, case=self.case, configure_profiles=False, progress=progress)
        request = self.request if role == "candidate" else self.request["previous"]
        checks = run_smoke_checks(self.sandbox, request, self.case, checker=checker,
                                  configure_profiles=False)
        require(all(check["outcome"] == "passed" for check in checks), "journey-smoke", "Observing smoke checks failed; setup was not rerun to repair the result.")
        return {"checks": checks}

    def plugin(self, name, *, version=None):
        sandbox = self.sandbox
        destination = sandbox.workspace / "plugins" / name
        sandbox.run("export-plugin", [sandbox.python, "-I", "-m", "continuous_assurance", "skills", "export-plugin", "--output", destination])
        with smoke_environment(sandbox, host_git=True):
            output = sandbox.run("plugin-doctor", [sandbox.python, "-I", "-m", "continuous_assurance", "modeler", "doctor", "--plugin-root", destination, "--format", "json"])
        report = json.loads(output)
        self.observe({"doctor": report})
        verify_doctor(report, version or self.request["version"], sandbox.python, destination / "skills")
        self.plugins[str(destination)] = plugin_inventory(destination)
        return {"doctor": report, "files": self.plugins[str(destination)]}

    def preservation(self):
        observed = {"expected_profiles": self.preserved, "profiles": snapshot(self.sandbox),
                    "expected_plugins": deepcopy(self.plugins), "plugins": {}}
        self.observe(observed)
        compare_profiles(self.sandbox, self.preserved)
        for directory, expected in self.plugins.items():
            actual = observed["plugins"][directory] = plugin_inventory(Path(directory))
            self.observe(observed)
            require(actual == expected, "journey-preservation", "A later operation changed an earlier portable plugin export.")
        return observed
