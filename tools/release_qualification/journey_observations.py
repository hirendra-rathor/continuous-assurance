"""Check journey observations without requiring a retained runtime on disk.

Live stages and coverage share report predicates. Retained comparisons bind those
reports to the route's identity, seeded profiles and earlier plugin inventories.
"""

from copy import deepcopy
from pathlib import Path
import re

from .package_smoke import expected_skills, require, versions_match
from .preservation import HOSTS, RETAINED_OPTIONS
from .skills_smoke import SERVER_ARGS, assistant_hosts, doctor_passed


def same_path(actual, expected):
    return isinstance(actual, str) and Path(actual).is_absolute() and Path(actual) == Path(expected)


def verify_activation(observed, runtime, python, version):
    shell = observed.get("shell", {})
    require(isinstance(shell, dict) and same_path(shell.get("python"), python) and same_path(shell.get("prefix"), runtime)
            and same_path(shell.get("virtual_env"), runtime)
            and same_path(observed.get("command"), Path(runtime) / "bin/ca")
            and versions_match(version, observed.get("version")),
            "journey-activation", "Activation selected another environment, Python, ca command or release.")


def verify_setup(report, version):
    require(isinstance(report, dict) and report.get("outcome") == "ready"
            and set(report.get("skills", [])) == set(expected_skills(version))
            and versions_match(version, report.get("software_release")),
            "journey-setup", "Setup did not report the complete selected integration.")


def verify_doctor(report, version, python, skills):
    require(isinstance(report, dict), "journey-plugin", "Doctor must return a report object.")
    require(doctor_passed(report, version)
            and same_path(report.get("skill_directory"), skills)
            and same_path(report.get("python"), python)
            and versions_match(version, report.get("software_release")),
            "journey-plugin", "Doctor did not pass for the selected runtime, release and skill directory.")


def _inventory(files):
    return isinstance(files, dict) and bool(files) and all(
        isinstance(name, str) and name and isinstance(digest, str) and re.fullmatch(r"[a-f0-9]{64}", digest)
        for name, digest in files.items())


def retained_stage(stage, identity, workspace, profiles, plugins, case):
    """Recheck passed reports; callers advance identity and export state in order."""
    name, observed = stage["id"], stage["observed"]
    runtime = identity["runtime"]
    python = identity["installation"]["python"]
    version = identity["installation"]["version"]
    workspace = Path(workspace)
    if name == "activation":
        verify_activation(observed, runtime, python, version)
    elif name.endswith("setup"):
        require(set(observed) == set(HOSTS), "journey-setup", "Both assistant setup reports are required.")
        for host in HOSTS:
            verify_setup(observed[host], version)
    elif name.endswith("plugin"):
        directory = workspace / "plugins" / {"previous-plugin": "previous", "repeat-plugin": "repeated", "plugin": "portable"}[name]
        verify_doctor(observed["doctor"], version, python, directory / "skills")
        require(_inventory(observed.get("files")), "journey-preservation", "A portable export must retain its file inventory.")
        plugins[str(directory)] = observed["files"]
    elif "preservation" in name:
        expected = deepcopy(profiles)
        require(set(expected) == set(HOSTS), "journey-preservation", "Both seeded profiles are required.")
        for host in HOSTS:
            require(bool(expected[host]["settings"]) and _inventory(expected[host]["skill_files"]),
                    "journey-preservation", "Seeded unrelated settings and skill bytes must be recorded.")
            expected[host]["owned_options"] = RETAINED_OPTIONS[host]
        require(observed.get("expected_profiles") == expected and observed.get("profiles") == expected
                and bool(plugins) and observed.get("expected_plugins") == plugins and observed.get("plugins") == plugins,
                "journey-preservation", "Retained profiles or exports disagree with their earlier observations.")
    elif name.endswith("smoke"):
        checks = {check["id"]: check["observed"] for check in observed["checks"]}
        for host in assistant_hosts(case):
            root = workspace / "profiles" / host
            config = root / ("config.toml" if host == "codex" else ".claude.json")
            registration = checks[f"{host}-registration"]
            expected = {"command": python, "args": SERVER_ARGS, **RETAINED_OPTIONS[host]}
            if host == "claude":
                expected["type"] = "stdio"
            require(isinstance(registration, dict) and registration.get("registration") == expected
                    and same_path(registration.get("python_prefix"), runtime)
                    and same_path(registration.get("config"), config),
                    "journey-smoke", "Retained registration does not select this route's runtime and profile.")
            doctor = checks[f"{host}-doctor"]
            verify_doctor(doctor, version, python, root / "skills")
            require(isinstance(doctor.get("mcp"), dict) and same_path(doctor["mcp"].get("config_file"), config),
                    "journey-smoke", "Retained Doctor inspected another assistant profile.")
