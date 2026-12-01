"""Integration checks for modeling-skill distribution and runtime selection.

These checks exercise the four installed public skills, migration from previous names,
runtime binding, and portable host manifests with temporary destinations.
They never launch Codex or Claude or change user skills. Shared installer tests
own rollback fault injection; these cases qualify the actual modeling packages.
Doctor cases use real editable-runtime selection with disposable evaluators;
policy suites own evaluation of policy rules.
"""

import json
from pathlib import Path
import shlex
import shutil
import subprocess
import sys

import pytest

from continuous_assurance.cli import main
from continuous_assurance.contract_validation.schemas import validate_payload_uri
from tools.schema_uris import schema_id
from continuous_assurance.repository_files import software_release
from continuous_assurance.runtime_resources import runtime_root
from continuous_assurance.skill_distribution import export_plugin, install
from continuous_assurance._tools.skill_packages import OWNER, PREVIOUS_NAMES, SKILLS, SkillPackageError, validate_package


@pytest.mark.parametrize("host_root", [".agents/skills", ".claude/skills"])
def test_installed_skill_binds_interpreter_and_migrates_owned_names(tmp_path, host_root):
    root = tmp_path / "project" / host_root
    other = root / "other/SKILL.md"
    other.parent.mkdir(parents=True)
    other.write_text("Unrelated installed skill")
    for name in (old for names in PREVIOUS_NAMES.values() for old in names):
        previous = root / name
        previous.mkdir()
        (previous / "SKILL.md").write_text(f"---\nname: {name}\ndescription: Earlier installation\n---\n")
        (previous / OWNER).write_text(f"{name}:v1\n")
    installed = install(str(root))
    assert {p.name for p in root.iterdir()} == {"other", *SKILLS}
    assert installed == {name: root / name for name in SKILLS}
    for name, package in installed.items():
        binding = json.loads((package / "runtime.json").read_text())
        assert binding == {"software_release": software_release(), "python": str(Path(sys.executable).absolute())}
        validate_package(package, name)
    assert (installed["design-graph"] / "references/operation.md").is_file()
    assert (installed["design-graph"] / "references/workspace-setup.md").is_file()
    assert install(str(root)) == installed
    assert other.read_text() == "Unrelated installed skill"

    result = subprocess.run(
        [binding["python"], "-m", "continuous_assurance", "resources",
         "--expected-release", binding["software_release"]],
        cwd=tmp_path, capture_output=True, text=True, timeout=30,
    )
    assert result.returncode == 0, result.stderr
    assert Path(result.stdout.strip()) == runtime_root()


def test_plugin_is_portable_and_supports_both_hosts(tmp_path):
    plugin = export_plugin(tmp_path / "plugin")
    skill = plugin / "skills/design-graph"
    assert {p.name for p in (plugin / "skills").iterdir()} == set(SKILLS)
    for name in SKILLS:
        package = plugin / "skills" / name
        validate_package(package, name)
        assert json.loads((package / "runtime.json").read_text()) == {"software_release": software_release()}
    assert (skill / "references/operation.md").is_file()
    portable = json.loads((plugin / "plugin.json").read_text())
    claude = json.loads((plugin / ".claude-plugin/plugin.json").read_text())
    assert portable.pop("$schema") == "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json"
    assert portable.pop("extensions") == {"com.openai": {"requires_local_executor": True}}
    assert portable == {key: claude[key] for key in portable}
    from continuous_assurance.skill_distribution import check_plugin_registration
    assert check_plugin_registration(plugin)["server"] == "continuous-assurance"
    codex = json.loads((plugin / ".codex-plugin/plugin.json").read_text())
    assert codex["mcpServers"] == "./.mcp.json"
    assert "maintain" in portable["description"]
    assert claude["version"] == software_release()
    registrations = json.loads((plugin / ".mcp.json").read_text())["mcpServers"]
    assert portable["name"] == claude["name"] == codex["name"] == "continuous-assurance-mcp"
    assert codex["interface"]["displayName"] == claude["displayName"] == "Continuous Assurance MCP"
    assert (plugin / "LICENSE").read_bytes() == (runtime_root() / "LICENSE").read_bytes()
    assert registrations["continuous-assurance"]["type"] == "stdio"
    for name in ("explore-design", "design-proposal"):
        package = plugin / "skills" / name
        source = runtime_root() / "plugins/continuous-assurance-mcp/skills" / name
        for relative in ("agents/openai.yaml", "references/using-source-evidence.md"):
            assert (package / relative).read_bytes() == (source / relative).read_bytes()


