"""Check assistant setup in disposable profiles against the acquired candidate."""

from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import tomllib

from packaging.version import Version

from .installed_probe import PREFIXED_SKILLS
from .package_smoke import PREFIXED_SKILL_RELEASES, expected_skills, require, versions_match


OWNER = ".continuous-assurance-install-owner"
SERVER = "continuous-assurance"
SERVER_ARGS = ["-I", "-m", "continuous_assurance", "mcp", "serve"]


def doctor_passed(report, version):
    """Check every readiness result required by the installed release."""
    checks = report.get("checks", [])
    names = {item["name"] for item in checks}
    expected = {"wheel", "dependencies", "opa", "modeler", "skill", "mcp", "git"}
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
        ("registration", "Saved MCP registration selects this environment's Python and standard launcher."),
        ("doctor", "Installed modeler doctor passes every host readiness check."),
    ) if configure or name != "setup"}


@contextmanager
def profile_environment(sandbox, host):
    original = sandbox.env
    root = sandbox.workspace / "profiles" / host
    sandbox.env = {key: value for key, value in original.items() if key != "CODEX_SKILLS_INSTALL_ROOT"}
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
        require((directory / OWNER).read_text() == skill + ":v1\n",
                "smoke-skill-content", f"Incorrect ownership marker for {skill}.")
        content = {key: value for key, value in inventory.items() if key != "runtime.json"}
        expected = {key: value for key, value in bundled[skill].items() if key != "runtime.json"}
        if OWNER not in expected:
            content.pop(OWNER)
        require(content == expected, "smoke-skill-content", f"Installed {skill} files differ from the candidate.")
    return observed


def saved_registration(checker, host, root, *, retained_options=None):
    # Parse the host's actual config, independently of the install receipt and
    # candidate config adapter. The returned argv is also the MCP launch source.
    path = root / ("config.toml" if host == "codex" else ".claude.json")
    if host == "codex":
        config = tomllib.loads(path.read_text())
        registered = config["mcp_servers"][SERVER]
    else:
        registered = json.loads(path.read_text())["mcpServers"][SERVER]
    observed = checker.observe(f"{host}-registration", {"config": str(path), "registration": registered})
    expected = {"command": str(checker.sandbox.python), "args": SERVER_ARGS}
    if host == "claude":
        expected["type"] = "stdio"
    expected.update(retained_options or {})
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


def skill_checks(checker, request, hosts, *, configure=True, retained_options=None):
    registrations = {}
    for host in hosts:
        with profile_environment(checker.sandbox, host) as root:
            def setup(host=host, root=root):
                result = command_report(checker, f"{host}-setup", "setup", "--assistant", host, "--profile-root", str(root), "--format", "json")
                require(result.get("outcome") == "ready" and set(result.get("skills", [])) == set(expected_skills(request["version"]))
                        and versions_match(request["version"], result.get("software_release")),
                        "smoke-setup", "Assistant setup did not report the complete candidate integration.")
                return result

            ready = checker.check(f"{host}-setup", setup) if configure else {}
            if ready is not None:
                checker.check(f"{host}-skills", lambda host=host, root=root: installed_skills(checker, host, root, request["version"]))
                registered = checker.check(f"{host}-registration", lambda host=host, root=root: saved_registration(checker, host, root, retained_options=(retained_options or {}).get(host)))
                if registered is not None:
                    registrations[host] = registered["registration"]

            def doctor(host=host, root=root):
                result = command_report(checker, f"{host}-doctor", "modeler", "doctor", "--assistant", host, "--format", "json")
                require(doctor_passed(result, request["version"]),
                        "smoke-doctor", "Modeler doctor did not pass all host readiness checks.")
                require(same_python(result.get("python"), checker.sandbox.python)
                        and versions_match(request["version"], result.get("software_release"))
                        and result.get("skill_directory") == str(root / "skills")
                        and result.get("mcp", {}).get("config_file") == str(root / ("config.toml" if host == "codex" else ".claude.json")),
                        "smoke-doctor", "Modeler doctor inspected a different runtime or assistant profile.")
                return result

            checker.check(f"{host}-doctor", doctor)
    return registrations
