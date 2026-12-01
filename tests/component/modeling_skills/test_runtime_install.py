"""Component tests for runtime destination selection and installation prerequisites.

Temporary files and substituted probes exercise destination preservation,
artifact identity and runtime diagnostics. A dependency-free subprocess checks
bootstrap startup; the Make journey owns real installation and wheel execution.
"""

import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
from zipfile import ZIP_DEFLATED, ZipFile

import pytest

from continuous_assurance._tools import runtime_checks
from tools import runtime_install as operator


def test_checkout_bootstrap_starts_without_the_installed_package():
    result = subprocess.run(
        [sys.executable, "-S", "-m", "tools.runtime_install", "--help"],
        cwd=Path(__file__).resolve().parents[3], capture_output=True, text=True, timeout=30,
    )
    assert result.returncode == 0, result.stderr
    assert "runtime-install-local" in result.stdout


@pytest.mark.parametrize("operation", ["runtime-install", "runtime-install-local"])
def test_install_defaults_to_personal_virtualenv(tmp_path, monkeypatch, operation):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("CA_RUNTIME", raising=False)
    monkeypatch.setenv("CODEX_SKILLS_INSTALL_ROOT", str(tmp_path / "skills"))
    monkeypatch.setenv("WHEEL", str(tmp_path / "release.whl"))
    destinations = []

    def record_install(wheel, runtime, root, output):
        destinations.append(runtime)

    monkeypatch.setattr(operator, "install_runtime", record_install)
    assert operator.main([operation]) == 0
    assert destinations == [tmp_path / ".virtualenvs" / "continuous-assurance"]


def test_doctor_uses_only_an_installed_uv_for_an_incomplete_environment(tmp_path, monkeypatch):
    project, tools = tmp_path / "modeled project", tmp_path / "installed tools"
    project.mkdir()
    tools.mkdir()
    monkeypatch.chdir(project)
    name = "uv.exe" if os.name == "nt" else "uv"
    for path in (project / name, tools / name):
        path.touch()
        path.chmod(0o755)
    commands = []
    monkeypatch.setattr(runtime_checks, "run", lambda args: commands.append(args) or "False")
    monkeypatch.setenv("PATH", os.pathsep.join((".", str(project), str(tools))))
    runtime_checks.check_dependencies(sys.executable)
    assert commands[-1] == [str(tools / name), "--offline", "--no-cache", "pip", "check", "--python", sys.executable]
    monkeypatch.setenv("PATH", str(project))
    with pytest.raises(runtime_checks.InstallationError, match="installed uv"):
        runtime_checks.check_dependencies(sys.executable)


@pytest.mark.parametrize("location", ["root", "home"])
def test_doctor_explains_excluded_uv_and_recovers_from_an_empty_directory(tmp_path, monkeypatch, location):
    home = tmp_path / "home"
    tools = home / "installed tools"
    tools.mkdir(parents=True)
    executable = tools / ("uv.exe" if os.name == "nt" else "uv")
    executable.touch()
    executable.chmod(0o755)
    monkeypatch.setenv("PATH", str(tools))
    monkeypatch.chdir(Path(tmp_path.anchor) if location == "root" else home)
    commands = []
    monkeypatch.setattr(runtime_checks, "run", lambda args: commands.append(args) or "False")
    with pytest.raises(runtime_checks.InstallationError, match="installed uv on PATH is inside") as caught:
        runtime_checks.check_dependencies(sys.executable)
    assert "Run from an empty directory" in str(caught.value)
    assert len(commands) == 1 and commands[0][0] == sys.executable
    retry = tmp_path / "retry"
    retry.mkdir()
    monkeypatch.chdir(retry)
    runtime_checks.check_dependencies(sys.executable)
    assert commands[-1][0] == str(executable)


