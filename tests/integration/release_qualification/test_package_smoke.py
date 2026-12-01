"""Check package smoke assertions across isolated Python, pip and script boundaries.

Fixture wheels substitute application commands and resources while retaining the
real installed resource resolver. These tests establish checker behavior; they
do not qualify a published package or execute a model or assistant session.
"""

import json
import os

import pytest

from tools.release_qualification.package_smoke import PROBE, run_package_checks
from tools.release_qualification.install import observe_installation
from tests.integration.release_qualification.smoke_support import VERSION, installed_sandbox


def run(sandbox, version=VERSION):
    return {item["id"]: item for item in run_package_checks(sandbox, {"version": version})}


def test_package_checks_use_candidate_and_preserve_independent_evidence(tmp_path):
    version = "1.2.3"
    sandbox, site = installed_sandbox(tmp_path, version=version)
    sandbox.env["OPA"] = "/host/opa"
    sandbox.env["OPA_EVAL_FORMAT"] = "pretty"
    original = dict(sandbox.env)
    result = run(sandbox, version)
    assert all(item["outcome"] == "passed" for item in result.values()), result
    assert result["package-identity"]["observed"]["distribution_root"] == str(site)
    resources = site / "continuous_assurance_resources"
    files = result["resources"]["observed"]["files"]
    assert files["root"] == str(resources)
    for name in ("design-graph", "design-proposal", "explore-design", "trace-modeling"):
        assert str(resources / "plugins/continuous-assurance-mcp/skills" / name / "SKILL.md") in files["files"]
    assert sandbox.env == original
    assert json.loads((sandbox.root / "smoke-checks.json").read_text()) == list(result.values())
    assert all(item["commands"] for item in result.values())


@pytest.mark.parametrize("version,requested,explorer", [
    ("0.10.0rc1", "0.10rc1", "continuous_assurance_workbench"),
    ("0.10.0rc2", "0.10.0RC2", "continuous_assurance_workbench"),
    ("0.11.0", "0.11", "continuous_assurance_design_explorer"),
])
def test_published_candidates_load_their_recorded_files(tmp_path, version, requested, explorer):
    sandbox, site = installed_sandbox(tmp_path, version=version, explorer=explorer)
    assert explorer in observe_installation(sandbox, requested)["module_paths"]
    checks = {check["id"]: check for check in run_package_checks(sandbox, {"version": requested})}
    identity, resources = checks["package-identity"], checks["resources"]
    assert identity["outcome"] == resources["outcome"] == "passed"
    assert identity["observed"]["modules"][explorer] == str(site / explorer / "__init__.py")
    files = resources["observed"]["files"]["files"]
    assert str(site / explorer / "static/continuous-assurance/app.mjs") in files
    assert str(site / "continuous_assurance_resources/distribution/skills/ca-design-proposal/SKILL.md") in files


def test_newer_candidate_cannot_satisfy_design_explorer_checks_with_workbench(tmp_path):
    sandbox, _ = installed_sandbox(tmp_path, explorer="continuous_assurance_workbench")
    checks = run(sandbox)
    assert checks["package-identity"]["diagnostic"]["code"] == "release-qualification.smoke-probe"
    assert checks["resources"]["diagnostic"]["code"] == "release-qualification.smoke-file-ownership"


def test_windows_dependency_check_requires_a_loadable_pywin32(tmp_path):
    sandbox, site = installed_sandbox(tmp_path)
    metadata = site / "pywin32-312.dist-info"
    metadata.mkdir()
    (metadata / "METADATA").write_text("Metadata-Version: 2.1\nName: pywin32\nVersion: 312\n")
    for available in (False, True):
        if available:
            (site / "win32api.py").write_text("")
        checks = run_package_checks(sandbox, {"version": VERSION}, target="Windows-x86_64")
        dependencies = next(check for check in checks if check["id"] == "dependencies")
        assert "imports win32api" in dependencies["expected"] and "pywin32 version" in dependencies["expected"]
        assert dependencies["observed"]["output"] == "No broken requirements found."
        if available:
            assert dependencies["outcome"] == "passed" and dependencies["observed"]["pywin32"] == "312"
        else:
            assert dependencies["outcome"] == "failed"
            assert dependencies["diagnostic"]["code"] == "release-qualification.command-failed"


