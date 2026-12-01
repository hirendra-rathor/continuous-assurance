"""Supply explicit substitute assistant reports for journey component/integration tests.

These records exercise evidence validation and command orchestration. Real installed
assistant behavior remains covered by the shared wheel packaging test.
"""

from pathlib import Path

from tools.release_qualification.package_smoke import expected_skills, smoke_checks
from tools.release_qualification.preservation import HOSTS
from tools.release_qualification.skills_smoke import SERVER_ARGS, MARKETPLACE, PLUGIN, assistant_hosts


def setup_reports(version):
    return {host: {"outcome": "ready", "status": "enabled", "plugin": f"{PLUGIN}@{MARKETPLACE}", "software_release": version, "skills": list(expected_skills(version))}
            for host in HOSTS}


def doctor_report(version, python, skills, *, native=False):
    native_checks = ("plugin",) if native else ()
    return {"outcome": "pass", "software_release": version, "python": str(python), "skill_directory": str(skills),
            "checks": [{"name": name, "outcome": "pass"} for name in ("wheel", "dependencies", "opa", "git", "modeler", *native_checks, "skill", "mcp")]}


def smoke_reports(case, runtime, workspace, version):
    runtime, workspace = Path(runtime), Path(workspace)
    checks = smoke_checks(None, case=case, configure_profiles=False).checks
    for check in checks:
        check.update(outcome="passed", commands=[0], observed={"substitute": True})
        check.pop("diagnostic", None)
    by_id = {check["id"]: check for check in checks}
    for host in assistant_hosts(case):
        root = workspace / "profiles" / host
        directory = (root / "plugins/cache" / MARKETPLACE / PLUGIN / version if host == "codex" else
                     runtime / "share/continuous-assurance/marketplace/plugins" / PLUGIN)
        config = str(directory / ".mcp.json")
        registration = {"command": str(runtime / "bin/python"), "args": [*SERVER_ARGS, "--expected-release", version],
                        "type": "stdio"}
        by_id[f"{host}-registration"]["observed"] = {"config": config, "registration": registration, "python_prefix": str(runtime)}
        by_id[f"{host}-doctor"]["observed"] = {**doctor_report(version, runtime / "bin/python", directory / "skills", native=True),
                                                 "mcp": {"config_file": config}}
    return {"checks": checks}