def test_dependency_inspection_aggregates_active_requirements(monkeypatch):
    requirements = ['present>=2', 'missing>=1', 'too-old>=2',
                    'optional; extra == "optional"', 'foreign; python_version < "3"']
    monkeypatch.setattr(runtime_checks.metadata, 'distributions', lambda: [
        SimpleNamespace(metadata={'Name': 'parent'}, requires=requirements),
        SimpleNamespace(metadata={'Name': 'present'}, requires=['transitive>=1']),
    ])
    versions = {'present': '2', 'too-old': '1'}
    def version(name):
        if name not in versions:
            raise runtime_checks.metadata.PackageNotFoundError(name)
        return versions[name]
    monkeypatch.setattr(runtime_checks.metadata, 'version', version)
    with pytest.raises(runtime_checks.InstallationError) as caught:
        runtime_checks.inspect_dependencies()
    assert str(caught.value).splitlines() == [
        'Unsatisfied dependencies:', 'parent requires missing>=1; not installed',
        'parent requires too-old>=2; installed 1', 'present requires transitive>=1; not installed',
    ]
    versions.update({'missing': '1', 'too-old': '2', 'transitive': '1'})
    runtime_checks.inspect_dependencies()


@pytest.mark.parametrize('host', ['codex', 'claude'])
def test_host_roots_share_configuration_and_codex_override(tmp_path, monkeypatch, host):
    monkeypatch.setenv('CODEX_HOME', str(tmp_path / 'codex'))
    monkeypatch.setenv('CLAUDE_CONFIG_DIR', str(tmp_path / 'claude'))
    monkeypatch.delenv('CODEX_SKILLS_INSTALL_ROOT', raising=False)
    assert runtime_checks.host_skill_root(host) == tmp_path / host / 'skills'
    override = tmp_path / 'project/.agents/skills'
    monkeypatch.setenv('CODEX_SKILLS_INSTALL_ROOT', str(override))
    expected = override if host == 'codex' else tmp_path / 'claude/skills'
    assert runtime_checks.host_skill_root(host) == expected
    assert operator.skill_root() == override
    with pytest.raises(runtime_checks.InstallationError, match='Unknown skill host'):
        runtime_checks.host_skill_root('unsupported')


@pytest.mark.parametrize('case', ['alias', 'other-environment', 'different-file', 'missing',
                                  'relative', 'os-metadata', 'linked-metadata'])
def test_skill_binding_accepts_only_same_environment_aliases_and_inert_metadata(tmp_path, case):
    member = 'design-graph'
    source = tmp_path / 'resources/distribution/skills' / member
    target = tmp_path / 'skills' / member
    for directory in (source, target):
        directory.mkdir(parents=True)
        (directory / 'SKILL.md').write_text('instructions')
    python = tmp_path / 'runtime/bin/python'
    python.parent.mkdir(parents=True)
    python.write_text('interpreter')
    alias = python.with_name('python3.14')
    alias.symlink_to(python)
    if case == 'other-environment':
        alias = tmp_path / 'other/bin/python'
        alias.parent.mkdir(parents=True)
        alias.symlink_to(python)
    elif case == 'different-file':
        alias.unlink()
        alias.write_text('different interpreter')
    elif case == 'missing':
        alias.unlink()
    elif case == 'relative':
        alias = Path('runtime/bin/python')
    elif case in {'os-metadata', 'linked-metadata'}:
        (target / 'nested').mkdir()
        metadata = target / 'nested/.DS_Store'
        if case == 'linked-metadata':
            metadata.symlink_to(python)
        else:
            metadata.write_bytes(b'Finder metadata')
    (target / 'runtime.json').write_text(json.dumps({'software_release': '1', 'python': str(alias)}))
    data = {'python': str(python), 'release': '1', 'resources': str(tmp_path / 'resources'),
            'skills': [member], 'skill_resource_path': 'distribution/skills', 'owner_marker': '.owner'}
    if case in {'alias', 'os-metadata'}:
        runtime_checks.check_bindings(target.parent, data)
    else:
        diagnostic = 'Unexpected skill member' if case == 'linked-metadata' else 'does not match this runtime'
        with pytest.raises(runtime_checks.InstallationError, match=diagnostic):
            runtime_checks.check_bindings(target.parent, data)


def test_runtime_probe_selects_the_wheels_bound_bundle():
    from continuous_assurance._tools import skill_packages

    details = runtime_checks.runtime_details()
    assert details['skills'] == list(skill_packages.SKILLS)
    assert details['skill_resource_path'] == 'plugins/continuous-assurance-mcp/skills'


@pytest.mark.parametrize("filename", ["opa", "opa.exe"])
def test_runtime_probe_recognizes_recorded_binary_without_reading_it(monkeypatch, filename):
    distribution = runtime_checks.metadata.distribution("continuous-assurance")
    read_text = distribution.read_text
    monkeypatch.setattr(distribution, "read_text", lambda name: (
        f"continuous_assurance/_bin/{filename},,\n" if name == "RECORD" else read_text(name)))
    monkeypatch.setattr(runtime_checks.metadata, "distribution", lambda name: distribution)
    assert runtime_checks.runtime_details()["ships_opa"]


