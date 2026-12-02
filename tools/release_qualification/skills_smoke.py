"""Check assistant setup in disposable profiles against the acquired candidate."""

from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path

from packaging.version import Version

from .installed_probe import PREFIXED_SKILLS
from .package_smoke import PREFIXED_SKILL_RELEASES, expected_skills, require, versions_match


MARKETPLACE = "continuous-assurance-toolkit"
PLUGIN = "continuous-assurance-mcp"
SERVER = "continuous-assurance"
SERVER_ARGS = ["-I", "-m", "continuous_assurance", "mcp", "serve"]


def doctor_passed(report, version, *, native=False):
    """Check every readiness result required by the installed release."""
    checks = report.get("checks", [])
    names = {item["name"] for item in checks}
    expected = {"wheel", "dependencies", "opa", "modeler", "skill", "mcp", "git"}
    if native:
        expected.add("plugin")
    release = Version(version)
    # Earlier wheels, including the published prefixed-skill releases, can
    # report six checks. If they do report Git, its result must also pass.
    if "git" not in names and (release < Version("0.3.0rc1") or release in PREFIXED_SKILL_RELEASES):
        expected.remove("git")
    return (report.get("outcome") == "pass" and names == expected and len(checks) == len(names)
            and all(item["outcome"] == "pass" for item in checks))


def assistant_hosts(case):
    if case["environment"] == "native" and case["target"] in {"Linux-x86_64", "Windows-x86_64"}:
        return ("codex", "claude")
    return ("codex",)


def skill_expectations(hosts, *, configure=True):
    return {f"{host}-{name}": description for host in hosts for name, description in (
        ("setup", "The installed ca sets up a fresh assistant profile."),
        ("skills", "All four skills match the candidate's bundled files and runtime binding."),
        ("registration", "The installed plugin declares the release-checked stdio launcher for this Python."),
        ("doctor", "Installed modeler doctor passes every host readiness check."),
    ) if configure or name != "setup"}


@contextmanager
def profile_environment(sandbox, host):
    original = sandbox.env
    root = sandbox.workspace / "profiles" / host
    sandbox.env = original.copy()
    sandbox.env["CODEX_HOME" if host == "codex" else "CLAUDE_CONFIG_DIR"] = str(root)
    try:
        yield root
    finally:
        sandbox.env = original


def same_python(actual, expected):
    if not isinstance(actual, str) or not Path(actual).is_absolute():
        return False
    first, second = Path(actual), Path(expected)
    return first.parent.resolve() == second.parent.resolve() and first.samefile(second)


