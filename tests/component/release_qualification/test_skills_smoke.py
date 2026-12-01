"""Check qualification's skill comparisons using temporary profiles at component level.

Candidate probes and command results are substitutes; installed-wheel setup and
the live MCP exchange belong to the shared packaging integration journey.
"""

import json
from pathlib import Path
import sys

import pytest

from tools.release_qualification.installed_probe import PREFIXED_SKILLS, SKILLS
from tools.release_qualification.package_smoke import SmokeChecks
from tools.release_qualification.contracts import QualificationError
from tools.release_qualification.sandbox import Sandbox
from tools.release_qualification.skills_smoke import (
    OWNER, SERVER_ARGS, assistant_hosts, file_inventory, installed_skills,
    profile_environment, saved_registration, skill_expectations, skill_checks,
)


@pytest.fixture
def profile(tmp_path, monkeypatch, request):
    version = getattr(request, "param", "1.2.3")
    sandbox = Sandbox(tmp_path, 5)
    sandbox.python = Path(sys.executable)
    sandbox.venv = Path(sys.prefix)
    checker = SmokeChecks(sandbox, skill_expectations(("codex", "claude")))
    root = sandbox.workspace / "profiles/codex"
    bundled = {}
    names = PREFIXED_SKILLS if version == "0.11.0" else SKILLS
    for name in names:
        directory = root / "skills" / name
        directory.mkdir(parents=True)
        (directory / "SKILL.md").write_text(f"# {name}\n")
        (directory / "references").mkdir()
        (directory / "references/guide.md").write_text("Bundled guide\n")
        if name in ("design-proposal", "explore-design"):
            (directory / OWNER).write_text(name + ":v1\n")
        bundled[name] = file_inventory(directory)
        (directory / OWNER).write_text(name + ":v1\n")
        (directory / "runtime.json").write_text(json.dumps({"software_release": version, "python": sys.executable}))
    monkeypatch.setattr(checker, "probe", lambda operation, *args: {"skills": bundled} if operation == "skills" else {})
    return checker, root


@pytest.mark.parametrize("profile", ["0.11.0"], indirect=True)
def test_published_release_qualifies_with_its_prefixed_skills(profile):
    checker, root = profile
    observed = installed_skills(checker, "codex", root, "0.11.0")
    assert set(observed["installed"]) == set(PREFIXED_SKILLS)


def test_current_release_rejects_a_retained_predecessor(profile):
    checker, root = profile
    previous = root / "skills/ca-design-graph"
    previous.mkdir()
    (previous / "SKILL.md").write_text("# Previous Design Graph\n")
    (previous / OWNER).write_text("ca-design-graph:v1\n")
    with pytest.raises(QualificationError, match="ca-design-graph") as exc:
        installed_skills(checker, "codex", root, "1.2.3")
    assert exc.value.code == "release-qualification.smoke-skill-content"


@pytest.mark.parametrize("fault,code", [(None, None), ("missing", "content"), ("changed", "content"),
    ("extra", "content"), ("link", "content"), ("root-link", "content"), ("release", "binding"), ("python", "binding"), ("owner", "content")])
def test_all_skills_are_compared_with_bundle_and_bound_runtime(profile, fault, code):
    checker, root = profile
    directory = root / "skills" / SKILLS[-1]
    if fault == "missing": (directory / "SKILL.md").unlink()
    elif fault == "changed": (directory / "references/guide.md").write_text("wrong")
    elif fault == "extra": (directory / "extra.md").write_text("extra")
    elif fault == "link": (directory / "link").symlink_to(directory / "SKILL.md")
    elif fault == "root-link":
        (root / "skills").rename(root / "skill-target")
        (root / "skills").symlink_to(root / "skill-target", target_is_directory=True)
    elif fault == "owner": (directory / OWNER).write_text("wrong")
    elif fault in ("release", "python"):
        binding = {"software_release": "9" if fault == "release" else "1.2.3",
                   "python": "/different/venv/python" if fault == "python" else sys.executable}
        (directory / "runtime.json").write_text(json.dumps(binding))
    checker.check("codex-skills", lambda: installed_skills(checker, "codex", root, "1.2.3"))
    result = checker.checks[1]
    assert result["outcome"] == ("failed" if fault else "passed")
    assert result["observed"]["bundled"]["skills"]
    if fault:
        assert result["diagnostic"]["code"] == "release-qualification.smoke-skill-" + code


