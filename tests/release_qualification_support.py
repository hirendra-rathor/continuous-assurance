"""Supply explicit substitute assistant reports for journey component/integration tests.

These records exercise evidence validation and command orchestration. Real installed
assistant behavior remains covered by the shared wheel packaging test.
"""

from pathlib import Path

from tools.release_qualification.package_smoke import expected_skills, smoke_checks
from tools.release_qualification.preservation import HOSTS, RETAINED_OPTIONS
from tools.release_qualification.skills_smoke import SERVER_ARGS, assistant_hosts


def setup_reports(version):
    return {host: {"outcome": "ready", "software_release": version, "skills": list(expected_skills(version))}
            for host in HOSTS}


def doctor_report(version, python, skills):
    return {"outcome": "pass", "software_release": version, "python": str(python), "skill_directory": str(skills),
            "checks": [{"name": name, "outcome": "pass"} for name in ("wheel", "dependencies", "opa", "git", "modeler", "skill", "mcp")]}


def smoke_reports(case, runtime, workspace, version):
    runtime, workspace = Path(runtime), Path(workspace)
    checks = smoke_checks(None, case=case, configure_profiles=False).checks
    for check in checks:
        check.update(outcome="passed", commands=[0], observed={"substitute": True})
        check.pop("diagnostic", None)
    by_id = {check["id"]: check for check in checks}
    for host in assistant_hosts(case):
        root = workspace / "profiles" / host
        config = str(root / ("config.toml" if host == "codex" else ".claude.json"))
        registration = {"command": str(runtime / "bin/python"), "args": SERVER_ARGS, **RETAINED_OPTIONS[host]}
        if host == "claude":
            registration["type"] = "stdio"
        by_id[f"{host}-registration"]["observed"] = {"config": config, "registration": registration, "python_prefix": str(runtime)}
        by_id[f"{host}-doctor"]["observed"] = {**doctor_report(version, runtime / "bin/python", root / "skills"),
                                                 "mcp": {"config_file": config}}
    return {"checks": checks}