def file_inventory(directory):
    require(directory.is_dir() and not directory.is_symlink(), "smoke-skill-content", f"Missing regular skill directory: {directory}")
    result = {}
    for path in sorted(directory.rglob("*")):
        require(not path.is_symlink() and (path.is_file() or path.is_dir()),
                "smoke-skill-content", f"Unexpected skill member: {path}")
        if path.is_file():
            result[path.relative_to(directory).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    return result


def installed_skills(checker, host, root, version):
    name = f"{host}-skills"
    names = expected_skills(version)
    observed = checker.observe(name, {"bundled": checker.probe("skills", "--skill-names", *names), "installed": {}})
    skills_root = root / "skills"
    require(not skills_root.is_symlink(), "smoke-skill-content", "The installed skill root must be a regular directory.")
    bundled = observed["bundled"]["skills"]
    require(set(bundled) == set(names), "smoke-skill-content", "Candidate must bundle all four public skills.")
    for retired in sorted(set(PREFIXED_SKILLS).difference(names)):
        path = skills_root / retired
        require(not os.path.lexists(path), "smoke-skill-content", f"Retired skill remains in the qualification profile: {path}")
    for skill in names:
        directory = skills_root / skill
        inventory = file_inventory(directory)
        record = observed["installed"][skill] = {"files": inventory}
        binding = record["binding"] = json.loads((directory / "runtime.json").read_text())
        require(set(binding) == {"software_release", "python"}
                and versions_match(version, binding["software_release"])
                and same_python(binding["python"], checker.sandbox.python),
                "smoke-skill-binding", f"{skill} is not bound to the candidate environment and release.")
        content = {key: value for key, value in inventory.items() if key != "runtime.json"}
        expected = {key: value for key, value in bundled[skill].items() if key != "runtime.json"}
        require(content == expected, "smoke-skill-content", f"Installed {skill} files differ from the candidate.")
    return observed


def check_plugin_path(path, host, profile, runtime):
    require(isinstance(path, str) and Path(path).is_absolute(), "smoke-plugin-path", "Missing installed plugin path.")
    directory = Path(path)
    cache = profile / "plugins/cache" / MARKETPLACE / PLUGIN
    source = runtime / "share/continuous-assurance/marketplace/plugins" / PLUGIN
    require((host == "claude" and directory == source) or directory.parent == cache,
            "smoke-plugin-path", f"Unexpected {host} plugin location: {path}")
    return directory


def installed_root(sandbox, host, profile, setup):
    if setup:
        path = setup.get("installed_path")
    else:
        records = json.loads((sandbox.venv / ".continuous-assurance/native-plugins.json").read_bytes())
        record, = (item for item in records if item["assistant"] == host and Path(item["profile_root"]) == profile)
        path = record["installed_path"]
    return check_plugin_path(path, host, profile, sandbox.venv)


def saved_registration(checker, host, root, version):
    # Read the declaration in the assistant's installed copy independently of Doctor.
    path = root / ".mcp.json"
    registered = json.loads(path.read_bytes())["mcpServers"][SERVER]
    observed = checker.observe(f"{host}-registration", {"config": str(path), "registration": registered})
    expected = {"command": str(checker.sandbox.python), "args": [*SERVER_ARGS, "--expected-release", version], "type": "stdio"}
    comparable = dict(registered)
    if same_python(comparable.get("command"), checker.sandbox.python):
        comparable["command"] = str(checker.sandbox.python)
    require(comparable == expected, "smoke-registration", "Saved MCP registration does not select the candidate launcher.")
    # Check the registered interpreter without importing application namespaces:
    # an unrelated package fault must not block this server's lifecycle check.
    observed["python_prefix"] = checker.sandbox.run(
        f"smoke-{host}-launcher", [registered["command"], "-I", "-c", "import sys; print(sys.prefix)"]).strip()
    require(Path(observed["python_prefix"]).resolve() == checker.sandbox.venv.resolve(),
            "smoke-registration", "The registered Python did not select the candidate environment.")
    return observed


def command_report(checker, name, *arguments):
    """Preserve JSON output even when the installed command exits unsuccessfully."""
    first = len(checker.sandbox.commands)
    try:
        output = checker.command("ca", *arguments)
    finally:
        if len(checker.sandbox.commands) > first:
            record = checker.sandbox.commands[-1]
            path = checker.sandbox.root / record["stdout"]
            if path.exists():
                checker.observe(name, {"output": path.read_text(encoding="utf-8", errors="replace")})
    report = json.loads(output)
    require(isinstance(report, dict), "smoke-command-report", "The installed command did not return a JSON object.")
    checker.observe(name, report)
    return report


def skill_checks(checker, request, hosts, *, configure=True):
    registrations = {}
    for host in hosts:
        with profile_environment(checker.sandbox, host) as root:
            def setup(host=host, root=root):
                result = command_report(checker, f"{host}-setup", "setup", "--assistant", host, "--profile-root", str(root), "--format", "json")
                require(result.get("outcome") == "ready" and result.get("status") == "enabled"
                        and result.get("plugin") == f"{PLUGIN}@{MARKETPLACE}" and set(result.get("skills", [])) == set(expected_skills(request["version"]))
                        and versions_match(request["version"], result.get("software_release")),
                        "smoke-setup", "Assistant setup did not report the complete candidate integration.")
                return result

            ready = checker.check(f"{host}-setup", setup) if configure else {}
            if ready is not None:
                def bundle(host=host, root=root, ready=ready):
                    return installed_root(checker.sandbox, host, root, ready)
                checker.check(f"{host}-skills", lambda host=host, bundle=bundle: installed_skills(checker, host, bundle(), request["version"]))
                registered = checker.check(f"{host}-registration", lambda host=host, bundle=bundle: saved_registration(checker, host, bundle(), request["version"]))
                if registered is not None:
                    registrations[host] = registered["registration"]

            def doctor(host=host, root=root):
                result = command_report(checker, f"{host}-doctor", "modeler", "doctor", "--assistant", host, "--format", "json")
                require(doctor_passed(result, request["version"], native=True),
                        "smoke-doctor", "Modeler doctor did not pass all host readiness checks.")
                directory = check_plugin_path(str(Path(result.get("skill_directory", "")).parent), host, root, checker.sandbox.venv)
                require(same_python(result.get("python"), checker.sandbox.python)
                        and versions_match(request["version"], result.get("software_release"))
                        and result.get("skill_directory") == str(directory / "skills")
                        and result.get("mcp", {}).get("config_file") == str(directory / ".mcp.json"),
                        "smoke-doctor", "Modeler doctor inspected a different runtime or assistant profile.")
                return result

            checker.check(f"{host}-doctor", doctor)
    return registrations