@pytest.mark.parametrize("host", ["codex", "claude"])
@pytest.mark.parametrize("fault", [None, "args", "python", "env", "prefix"])
def test_saved_registration_is_parsed_and_checked_before_execution(profile, host, fault):
    checker, root = profile
    registration = {"command": sys.executable, "args": SERVER_ARGS}
    if host == "claude": registration["type"] = "stdio"
    if fault == "args": registration["args"] = ["--help"]
    elif fault == "python": registration["command"] = "/foreign/python"
    elif fault == "env": registration["env"] = {"PYTHONPATH": "/checkout"}
    elif fault == "prefix": checker.sandbox.venv = root / "different-venv"
    if host == "codex":
        (root / "config.toml").write_text("[mcp_servers.continuous-assurance]\n" +
            "\n".join(f"{key} = {json.dumps(value)}" for key, value in registration.items() if key != "env") +
            ('\n[mcp_servers.continuous-assurance.env]\nPYTHONPATH = "/checkout"\n' if fault == "env" else ""))
    else:
        (root / ".claude.json").write_text(json.dumps({"mcpServers": {"continuous-assurance": registration}}))
    result = checker.check(f"{host}-registration", lambda: saved_registration(checker, host, root))
    item = next(item for item in checker.checks if item["id"] == f"{host}-registration")
    assert item["observed"]["registration"] == registration
    assert (result is None) == bool(fault)
    if fault: assert item["diagnostic"]["code"] == "release-qualification.smoke-registration"
    else: assert item["commands"] and item["observed"]["python_prefix"] == sys.prefix


def test_profile_environment_ignores_override_and_restores_sandbox(profile):
    checker, _ = profile
    sandbox = checker.sandbox
    original = sandbox.env
    with profile_environment(sandbox, "codex") as root:
        assert "CODEX_SKILLS_INSTALL_ROOT" not in sandbox.env
        assert sandbox.env["CODEX_HOME"] == str(root)
        assert root.is_relative_to(sandbox.workspace)
    assert sandbox.env is original
    assert assistant_hosts({"target": "Linux-x86_64", "environment": "native"}) == ("codex", "claude")
    assert assistant_hosts({"target": "Linux-x86_64", "environment": "glibc"}) == ("codex",)


@pytest.mark.parametrize("version,accepts_legacy", [
    ("0.11.0", True), ("0.2.0rc1", True), ("0.3.0rc1", False), ("0.3.0", False),
])
def test_doctor_requires_git_for_the_public_runtime(version, accepts_legacy):
    from tools.release_qualification.skills_smoke import doctor_passed
    names = ("wheel", "dependencies", "opa", "modeler", "skill", "mcp")
    report = {"outcome": "pass", "checks": [{"name": name, "outcome": "pass"} for name in names]}
    assert doctor_passed(report, version) == accepts_legacy
    report["checks"].append({"name": "git", "outcome": "fail"})
    assert not doctor_passed(report, version)
    report["checks"][-1]["outcome"] = "pass"
    assert doctor_passed(report, version)


@pytest.mark.parametrize("fault", [None, "setup-report", "setup-skills", "doctor-check", "doctor-profile", "doctor-report", "identity"])
def test_setup_failure_blocks_launch_but_doctor_failure_preserves_registration(profile, monkeypatch, fault):
    checker, root = profile
    (root / "config.toml").write_text('[mcp_servers.continuous-assurance]\ncommand = ' + json.dumps(sys.executable)
                                      + '\nargs = ' + json.dumps(SERVER_ARGS))

    def command(name, *arguments):
        assert arguments[-2:] == ("--format", "json")
        assert "--host" not in arguments
        if arguments[0] == "setup":
            return json.dumps([] if fault == "setup-report" else {"outcome": "ready", "skills": SKILLS[:-1] if fault == "setup-skills" else SKILLS, "software_release": "1.2.3"})
        result = {"outcome": "pass", "python": sys.executable, "software_release": "1.2.3",
                  "skill_directory": str(root / "skills"), "mcp": {"config_file": str(root / "config.toml")},
                  "checks": [{"name": item, "outcome": "pass"} for item in ("wheel", "dependencies", "opa", "git", "modeler", "skill", "mcp")]}
        if fault == "doctor-check": result["checks"].pop()
        if fault == "doctor-profile": result["skill_directory"] = "/other/profile/skills"
        return json.dumps([] if fault == "doctor-report" else result)

    monkeypatch.setattr(checker, "command", command)
    original_probe = checker.probe

    def probe(operation, *args):
        if operation == "identity" and fault == "identity":
            raise QualificationError("smoke-file-ownership", "An unrelated namespace is not owned by the candidate.")
        return original_probe(operation, *args)

    monkeypatch.setattr(checker, "probe", probe)
    registrations = skill_checks(checker, {"version": "1.2.3"}, ("codex",))
    checks = {item["id"]: item for item in checker.checks}
    if fault in ("setup-report", "setup-skills"):
        assert registrations == {} and checks["codex-registration"]["outcome"] == "blocked"
        assert checks["codex-setup"]["diagnostic"]["code"] == "release-qualification.smoke-" + ("command-report" if fault == "setup-report" else "setup")
        assert checks["codex-doctor"]["outcome"] == "passed"
    else:
        assert registrations["codex"]["args"] == SERVER_ARGS
        assert checks["codex-skills"]["outcome"] == "passed"
        assert checks["codex-registration"]["outcome"] == "passed"
        assert checks["codex-doctor"]["outcome"] == ("failed" if fault and fault != "identity" else "passed")