@pytest.mark.parametrize("contents", ["{", "null", '{"dir_info": null}'])
def test_unreadable_installation_metadata_has_a_wheel_remedy(monkeypatch, contents):
    distribution = runtime_checks.metadata.distribution("continuous-assurance")
    monkeypatch.setattr(distribution, "read_text", lambda name: contents)
    monkeypatch.setattr(runtime_checks.metadata, "distribution", lambda name: distribution)
    with pytest.raises(runtime_checks.InstallationError, match="direct_url.json. Reinstall the wheel"):
        runtime_checks.runtime_details()


@pytest.mark.parametrize('fault,diagnostic', [
    ('unspecified', 'Set WHEEL'), ('absent', 'Supply one existing'),
    ('broken', 'Cannot read wheel'), ('damaged-deflate', 'Cannot read wheel'),
    ('empty', 'Expected one distribution'),
    ('other', 'not a versioned continuous-assurance'),
])
def test_rejected_wheel_leaves_runtime_absent(tmp_path, monkeypatch, capsys, fault, diagnostic):
    runtime = tmp_path / 'runtime'
    wheel = tmp_path / 'input.whl'
    monkeypatch.setenv('CA_RUNTIME', str(runtime))
    monkeypatch.setenv('CODEX_SKILLS_INSTALL_ROOT', str(tmp_path / 'skills'))
    monkeypatch.setenv('WHEEL', '' if fault == 'unspecified' else str(wheel))
    if fault == 'broken':
        wheel.write_text('broken archive')
    elif fault == 'damaged-deflate':
        member = 'continuous_assurance-1.dist-info/METADATA'
        with ZipFile(wheel, 'w', compression=ZIP_DEFLATED) as archive:
            archive.writestr(member, 'Name: continuous-assurance\nVersion: 1\n')
        raw = bytearray(wheel.read_bytes())
        raw[30 + len(member)] |= 0b110  # Invalid block type after the ZIP local header and name.
        wheel.write_bytes(raw)
    elif fault in {'empty', 'other'}:
        with ZipFile(wheel, 'w') as archive:
            if fault == 'other':
                archive.writestr('other-1.dist-info/METADATA', 'Name: other\nVersion: 1\n')
    assert operator.main(['runtime-install']) == 2
    assert diagnostic in capsys.readouterr().err
    assert not runtime.exists()


@pytest.mark.parametrize("member", ["continuous_assurance/_bin/opa", "continuous_assurance/_bin/opa.exe",
                                    "continuous_assurance_resources/distribution/opa/release.json"])
def test_partial_opa_package_rejected_before_install(tmp_path, member):
    wheel = tmp_path / "partial.whl"
    with ZipFile(wheel, "w") as archive:
        archive.writestr("continuous_assurance-1.dist-info/METADATA", "Name: continuous-assurance\nVersion: 1\n")
        archive.writestr(member, b"partial")
    with pytest.raises(operator.InstallationError, match="both the OPA executable and its release manifest"):
        operator.inspect_wheel(wheel)


@pytest.mark.parametrize('bundled,existing', [(False, False), (True, True)])
def test_unsupported_wheel_layout_preserves_runtime_and_skills(tmp_path, monkeypatch, bundled, existing):
    wheel = tmp_path / 'previous-layout.whl'
    with ZipFile(wheel, 'w') as archive:
        archive.writestr('continuous_assurance-1.dist-info/METADATA', 'Name: continuous-assurance\nVersion: 1\n')
        archive.writestr('tools/runtime_checks.py', '# Previous helper namespace\n')
        if bundled:
            archive.writestr('continuous_assurance/_bin/opa', b'old executable')
            archive.writestr('continuous_assurance_resources/distribution/opa/release.json', '{}')
    runtime, skills = tmp_path / 'runtime', tmp_path / 'skills'
    skills.mkdir()
    (skills / 'keep').write_text('existing skill')
    if existing:
        runtime.mkdir()
        (runtime / 'keep').write_text('existing runtime')
    operations = []
    monkeypatch.setattr(operator, 'check_opa', lambda data: 'available evaluator')
    monkeypatch.setattr(operator, 'check_environment', lambda path: operations.append('environment inspection'))
    monkeypatch.setattr(operator, 'run', lambda args: '[]')
    monkeypatch.setattr(operator, 'check_wheel_compatibility', lambda *args: operations.append('compatibility'))
    monkeypatch.setattr(operator, 'ensure_environment', lambda path: operations.append('environment creation'))
    monkeypatch.setattr(operator, 'install_wheel', lambda *args: operations.append('installation'))
    def unsupported_probe(*args):
        raise operator.InstallationError('Cannot import the current runtime helper namespace')
    monkeypatch.setattr(operator, 'inspect_runtime', unsupported_probe)
    with pytest.raises(operator.InstallationError, match='unsupported runtime helper layout'):
        operator.install_runtime(wheel, runtime, skills, tmp_path / 'dist')
    assert operations == []
    assert runtime.exists() == existing
    if existing:
        assert (runtime / 'keep').read_text() == 'existing runtime'
    assert (skills / 'keep').read_text() == 'existing skill'


