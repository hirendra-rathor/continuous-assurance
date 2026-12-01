"""Check installed package behavior while the qualification sandbox is alive."""

from contextlib import contextmanager
import json
import os
import shutil
from pathlib import Path

from packaging.version import Version

from .contracts import QualificationError, write_document
from .installed_probe import DESIGN_EXPLORER_NAMESPACE, WORKBENCH_NAMESPACE, PREFIXED_SKILLS, SKILLS
from .plan import WINDOWS_TARGET


PROBE = Path(__file__).with_name("installed_probe.py")
WORKBENCH_RELEASES = {Version("0.10.0rc1"), Version("0.10.0rc2")}
PREFIXED_SKILL_RELEASES = WORKBENCH_RELEASES | {Version("0.11.0")}
PACKAGE_CHECKS = {
    "package-identity": "Installed metadata and runtime release match the candidate; imports belong to its wheel.",
    "dependencies": "pip check reports compatible installed dependencies.",
    "ca-help": "The installed ca command starts and reports usage.",
    "agent-tools-help": "The installed agent-tools command starts and reports usage.",
    "corpus-mcp-help": "The installed corpus-mcp command starts and reports usage.",
    "ca-version": "The installed ca --version reports the candidate release.",
    "resources": "Required wheel resources are readable and ca version loads their declarations.",
}


class SmokeChecks:
    """Aggregate independent checks, retaining each observation before continuing."""

    def __init__(self, sandbox, expected, *, progress=None):
        self.sandbox = sandbox
        self.progress = progress
        self.checks = [
            {"id": name, "expected": description, "outcome": "blocked", "commands": [],
             "diagnostic": {"code": "release-qualification.smoke-prerequisite",
                            "message": "The required prerequisite has not completed."}}
            for name, description in expected.items()
        ]

    def save(self):
        write_document(self.sandbox.root / "smoke-checks.json", self.checks)
        if self.progress:
            self.progress(self.checks)

    def observe(self, name, value):
        """Keep available evidence even if a later assertion or command fails."""
        item = next(item for item in self.checks if item["id"] == name)
        item["observed"] = value
        return value

    def check(self, name, operation):
        item = next(item for item in self.checks if item["id"] == name)
        first = len(self.sandbox.commands)
        try:
            item["observed"] = operation()
        except KeyboardInterrupt:
            item["outcome"] = "failed"
            item["diagnostic"] = {"code": "release-qualification.interrupted",
                                  "message": "Interrupted by the operator."}
            raise
        except (QualificationError, OSError, ValueError, KeyError, TypeError) as exc:
            item["outcome"] = "failed"
            item["diagnostic"] = failure_diagnostic(exc)
        else:
            item["outcome"] = "passed"
            item.pop("diagnostic", None)
        finally:
            item["commands"] = list(range(first, len(self.sandbox.commands)))
            self.save()
        return item.get("observed") if item["outcome"] == "passed" else None

    def probe(self, operation, *arguments):
        result = json.loads(self.sandbox.run(
            "smoke-" + operation, [self.sandbox.python, "-I", PROBE, operation, *arguments]))
        if "error" in result:
            error = result["error"]
            raise QualificationError(error["code"], error["message"])
        return result["observed"]

    def command(self, name, *arguments):
        executable = self.sandbox.scripts / (name + (".exe" if os.name == "nt" else ""))
        if not executable.resolve().is_relative_to(self.sandbox.scripts.resolve()):
            raise QualificationError("smoke-command-ownership", f"Command escapes the environment: {executable}")
        return self.sandbox.run("smoke-" + name + "-" + arguments[0].lstrip("-"),
                                [executable, *arguments])


def failure_diagnostic(exc):
    return {"code": exc.code if isinstance(exc, QualificationError)
            else "release-qualification.smoke-observation", "message": str(exc)}


def versions_match(expected, *observed):
    try:
        return all(Version(value) == Version(expected) for value in observed)
    except (TypeError, ValueError):
        return False


def require(condition, code, message):
    if not condition:
        raise QualificationError(code, message)


def uses_workbench_contract(version):
    """These published wheels shipped Workbench resources and requested MCP client roots."""
    return Version(version) in WORKBENCH_RELEASES


def explorer_namespace(version):
    return WORKBENCH_NAMESPACE if uses_workbench_contract(version) else DESIGN_EXPLORER_NAMESPACE


def expected_skills(version):
    """Use the skill names shipped in the selected release."""
    return PREFIXED_SKILLS if Version(version) in PREFIXED_SKILL_RELEASES else SKILLS


def package_expectations(target):
    if target == WINDOWS_TARGET:
        return {**PACKAGE_CHECKS, "dependencies": PACKAGE_CHECKS["dependencies"]
                + " The candidate interpreter imports win32api and reports the installed pywin32 version."}
    return PACKAGE_CHECKS