@pytest.mark.parametrize("destination", ["occupied", "relative", "source"])
def test_export_rejects_unsafe_destination(tmp_path, destination):
    sentinel = tmp_path / "occupied/preserve"
    sentinel.parent.mkdir()
    sentinel.write_text("Keep")
    selected = {"occupied": sentinel.parent,
                "relative": Path("relative-plugin"),
                "source": runtime_root() / "plugins/continuous-assurance-mcp/skills/design-graph/export"}[destination]
    with pytest.raises((SkillPackageError, FileExistsError)):
        export_plugin(selected)
    assert sentinel.read_text() == "Keep"
    assert not (runtime_root() / "plugins/continuous-assurance-mcp/skills/design-graph/export").exists()


@pytest.mark.parametrize("linked_member", [".", "references/using-source-evidence.md"])
def test_plugin_export_rejects_links_in_standalone_sources(tmp_path, monkeypatch, linked_member):
    from continuous_assurance import skill_distribution

    resources = tmp_path / "resources"
    packages = resources / "plugins/continuous-assurance-mcp/skills"
    shutil.copytree(runtime_root() / "plugins/continuous-assurance-mcp/skills", packages)
    path = packages / "design-proposal" / linked_member
    original = path.rename(tmp_path / "original")
    path.symlink_to(original, target_is_directory=original.is_dir())
    monkeypatch.setattr(skill_distribution, "runtime_root", lambda: resources)

    output = tmp_path / "plugin"
    with pytest.raises(SkillPackageError, match="skill.package:"):
        export_plugin(output)
    assert not output.exists()


def test_cli_exports_one_public_plugin(tmp_path):
    output = tmp_path / "plugin"
    assert main(["skills", "export-plugin", "--output", str(output)]) == 0
    assert {p.name for p in (output / "skills").iterdir()} == set(SKILLS)
    assert (output / "README.md").is_file()


def test_public_bundle_preserves_all_installed_skills_when_one_is_unowned(tmp_path):
    root = tmp_path / "skills"
    installed = install(str(root))
    (installed["trace-modeling"] / OWNER).unlink()
    (installed["design-graph"] / "keep").write_text("Existing modeler")
    before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
    with pytest.raises(SkillPackageError, match="skill.ownership"):
        install(str(root))
    assert {p: p.read_bytes() for p in root.rglob("*") if p.is_file()} == before


def test_foreign_legacy_skill_is_preserved(tmp_path):
    root = tmp_path / "skills"
    other = root / "system-model-operation/SKILL.md"
    other.parent.mkdir(parents=True)
    other.write_text("Independent installation")
    install(str(root))
    assert other.read_text() == "Independent installation"


def test_install_cannot_target_the_live_source():
    with pytest.raises(SkillPackageError, match="skill.destination"):
        install(str(runtime_root() / "plugins/continuous-assurance-mcp/skills"))


