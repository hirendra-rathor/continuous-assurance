"""Exercise setup and MCP from the packaging journey's already-built wheel.

The wheel and locked, cached dependencies install into a fresh venv offline.
The driver keeps its SDK; candidate commands use only the new environment.
Both host formats run here regardless of the local host's release-plan assignment.
Repeat setup, retained settings, portable exports and observing checks exercise
journey postconditions without rebuilding the wheel. A stale binding proves the
observer cannot repair profiles; only the explicit refresh restores them.
"""

import json
from pathlib import Path
import shutil
import subprocess
import sys
from zipfile import ZipFile
from email import message_from_bytes

from tools.release_qualification.contracts import ROOT, QualificationError
from tools.release_qualification.mcp_smoke import MCP_EXPECTATION, mcp_check
from tools.release_qualification.package_smoke import SmokeChecks, smoke_environment
from tools.release_qualification.sandbox import Sandbox
from tools.release_qualification.skills_smoke import skill_checks, skill_expectations
from tools.release_qualification.journey_steps import JourneySteps
from tools.release_qualification.preservation import HOSTS, RETAINED_OPTIONS, seed_profiles, retain_options, compare_profiles


def check_installed_assistants(wheel, output):
    sandbox = Sandbox(output, timeout=60)
    sandbox.create_environment(sys.executable)
    uv = shutil.which("uv")
    cache = subprocess.check_output([uv, "cache", "dir"], text=True).strip()
    # A clean CI cache populated by locked sync need not contain index listings
    # for a second resolution. Reuse locked artifact URLs, then install only the
    # wheel under test. --active selects the sandbox's VIRTUAL_ENV; the checkout
    # supplies dependency declarations and is never installed into that venv.
    commands = (
        ("install-locked-dependencies", [uv, "--cache-dir", cache, "sync", "--active", "--locked", "--offline",
                                        "--no-default-groups", "--no-install-project", "--project", ROOT]),
        ("install-built-wheel", [uv, "--cache-dir", cache, "pip", "install", "--offline", "--no-deps",
                                 "--python", sandbox.python, wheel]),
        ("check-built-wheel-dependencies", [uv, "--cache-dir", cache, "pip", "check", "--python", sandbox.python]),
    )
    for stage, arguments in commands:
        try:
            sandbox.run(stage, arguments)
        except QualificationError as exc:
            # Make failures readable in hosted pytest evidence, where the
            # temporary run directory itself is not an uploaded artifact.
            stderr = (sandbox.root / sandbox.commands[-1]["stderr"]).read_text()
            raise AssertionError(f"{exc}\n{stderr}") from exc
    with ZipFile(wheel) as archive:
        metadata = message_from_bytes(archive.read(next(name for name in archive.namelist() if name.endswith(".dist-info/METADATA"))))
    request = {"version": metadata["Version"]}
    preserved = seed_profiles(sandbox)
    expected = {}
    for host in ("codex", "claude"):
        expected.update(skill_expectations((host,)))
        expected[f"{host}-mcp"] = MCP_EXPECTATION
    checker = SmokeChecks(sandbox, expected)
    with smoke_environment(sandbox, host_git=True):
        for host in ("codex", "claude"):
            registrations = skill_checks(checker, request, (host,))
            mcp_check(checker, host, registrations.get(host), request)
    assert all(check["outcome"] == "passed" for check in checker.checks), json.dumps(checker.checks, indent=2)
    commands = json.loads((sandbox.root / "commands.json").read_text())
    servers = [command for command in commands if command["stage"] in ("smoke-codex-mcp", "smoke-claude-mcp")]
    assert len(servers) == 2 and all(command["returncode"] == 0 and not command.get("forced_termination") for command in servers)
    assert all(Path(check["observed"]["source_root"]).is_relative_to(sandbox.workspace)
               for check in checker.checks if check["id"].endswith("-mcp"))
    compare_profiles(sandbox, preserved)
    steps = JourneySteps(sandbox, {"request": request}, {}, "manual", sys.executable, lambda value: None)
    steps.preserved = retain_options(sandbox)
    steps.plugin("initial")
    steps.setup()
    steps.preservation()

    def observe_profiles():
        expectations = skill_expectations(HOSTS, configure=False)
        expectations.update({f"{host}-mcp": MCP_EXPECTATION for host in HOSTS})
        observer = SmokeChecks(sandbox, expectations)
        first = len(sandbox.commands)
        with smoke_environment(sandbox, host_git=True):
            for host in HOSTS:
                registrations = skill_checks(observer, request, (host,), configure=False, retained_options=RETAINED_OPTIONS)
                mcp_check(observer, host, registrations.get(host), request)
        assert not any("setup" in command["argv"] for command in sandbox.commands[first:])
        return observer.checks

    assert all(c["outcome"] == "passed" for c in observe_profiles())
    binding = sandbox.workspace / "profiles/codex/skills/design-graph/runtime.json"
    stale = json.loads(binding.read_text())
    stale["software_release"] = "0.0.0"
    binding.write_text(json.dumps(stale))
    observed = observe_profiles()
    failed = next(c for c in observed if c["id"] == "codex-skills")
    assert failed["diagnostic"]["code"] == "release-qualification.smoke-skill-binding"
    assert json.loads(binding.read_text()) == stale
    sandbox.run("explicit-refresh", [sandbox.python, "-I", "-m", "continuous_assurance", "setup", "--refresh"])
    assert all(c["outcome"] == "passed" for c in observe_profiles())
    steps.preservation()
    steps.plugin("reexported")
    steps.preservation()
    sandbox.cleanup()
    return sandbox.root