@pytest.mark.parametrize("fault,check,code", [
    ("runtime-version", "package-identity", "smoke-version"),
    ("editable", "package-identity", "smoke-wheel"),
    ("missing-record", "package-identity", "smoke-wheel"),
    ("import", "package-identity", "smoke-probe"),
    ("resource", "resources", "smoke-file-ownership"),
    ("resource-escape", "resources", "smoke-file-ownership"),
    ("resource-unowned-target", "resources", "smoke-file-ownership"),
    ("resource-root", "resources", "smoke-resource-root"),
    ("cli-version", "ca-version", "smoke-version"),
    ("cli-malformed-version", "ca-version", "smoke-version"),
    ("cli-help", "ca-help", "smoke-cli-output"),
    ("resource-output", "resources", "smoke-resource-output"),
    ("command-escape", "ca-help", "smoke-command-ownership"),
])
def test_package_faults_fail_without_hiding_independent_checks(tmp_path, fault, check, code):
    sandbox, site = installed_sandbox(tmp_path)
    info = site / f"continuous_assurance-{VERSION}.dist-info"
    if fault == "runtime-version":
        (site / "continuous_assurance/repository_files.py").write_text("def software_release(): return '0.0.1'\n")
    elif fault == "editable":
        (info / "direct_url.json").write_text('{"dir_info":{"editable":true}}')
    elif fault == "missing-record":
        (info / "RECORD").unlink()
    elif fault == "import":
        (site / "agent_tools/__init__.py").write_text("import nonexistent_dependency\n")
    elif fault == "resource-root":
        (site / "continuous_assurance/runtime_resources.py").write_text(
            "from pathlib import Path\ndef runtime_root(): return Path(__file__).parent\n")
    elif fault.startswith("resource") and fault != "resource-output":
        resource = site / "continuous_assurance_resources/modelers/compact/modeler.yaml"
        resource.unlink()
        if fault in {"resource-escape", "resource-unowned-target"}:
            outside = (tmp_path if fault == "resource-escape" else site) / "outside.yaml"
            outside.write_text("wrong owner")
            resource.symlink_to(outside)
    elif fault == "command-escape":
        command = sandbox.scripts / ("ca.exe" if os.name == "nt" else "ca")
        command.unlink()
        command.symlink_to(sandbox.python.resolve())
    else:
        command = site / "continuous_assurance/command.py"
        original = command.read_text()
        if fault in {"cli-version", "cli-malformed-version"}:
            version = "0.0.1" if fault == "cli-version" else "not a version"
            command.write_text(original.replace('print(version("continuous-assurance"))', f"print({version!r})"))
        elif fault == "cli-help":
            command.write_text(original.replace('argparse.ArgumentParser().parse_args()', "print('no usage')"))
        else:
            command.write_text(original.replace('Semantic areas:', 'Unavailable areas:'))
    result = run(sandbox)
    assert result[check]["outcome"] == "failed", result
    assert result[check]["diagnostic"]["code"] == "release-qualification." + code
    assert result["dependencies"]["outcome"] == "passed"
    if fault == "runtime-version":
        assert result[check]["observed"]["runtime_version"] == "0.0.1"
        assert result[check]["observed"]["expected_version"] == VERSION
    elif fault in {"cli-version", "cli-malformed-version"}:
        assert result[check]["observed"]["version"] == ("0.0.1" if fault == "cli-version" else "not a version")
        assert result[check]["observed"]["expected_version"] == VERSION


@pytest.mark.parametrize("requirement", ["missing-dependency==1", "pip<1"])
def test_dependency_inconsistency_and_missing_command_are_both_reported(tmp_path, requirement):
    sandbox, site = installed_sandbox(tmp_path)
    metadata = site / f"continuous_assurance-{VERSION}.dist-info/METADATA"
    metadata.write_text(metadata.read_text() + f"Requires-Dist: {requirement}\n")
    (sandbox.scripts / ("agent-tools.exe" if os.name == "nt" else "agent-tools")).unlink()
    result = run(sandbox)
    assert result["dependencies"]["diagnostic"]["code"] == "release-qualification.command-failed"
    assert result["agent-tools-help"]["diagnostic"]["code"] == "release-qualification.command-start"
    assert result["resources"]["outcome"] == "passed"


def test_package_imports_through_a_site_packages_directory_alias(tmp_path):
    sandbox, site = installed_sandbox(tmp_path)
    alias = sandbox.venv / "site-alias"
    alias.symlink_to(site, target_is_directory=True)
    (site / "qualification-alias.pth").write_text(f"import sys; sys.path.insert(0, {str(alias)!r})\n")
    imported = sandbox.run("fixture-alias", [sandbox.python, "-I", "-c",
                           "import agent_tools; print(agent_tools.__file__)"])
    assert str(alias) in imported
    result = run(sandbox)
    assert all(item["outcome"] == "passed" for item in result.values()), result
    assert result["package-identity"]["observed"]["distribution_root"] == str(site)


@pytest.mark.parametrize('fault,code', [('missing', 'smoke-file-ownership'), ('symlink', 'smoke-skill-source')])
def test_skill_inventory_rejects_missing_recorded_members_and_links(tmp_path, fault, code):
    relative = 'continuous_assurance_resources/plugins/continuous-assurance-mcp/skills/design-graph/references/unused.md'
    sandbox, site = installed_sandbox(tmp_path, version='1.2.3', extra={relative: b'Bundled reference\n'})
    member = site / relative
    member.unlink()
    if fault == 'symlink':
        member.symlink_to(member.parent.parent / 'SKILL.md')
    result = json.loads(sandbox.run('fixture-skill-probe', [sandbox.python, '-I', PROBE, 'skills']))
    assert result['error']['code'] == code



def test_resource_file_and_release_report_faults_are_both_retained(tmp_path):
    sandbox, site = installed_sandbox(tmp_path)
    (site / "continuous_assurance_design_explorer/static/continuous-assurance/app.mjs").unlink()
    command = site / "continuous_assurance/command.py"
    command.write_text(command.read_text().replace("Semantic areas:", "Unavailable areas:"))
    result = run(sandbox)["resources"]
    assert result["outcome"] == "failed"
    assert result["diagnostic"]["code"] == "release-qualification.smoke-file-ownership"
    assert [(item["operation"], item["code"]) for item in result["observed"]["diagnostics"]] == [
        ("files", "release-qualification.smoke-file-ownership"),
        ("release-report", "release-qualification.smoke-resource-output"),
    ]
    assert "Unavailable areas:" in result["observed"]["release_report"]["output"]
    assert [sandbox.commands[index]["stage"] for index in result["commands"]] == [
        "smoke-resources", "smoke-ca-version"]
    assert json.loads((sandbox.root / "smoke-checks.json").read_text())[-1] == result