def test_cli_rejects_editable_skill_sources_and_mismatched_release(tmp_path, monkeypatch, capsys):
    from continuous_assurance import assistant_setup
    from continuous_assurance._tools.runtime_checks import InstallationError

    def editable():
        raise InstallationError("Install a wheel first.")

    monkeypatch.setattr(assistant_setup, "selected_wheel", editable)
    monkeypatch.setenv("CODEX_HOME", str(tmp_path))
    assert main(["setup", "--assistant", "codex"]) == 2
    assert "wheel" in capsys.readouterr().err
    assert not (tmp_path / "skills").exists()
    assert main(["resources", "--expected-release", "unavailable-release"]) == 2
    output = capsys.readouterr()
    assert not output.out and "skill.runtime:" in output.err


def test_cli_reports_unavailable_resources_without_falling_back(monkeypatch, capsys):
    from continuous_assurance import cli
    from continuous_assurance.repository_files import ToolingConfigurationError

    def unavailable():
        raise ToolingConfigurationError("Runtime resources are unavailable")

    monkeypatch.setattr(cli, "runtime_root", unavailable)
    assert main(["resources"]) == 2
    output = capsys.readouterr()
    assert not output.out and output.err.strip() == "Runtime resources are unavailable"


@pytest.mark.parametrize("git_fault", [None, "missing", "unsupported"])
@pytest.mark.parametrize("output_format", ["text", "json"])
def test_doctor_keeps_independent_failures_and_skips_unavailable_wheel_checks(monkeypatch, capsys, git_fault, output_format):
    from continuous_assurance._tools import runtime_checks
    from continuous_assurance.repository_git import OfflineGitError

    def unavailable(*args, **kwargs):
        raise runtime_checks.InstallationError("unavailable in this environment")

    monkeypatch.setattr(runtime_checks, "selected_wheel", unavailable)
    monkeypatch.setattr(runtime_checks, "check_dependencies", unavailable)
    monkeypatch.setattr(runtime_checks, "check_opa", lambda: "/opa")
    def git_check(**kwargs):
        if git_fault == "missing":
            raise FileNotFoundError("Git is required")
        if git_fault == "unsupported":
            raise OfflineGitError("Install Git with local-only object reads")
        return "/git"

    monkeypatch.setattr("continuous_assurance.cli.doctor.offline_git_executable", git_check)
    assert main(["modeler", "doctor", "--assistant", "codex", "--format", output_format]) == 2
    captured = capsys.readouterr()
    assert not captured.err
    if output_format == "text":
        assert "dependencies: unavailable" in captured.out and "wheel: unavailable" in captured.out
        if git_fault:
            assert "git: " in captured.out
            assert ("Git is required" if git_fault == "missing" else "local-only object reads") in captured.out
        return
    report = json.loads(captured.out)
    assert not captured.err and report["outcome"] == "blocked"
    assert {c["name"]: c["outcome"] for c in report["checks"]} == {
        "dependencies": "fail", "opa": "pass", "git": "fail" if git_fault else "pass", "wheel": "fail"}
    assert validate_payload_uri(runtime_root(), schema_id("modeler-doctor", package="cli"), report) == []


@pytest.mark.parametrize("fault", ["none", "absent", "version", "rego"])
def test_doctor_checks_the_editable_development_evaluator(tmp_path, monkeypatch, capsys, fault):
    from continuous_assurance._tools import runtime_checks

    details = runtime_checks.runtime_details()
    assert details["editable"] and not details["ships_opa"]
    version = json.loads((runtime_root() / "distribution/opa/release.json").read_text())["version"]
    executable = tmp_path / "development-opa"
    if fault != "absent":
        reported = "0.0.0" if fault == "version" else version
        rego = "v0" if fault == "rego" else "v1"
        executable.write_text(f"#!/bin/sh\nprintf '%s\\n' 'Version: {reported}' 'Rego Version: {rego}'\n")
        executable.chmod(0o755)
    monkeypatch.setenv("OPA", str(executable))

    assert main(["modeler", "doctor", "--format", "json"]) == 2
    output = capsys.readouterr()
    report = json.loads(output.out)
    assert not output.err and report["outcome"] == "blocked"
    checks = {check["name"]: check for check in report["checks"]}
    assert checks["wheel"]["outcome"] == "fail"
    assert "editable or mixed installations" in checks["wheel"]["detail"]
    if fault == "none":
        assert checks["opa"]["outcome"] == "pass"
        assert report["opa"] == str(executable)
    else:
        assert checks["opa"]["outcome"] == "fail"
        remedy = "Run .codex/setup.sh or set OPA" if fault == "absent" else f"Expected OPA {version} with Rego v1"
        assert remedy in checks["opa"]["detail"]
        assert "Reinstall the platform wheel" not in checks["opa"]["detail"]
        assert "opa" not in report
    assert validate_payload_uri(runtime_root(), schema_id("modeler-doctor", package="cli"), report) == []