@pytest.mark.parametrize('fault', ['occupied', 'broken-python', 'base-interpreter'])
def test_occupied_destination_is_never_recreated(tmp_path, fault):
    keep = tmp_path / 'keep'
    keep.write_text('preserve')
    if fault != 'occupied':
        (tmp_path / 'pyvenv.cfg').touch()
        (tmp_path / 'bin').mkdir()
        target = tmp_path / 'bin/python'
        if fault == 'broken-python':
            target.symlink_to(tmp_path / 'missing')
        else:
            target.write_text('#!/bin/sh\necho \'["/base","/base",[3,11]]\'\n')
            target.chmod(0o755)
    with pytest.raises(operator.InstallationError, match='virtual environment'):
        operator.ensure_environment(tmp_path)
    assert keep.read_text() == 'preserve'


@pytest.mark.parametrize('fault', ['bad-name', 'link', 'parent'])
def test_invalid_skill_root_refused_before_install(tmp_path, monkeypatch, fault):
    root = tmp_path / 'skills'
    if fault == 'link':
        root.symlink_to(tmp_path / 'absent')
    if fault == 'parent':
        root = tmp_path / 'child/../skills'
    monkeypatch.setenv('CODEX_SKILLS_INSTALL_ROOT', str(tmp_path if fault == 'bad-name' else root))
    with pytest.raises(operator.InstallationError, match='skill destination'):
        operator.skill_root()


@pytest.mark.parametrize('fault,diagnostic', [('edited', 'wheel inside the selected Python environment'),
                                              ('external', 'wheel inside the selected Python environment'),
                                              ('release', 'Expected wheel release')])
def test_runtime_requires_the_selected_wheel(tmp_path, monkeypatch, fault, diagnostic):
    data = {'release': '1', 'editable': fault == 'edited', 'distribution': str(tmp_path),
            'resources': str(tmp_path.parent if fault == 'external' else tmp_path / 'continuous_assurance_resources'),
            'modules': [str(tmp_path / 'module.py')]}
    monkeypatch.setattr(runtime_checks, 'run', lambda command: json.dumps(data))
    with pytest.raises(runtime_checks.InstallationError, match=diagnostic):
        runtime_checks.inspect_wheel(
            sys.executable, runtime=tmp_path, expected_release='2' if fault == 'release' else '1',
        )


@pytest.mark.parametrize('fault,diagnostic', [('binding', 'Cannot read'), ('absent', 'Missing'), ('stale', 'differs from the wheel'),
                                                ('extra', 'Unexpected skill member'), ('linked', 'regular skill and binding')])
def test_skill_check_diagnoses_damaged_installations(tmp_path, fault, diagnostic):
    # A wheel from another revision can declare a different bundle member.
    member = 'additional-modeling-skill'
    source = tmp_path / 'resources/distribution/skills' / member
    target = tmp_path / 'skills' / member
    source.mkdir(parents=True)
    target.mkdir(parents=True)
    if fault != 'binding':
        (target / 'runtime.json').write_text(json.dumps({'software_release': '1', 'python': str(tmp_path / 'bin/python')}))
    if fault == 'stale':
        (source / 'SKILL.md').write_text('current instructions')
        (target / 'SKILL.md').write_text('previous instructions')
    if fault in {"extra", "linked"}:
        (source / 'SKILL.md').write_text("current")
        (target / 'SKILL.md').write_text("current")
        if fault == "extra":
            (target / "unexpected.md").write_text("new instructions")
        else:
            declaration = target / "runtime.json"
            declaration.rename(tmp_path / "binding")
            declaration.symlink_to(tmp_path / "binding")
    with pytest.raises(runtime_checks.InstallationError, match=diagnostic):
        runtime_checks.check_bindings(target.parent, {
            'python': str(tmp_path / 'bin/python'),
            'resources': str(tmp_path / 'resources'), 'skill_resource_path': 'distribution/skills',
            'release': '1', 'skills': [member], 'owner_marker': '.continuous-assurance-install-owner'})