def package_checks(checker, request, *, target=None):
    """Use independent processes so one broken command does not hide other faults."""
    explorer = explorer_namespace(request["version"])

    def identity():
        observed = checker.observe("package-identity", checker.probe("identity", "--explorer-namespace", explorer))
        observed["expected_version"] = request["version"]
        require(versions_match(request["version"], observed["version"], observed["runtime_version"]),
                "smoke-version", "Installed releases disagree with the candidate.")
        return observed

    checker.check("package-identity", identity)

    def dependencies():
        python = checker.sandbox.python
        observed = checker.observe("dependencies", {"output": checker.sandbox.run(
            "smoke-dependencies", [python, "-I", "-m", "pip", "check"]).strip()})
        if target == WINDOWS_TARGET:
            observed["pywin32"] = checker.sandbox.run("smoke-pywin32", [python, "-I", "-c",
                "import win32api; from importlib.metadata import version; print(version('pywin32'))"]).strip()
        return observed

    checker.check("dependencies", dependencies)

    def help_text(name):
        output = checker.command(name, "--help")
        checker.observe(name + "-help", {"command": name, "output": output})
        require("usage:" in output.lower() and name in output, "smoke-cli-output",
                f"{name} --help did not identify the command and its usage.")
        return {"command": name, "usage_reported": True}

    for name in ("ca", "agent-tools", "corpus-mcp"):
        checker.check(name + "-help", lambda name=name: help_text(name))

    def version():
        output = checker.command("ca", "--version").strip()
        observed = checker.observe("ca-version", {"version": output, "expected_version": request["version"]})
        require(versions_match(request["version"], output), "smoke-version",
                "ca --version disagrees with the candidate.")
        return observed

    checker.check("ca-version", version)

    def resources():
        observed = checker.observe("resources", {"diagnostics": []})
        diagnostics = observed["diagnostics"]
        # Skill and Design Explorer files are independent of the declarations ca version reads.
        try:
            observed["files"] = checker.probe(
                "resources", "--explorer-namespace", explorer, "--skill-names", *expected_skills(request["version"]))
        except (QualificationError, OSError, ValueError, KeyError, TypeError) as exc:
            diagnostics.append({"operation": "files", **failure_diagnostic(exc)})
        try:
            output = checker.command("ca", "version")
            report = {"output": output, "expected_version": request["version"]}
            observed["release_report"] = report
            lines = output.splitlines()
            release_line = next((line for line in lines if line.startswith("Package: continuous-assurance ")), "")
            require(bool(release_line) and "Semantic areas:" in lines and any(line.startswith("Modeler:") for line in lines),
                    "smoke-resource-output", "ca version did not report the package, Semantic Areas and modeler.")
            report["version"] = release_line.split()[-1]
            require(versions_match(request["version"], report["version"]), "smoke-version",
                    "ca version disagrees with the candidate.")
        except (QualificationError, OSError, ValueError, KeyError, TypeError) as exc:
            diagnostics.append({"operation": "release-report", **failure_diagnostic(exc)})
        if diagnostics:
            raise QualificationError(diagnostics[0]["code"].removeprefix("release-qualification."),
                                     "; ".join(f"{item['operation']}: {item['message']}" for item in diagnostics))
        return observed

    checker.check("resources", resources)


@contextmanager
def smoke_environment(sandbox, *, host_git=False):
    # Package and OPA checks run with the candidate's scripts alone. Assistant
    # checks also use the installed host Git for Doctor and repository access.
    original = sandbox.env
    sandbox.env = {key: value for key, value in original.items()
                   if key != "OPA" and not key.startswith("OPA_")}
    paths = [str(sandbox.scripts)]
    if host_git:
        git = shutil.which("git.exe" if os.name == "nt" else "git")
        if git and Path(git).is_absolute():
            paths.append(str(Path(git).parent))
    sandbox.env["PATH"] = os.pathsep.join(paths)
    try:
        yield
    finally:
        sandbox.env = original


def run_package_checks(sandbox, request, *, target=None):
    checker = SmokeChecks(sandbox, package_expectations(target))
    with smoke_environment(sandbox):
        package_checks(checker, request, target=target)
    return checker.checks


def smoke_checks(sandbox, *, case=None, progress=None, configure_profiles=True):
    from .binary_smoke import OPA_CHECKS
    from .skills_smoke import assistant_hosts, skill_expectations
    from .mcp_smoke import MCP_EXPECTATION

    expected = {**package_expectations(case["target"] if case else None), **OPA_CHECKS}
    for host in assistant_hosts(case) if case else ("codex",):
        expected.update(skill_expectations((host,), configure=configure_profiles))
        expected[f"{host}-mcp"] = MCP_EXPECTATION
    return SmokeChecks(sandbox, expected, progress=progress)


def run_smoke_checks(sandbox, request, case, *, checker=None, configure_profiles=True, retained_options=None):
    from .binary_smoke import binary_checks
    from .skills_smoke import assistant_hosts, skill_checks
    from .mcp_smoke import mcp_check

    checker = checker or smoke_checks(sandbox, case=case, configure_profiles=configure_profiles)
    with smoke_environment(sandbox):
        package_checks(checker, request, target=case["target"])
        binary_checks(checker, case)
    with smoke_environment(sandbox, host_git=True):
        for host in assistant_hosts(case):
            registrations = skill_checks(checker, request, (host,), configure=configure_profiles, retained_options=retained_options)
            mcp_check(checker, host, registrations.get(host), request)
    return checker.checks