def test_doctor_reports_unavailable_modeler_without_workspace_writes(monkeypatch, tmp_path, capsys):
    from continuous_assurance._tools import runtime_checks

    monkeypatch.setattr(runtime_checks, "selected_wheel",
                        lambda: {"resources": str(runtime_root()), "release": "test"})
    monkeypatch.setattr(runtime_checks, "check_dependencies", lambda python: None)
    monkeypatch.setattr(runtime_checks, "check_opa", lambda: "/opa")
    assert main(["modeler", "doctor", "--modeler-root", str(tmp_path), "--format", "json"]) == 2
    report = json.loads(capsys.readouterr().out)
    failed, = [c for c in report["checks"] if c["outcome"] == "fail"]
    assert failed["name"] == "modeler" and "modeler.yaml" in failed["detail"]
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize('output_format', ['json', 'text'])
def test_doctor_identifies_the_root_of_the_checked_bundle(tmp_path, monkeypatch, capsys, output_format):
    from continuous_assurance._tools import runtime_checks

    root = tmp_path / 'skills'
    install(str(root))
    wheel = runtime_checks.runtime_details()
    monkeypatch.setattr(runtime_checks, 'selected_wheel', lambda: wheel)
    monkeypatch.setattr(runtime_checks, 'check_dependencies', lambda python: None)
    monkeypatch.setattr(runtime_checks, 'check_opa', lambda: '/opa')
    assert main(['modeler', 'doctor', '--install-root', str(root), '--format', output_format, '--verbose']) == 0
    output = capsys.readouterr()
    assert not output.err
    if output_format == 'json':
        report = json.loads(output.out)
        assert report['skill_directory'] == str(root)
        assert validate_payload_uri(runtime_root(), schema_id('modeler-doctor', package='cli'), report) == []
    else:
        assert f'Skills: {root}\n' in output.out
    # A later bundle member still gates the entire skill check.
    (root / 'explore-design/runtime.json').unlink()
    assert main(['modeler', 'doctor', '--install-root', str(root), '--format', output_format]) == 2
    output = capsys.readouterr().out
    if output_format == 'json':
        failed = json.loads(output)
        assert 'skill_directory' not in failed
        assert any(check['name'] == 'skill' and check['outcome'] == 'fail' for check in failed['checks'])
        assert validate_payload_uri(runtime_root(), schema_id('modeler-doctor', package='cli'), failed) == []
        command = failed['repair']
        failed['repair'] = ''
        assert validate_payload_uri(runtime_root(), schema_id('modeler-doctor', package='cli'), failed)
    else:
        command = output.split('run:\n  ', 1)[1].strip()
    assert shlex.split(command) == [sys.executable, '-I', '-m', 'continuous_assurance', 'setup', '--refresh']


def test_retired_partial_install_command_is_not_an_alias(capsys):
    with pytest.raises(SystemExit) as error:
        main(["skills", "install"])
    assert error.value.code == 2
    assert "Unknown command: install" in capsys.readouterr().err


def test_portable_registration_rejects_another_release_before_protocol_start(capsys):
    assert main(["mcp", "serve", "--expected-release", "another-release"]) == 2
    assert "mcp.release-mismatch" in capsys.readouterr().err