def test_local_install_preserves_wheel_on_failed_preflight(tmp_path, monkeypatch, capsys):
    prior = tmp_path / 'previous.whl'
    prior.write_bytes(b'previous build')
    monkeypatch.setenv('CA_RUNTIME', str(tmp_path))
    monkeypatch.setenv('CODEX_SKILLS_INSTALL_ROOT', str(tmp_path / 'skills'))
    monkeypatch.setenv('WHEEL_DIR', str(tmp_path))
    monkeypatch.setattr(operator, 'build_wheel', lambda output: pytest.fail('started build'))
    assert operator.main(['runtime-install-local']) == 2
    assert 'Not a usable virtual environment' in capsys.readouterr().err
    assert prior.read_bytes() == b'previous build'


@pytest.mark.parametrize('version', [None, 'Version: other\nRego Version: v1',
                                     'Version: example\nRego Version: v0'])
def test_opa_must_supply_pinned_version_and_rego(tmp_path, monkeypatch, version):
    manifest = tmp_path / 'distribution/opa/release.json'
    manifest.parent.mkdir(parents=True)
    manifest.write_text(json.dumps({'version': 'example'}))
    if version is not None:
        path = tmp_path / 'opa'
        path.write_text(f'#!/bin/sh\necho "{version}"\n')
        path.chmod(0o755)
    with pytest.raises(operator.InstallationError, match='OPA example'):
        operator.check_opa({'ships_opa': True, 'resources': str(tmp_path), 'opa': str(tmp_path / 'opa')})


def test_current_wheel_requires_its_bundled_evaluator(tmp_path):
    wheel = tmp_path / 'current.whl'
    with ZipFile(wheel, 'w') as archive:
        archive.writestr('continuous_assurance-1.dist-info/METADATA', 'Name: continuous-assurance\nVersion: 1\n')
        archive.writestr('continuous_assurance/_tools/runtime_checks.py', '# Current helper namespace\n')
    with pytest.raises(operator.InstallationError, match='requires its bundled OPA'):
        operator.inspect_wheel(wheel)
    with pytest.raises(operator.InstallationError, match='Reinstall the platform wheel'):
        operator.check_opa({'ships_opa': False})
    with ZipFile(wheel, 'a') as archive:
        archive.writestr('continuous_assurance/_bin/opa', b'executable')
        archive.writestr('continuous_assurance_resources/distribution/opa/release.json', '{}')
    assert operator.inspect_wheel(wheel) == ('1', True)


@pytest.mark.parametrize("editable", [False, True])
def test_missing_opa_explains_installation_specific_repair(tmp_path, editable):
    manifest = tmp_path / "distribution/opa/release.json"
    manifest.parent.mkdir(parents=True)
    manifest.write_text(json.dumps({"version": "example"}))
    remedy = "Run .codex/setup.sh or set OPA" if editable else "Reinstall the platform wheel"
    with pytest.raises(operator.InstallationError, match=remedy):
        operator.check_opa({"ships_opa": not editable, "editable": editable,
                            "opa": str(tmp_path / "absent"), "resources": str(tmp_path)})


@pytest.mark.parametrize("manifest", [None, "{", "{}"])
def test_unreadable_bundled_release_is_reported(tmp_path, manifest):
    release = tmp_path / "distribution/opa/release.json"
    if manifest is not None:
        release.parent.mkdir(parents=True)
        release.write_text(manifest)
    with pytest.raises(operator.InstallationError, match="Cannot read the OPA version"):
        operator.check_opa({"ships_opa": True, "resources": str(tmp_path),
                            "opa": str(tmp_path / "continuous_assurance/_bin/opa")})
