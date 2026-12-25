"""Exercise the installed ca CLI and checkout bootstrap with real wheels, uv and OPA.

The end-to-end journey builds two releases in a disposable source tree, reuses
the repository's locked dependencies offline, and exercises installed model
validation without a host OPA and stdio MCP without an installation extra.
A benign untracked draft stays out of local source archives and installed wheels.
The journey checks the packaged operating guides and portable plugin instructions
with disposable assistant profiles and runtime environments.
"""

import json
import os
import platform
from pathlib import Path
import shutil
import subprocess
import tarfile
import sys
import tomllib
from zipfile import ZipFile

from packaging.version import Version

from continuous_assurance.contract_validation.schemas import validate_payload_uri
from tools.schema_uris import schema_id
from tools import runtime_install as operator
from continuous_assurance._tools.skill_packages import SKILLS
from tests import native_plugin_test_support as native


def exercise_installed_mcp(python, source, registration):
    """Connect to the ordinary installation through the actual stdio protocol."""
    source.mkdir(parents=True, exist_ok=True)
    script = """
import asyncio, json, sys
from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

async def exercise():
    launcher = json.loads(sys.argv[2])
    parameters = StdioServerParameters(command=launcher['command'], args=launcher['args'],
        env={"HOME": sys.argv[1], "USERPROFILE": sys.argv[1]})
    async with stdio_client(parameters) as streams:
        async with ClientSession(*streams, read_timeout_seconds=30) as client:
            initialized = await client.initialize()
            assert initialized.server_info.name == 'corpus-mcp'
            result = await client.call_tool('open_workspace', {'source_root': sys.argv[1]})
            assert result.is_error
            assert result.structured_content['error']['code'] == 'scope-unavailable'
            assert 'corpus.workspace-unassociated' in result.structured_content['error']['message']

asyncio.run(exercise())
"""
    subprocess.run([python, '-I', '-c', script, str(source), json.dumps(registration)], check=True,
                   cwd=source, timeout=60)


def exercise_documented_launchers(python, resources, cwd):
    """Run the module launch forms from the wheel's guides in a competing source checkout."""
    shadow = cwd / 'tools'
    shadow.mkdir(parents=True)
    (shadow / '__init__.py').write_text('raise AssertionError("imported tools from modeled source")')
    docs = resources / 'docs'
    operating_guides = list(docs.rglob('*.md'))
    assert {guide.relative_to(docs).as_posix() for guide in operating_guides} == {
        'user/install-toolkit-on-macos-and-linux.md', 'user/install-toolkit-on-windows.md',
        'user/build-and-maintain-a-design-graph.md', 'user/manage-system-model-workspaces.md',
        'user/validate-a-system-model.md', 'maintainers/check-system-model-files.md',
        'api/validate-a-committed-system-model.md',
    }
    skill = resources / 'plugins/continuous-assurance-mcp/skills/design-graph'
    workspace_guide = 'apps/agent-tools/workspace-operations.md'
    assert (resources / workspace_guide).is_file()
    assert workspace_guide in (skill / 'references/workspace-setup.md').read_text(encoding='utf-8')
    guides = [*(resources / 'apps/agent-tools').glob('*.md'), *operating_guides, *skill.rglob('*.md')]
    commands = set()
    for guide in guides:
        for line in guide.read_text().splitlines():
            # Fenced command examples can be indented within Markdown lists.
            line = line.lstrip(' \t')
            if line.startswith('"$CA_PYTHON"') and ' -m ' in line:
                assert line.startswith('"$CA_PYTHON" -I -m continuous_assurance ')
                words = line.split()[4:]
                if words[0] == "modeler":
                    count = 2 if words[1] == "doctor" else 3
                    commands.add(tuple(words[:count]))
    assert {("modeler", "lifecycle", "begin"), ("modeler", "workspace", "prepare"),
            ("modeler", "inventory", "propose"), ("modeler", "construction", "guidance")} <= commands

    # Parse the wheel's own guides with the bound interpreter even when the
    # modeled checkout supplies a competing module on both import paths.
    script = """
import json, sys
from continuous_assurance.cli import main
for command in json.load(sys.stdin):
    try:
        main([*command, '--help'])
    except SystemExit as result:
        assert result.code == 0, command
    else:
        raise AssertionError(command)
"""
    subprocess.run([python, "-I", "-c", script], input=json.dumps(sorted(commands)), text=True,
                   check=True, cwd=cwd, stdout=subprocess.DEVNULL, env={**os.environ, 'PYTHONPATH': str(cwd)})


def test_in_place_wheel_upgrade_and_plugin_recovery(tmp_path, tmp_path_factory, monkeypatch):
    repo = operator.REPOSITORY
    source = tmp_path / 'checkout'
    source.mkdir()
    for name in ('Makefile', 'pyproject.toml', 'README.md', 'LICENSE', 'MANIFEST.in'):
        shutil.copy2(repo / name, source / name)
    for name in ('src', 'tools', 'apps', 'contracts', 'modelers', 'guidance', 'docs', 'product',
                 'distribution', 'plugins'):
        shutil.copytree(repo / name, source / name, symlinks=True,
                        ignore=shutil.ignore_patterns('__pycache__', '*.egg-info', 'tests'))

    subprocess.run(["git", "init", "--quiet"], cwd=source, check=True)
    subprocess.run(["git", "add", "--all"], cwd=source, check=True)
    draft = source / "guidance/local-draft.md"
    draft.write_text("Untracked packaging fixture")
    # Pass shell and Make metacharacters literally through both invocation modes.
    runtime = (tmp_path / "user's $runtime").resolve()
    profile = tmp_path / 'personal $root'
    bound = runtime / 'share/continuous-assurance/marketplace/plugins/continuous-assurance-mcp'
    hosts = tmp_path_factory.mktemp('host-binaries')
    native.install_host_commands(hosts)
    monkeypatch.setenv('PATH', os.pathsep.join([str(hosts), os.environ['PATH']]))
    monkeypatch.setenv('CODEX_HOME', str(profile))
    monkeypatch.setenv('CLAUDE_CONFIG_DIR', str(tmp_path / 'claude-profile'))
    monkeypatch.delenv('CA_ASSISTANT', raising=False)
    monkeypatch.delenv('CA_PROFILE_ROOT', raising=False)
    dist = tmp_path / 'wheel storage#hash'
    monkeypatch.setenv('UV_OFFLINE', 'true')
    monkeypatch.setenv('CA_PYTHON_VERSION', sys.executable)
    build = subprocess.run(["uv", "build", "--sdist", "--offline", "--out-dir", str(tmp_path / "archive")],
                   cwd=source, capture_output=True, text=True)
    assert build.returncode == 0, build.stderr
    archive, = (tmp_path / "archive").glob("*.tar.gz")
    with tarfile.open(archive) as packaged:
        assert not any(name.endswith("/guidance/local-draft.md") for name in packaged.getnames())
    operator.ensure_environment(runtime)
    subprocess.run([runtime / 'bin/python', '-I', '-m', 'pip', '--version'], check=True)
    # Sync only the locked dependencies from cache. Removing the seeded pip also
    # exercises installation and doctor in an existing runtime without pip.
    subprocess.run(['uv', 'sync', '--locked', '--no-install-project', '--no-default-groups'],
                   check=True, cwd=repo, env={**os.environ, 'UV_PROJECT_ENVIRONMENT': str(runtime)})
    monkeypatch.setenv('CA_RUNTIME', f'../{runtime.name}')
    neighbor = profile / 'skills/existing/SKILL.md'
    neighbor.parent.mkdir(parents=True)
    neighbor.write_text('unrelated skill')
    dist.mkdir()
    stale = dist / 'stale-input.whl'
    stale.write_text('Do not install this old artifact')

    def make(target, *args, ok=True):
        # Building and reinstalling a wheel now processes a native executable
        # as well as the modeler resources. Keep a separate bound for those steps.
        timeout = 360 if target in {'build-wheel', 'runtime-install-local', 'runtime-install'} else 120
        result = subprocess.run(['make', target, f'WHEEL_DIR={dist}', *args], cwd=source,
                                capture_output=True, text=True, timeout=timeout)
        assert (result.returncode == 0) == ok, result.stdout + result.stderr
        return result.stdout + result.stderr

    def ca(*args, ok=True, **env):
        result = subprocess.run([runtime / "bin/ca", *args], check=False, cwd=tmp_path,
                                text=True, capture_output=True, timeout=60, env={**os.environ, **env})
        assert (result.returncode == 0) == ok, (args, result.stdout, result.stderr)
        return result

    def doctor(*args, ok=True, **env):
        result = ca("modeler", "doctor", *args, "--format", "json", ok=ok, **env)
        assert result.returncode == (0 if ok else 2), result
        report = json.loads(result.stdout)
        assert validate_payload_uri(repo, schema_id("modeler-doctor", package="cli"), report) == []
        assert report["outcome"] == ("pass" if ok else "blocked")
        return report

    def assert_installed(release):
        report = doctor("--assistant", "codex")
        skills = Path(report["skill_directory"])
        assert skills.is_relative_to(profile / "plugins/cache")
        for name in SKILLS:
            binding = json.loads((skills / name / 'runtime.json').read_text())
            assert binding == {'software_release': release, 'python': str(runtime / 'bin/python')}
            assert (skills / name / 'SKILL.md').read_bytes() == (source / 'plugins/continuous-assurance-mcp/skills' / name / 'SKILL.md').read_bytes()
        assert report["software_release"] == release
        assert report["python"] == str(runtime / "bin/python")
        assert report["skill_directory"] == str(skills)
        resources = Path(report["resource_root"])
        assert not (resources / "guidance/local-draft.md").exists()
        assert resources.is_relative_to(runtime.resolve())
        assert neighbor.read_text() == 'unrelated skill'
        assert stale.exists()
        return resources

    project = source / 'pyproject.toml'
    declared_release = tomllib.loads(project.read_text())['project']['version']
    release = str(Version(declared_release))
    python = runtime / 'bin/python'
    subprocess.run(['uv', 'pip', 'install', '--python', python, '--no-deps', '-e', source], check=True)
    temporary_home = tmp_path / "editable-host"
    assert "wheel" in ca("setup", "--assistant", "codex", ok=False, CODEX_HOME=str(temporary_home)).stderr
    assert not temporary_home.exists()
    assert 'Editable Continuous Assurance' in make('runtime-install-local', ok=False)
    assert list(dist.iterdir()) == [stale]
    assert Path(subprocess.check_output([python, '-I', '-m', 'continuous_assurance', 'resources'], text=True).strip()) == source.resolve()
    subprocess.run(['uv', 'pip', 'uninstall', '--python', python, 'continuous-assurance'], check=True)
    make('runtime-install-local')
    resources = assert_installed(release)
    exercise_documented_launchers(python, resources, tmp_path / 'modeled source')
    assert ca("--version").stdout.strip() == release
    assert "--version" in ca("upgrade", "--help").stdout
    assert "--source-root" in ca("browse", "--help").stdout
    model_help = ca("validate-model", "--help").stdout
    assert "--source-root" in model_help
    assert "docs/user/validate-a-system-model.md" in model_help
    assert "docs/api/validate-a-committed-system-model.md" in ca("validate", "--help").stdout
    assert "docs/maintainers/check-system-model-files.md" in ca("check", "--help").stdout
    assert "--source-root" not in ca("mcp", "serve", "--help").stdout
    registration = json.loads((bound / '.mcp.json').read_text())['mcpServers']['continuous-assurance']
    assert registration['command'] == str(python)
    assert '--source-root' not in registration['args']
    exercise_installed_mcp(python, tmp_path / 'modeled source', registration)
    ca('setup', '--assistant', 'claude')
    doctor('--assistant', 'claude')
    # A desktop host needs neither pip in the runtime nor uv on its PATH.
    assert subprocess.check_output([python, '-I', '-c',
        "from importlib.util import find_spec; print(find_spec('pip'))"], text=True).strip() == 'None'
    # Doctor requires host Git outside the working directory and uses the wheel's OPA.
    minimal_path = tmp_path_factory.mktemp('desktop-path')
    git = shutil.which('git')
    assert git is not None
    (minimal_path / 'git').symlink_to(git)
    doctor('--plugin-root', bound, PATH=str(minimal_path), OPA=str(tmp_path / 'absent-opa'))
    skills = Path(doctor("--assistant", "codex")["skill_directory"])
    (skills / 'design-graph/.DS_Store').write_bytes(b'Finder metadata')
    another = tmp_path / "another Codex profile"
    installed = json.loads(ca("setup", "--assistant", "codex", "--profile-root", another, "--format", "json").stdout)
    assert Path(installed["installed_path"]).is_relative_to(another)
    assert doctor("--assistant", "codex", CODEX_HOME=str(another))["skill_directory"] == str(Path(installed["installed_path"]) / "skills")
    assert doctor("--assistant", "claude")["skill_directory"] == str(bound / "skills")
    plugin = tmp_path / "portable"
    ca("skills", "export-plugin", "--output", plugin)
    guide = resources / "docs/user/install-toolkit-on-macos-and-linux.md"
    assert (plugin / "README.md").read_bytes() == guide.read_bytes()
    plugin_report = doctor("--plugin-root", plugin)
    assert plugin_report["software_release"] == release
    assert plugin_report["skill_directory"] == str(plugin / "skills")
    sentinel = runtime / 'retained-across-updates'
    sentinel.touch()

    # uv's reinstall path must not admit a wheel for a different operating system.
    tag = 'manylinux_2_17_x86_64' if platform.system() == 'Darwin' else 'macosx_15_0_arm64'
    wrong = tmp_path / f'continuous_assurance-99-py3-none-{tag}.whl'
    with ZipFile(wrong, 'w') as archive:
        archive.writestr('continuous_assurance-99.dist-info/METADATA', 'Name: continuous-assurance\nVersion: 99\n')
        archive.writestr('continuous_assurance-99.dist-info/WHEEL', f'Wheel-Version: 1.0\nTag: py3-none-{tag}\n')
        archive.writestr('continuous_assurance/_tools/runtime_checks.py', '# Current helper layout; platform admission rejects this wheel.\n')
        archive.writestr('continuous_assurance/_bin/opa', b'wrong platform')
        archive.writestr('continuous_assurance_resources/distribution/opa/release.json', '{}')
    bindings = {name: (skills / name / 'runtime.json').read_bytes() for name in SKILLS}
    absent = tmp_path / 'rejected-runtime'
    for destination in (runtime, absent):
        failed = make('runtime-install', f'WHEEL={wrong}', f'CA_RUNTIME={destination}', ok=False)
        assert 'incompatible with the current platform' in failed
        assert not absent.exists()
        assert sentinel.is_file()
        assert all((skills / name / 'runtime.json').read_bytes() == binding for name, binding in bindings.items())
        assert subprocess.check_output([python, '-I', '-m', 'continuous_assurance', '--version'], text=True).strip() == release

    # Checkout edits cannot affect the installed runtime until another wheel is installed.
    instructions = source / 'plugins/continuous-assurance-mcp/skills/design-graph/SKILL.md'
    instructions.write_text(instructions.read_text() + '\nUpdated local instructions.\n')
    doctor('--assistant', 'codex')
    make('build-wheel')
    received = tmp_path / 'w ; marker ${HOME}x'
    received.mkdir()
    built, = dist.glob(f'continuous_assurance-{release}-*.whl')
    wheel = received / built.name
    shutil.copyfile(dist / wheel.name, wheel)
    make('runtime-install', f'WHEEL={wheel}', f'OPA={tmp_path}/missing')
    assert_installed(release)

    # A public-edition installation blocks refresh in this profile after pip
    # has installed the newer wheel. Repair only that stage using the same Python.
    newer = release.split('+')[0] + '+operator.test'
    project.write_text(project.read_text().replace(f'version = "{declared_release}"', f'version = "{newer}"', 1))
    make('build-wheel')
    state = native.fixture_state(profile)
    state["installed"]["continuous-assurance@continuous-assurance-plugins"] = {"enabled": False}
    native.save_state(profile, state)
    update, = dist.glob(f'continuous_assurance-{newer}-*.whl')
    failed = make('runtime-install', f'WHEEL={update}', ok=False)
    assert 'setup.edition' in failed and 'environment has not been rolled back' in failed
    assert subprocess.check_output([runtime / 'bin/python', '-I', '-m', 'continuous_assurance', '--version'], text=True).strip() == newer
    del state["installed"]["continuous-assurance@continuous-assurance-plugins"]
    native.save_state(profile, state)
    binary = Path(subprocess.check_output([python, '-I', '-c',
        'from continuous_assurance.contract_validation.policy_executable import opa_executable; print(opa_executable())'],
        text=True).strip())
    assert binary.is_relative_to(runtime) and not (runtime / 'bin/opa').exists()
    fixture = repo / 'modelers/compact/qualification/fixtures/parcel-desk'
    validate = [python, '-I', '-m', 'continuous_assurance', 'validate-model',
                '--corpus-root', fixture, '--repository-id', 'repo:fixture', '--format', 'json']
    saved_binary = binary.rename(binary.with_suffix(".saved"))
    try:
        blocked = doctor("--plugin-root", skills.parent, ok=False, OPA=str(tmp_path / "absent"))
        failures = {check["name"]: check["detail"] for check in blocked["checks"] if check["outcome"] == "fail"}
        assert "does not match this runtime" in failures["skill"]
        assert "Bundled OPA is unavailable" in failures["opa"]
        for name in SKILLS:
            assert json.loads((skills / name / 'runtime.json').read_text())['software_release'] == release
        failure = subprocess.run(validate, cwd=tmp_path, text=True, capture_output=True)
        assert failure.returncode == 2 and 'Bundled OPA is unavailable' in failure.stderr
    finally:
        saved_binary.rename(binary)
    ca("setup", "--assistant", "codex", OPA=str(tmp_path / "missing"))
    assert_installed(newer)
    assert sentinel.is_file()

    # Losing the resource initializer cannot change evaluator selection to PATH.
    initializer = resources / '__init__.py'
    saved_init = initializer.rename(resources / '__init__.saved')
    try:
        assert doctor("--plugin-root", bound, OPA=str(tmp_path / "missing"))["opa"] == str(binary)
    finally:
        saved_init.rename(initializer)
    missing_resources = resources.rename(resources.with_name('resources.saved'))
    try:
        failure = subprocess.run([python, '-I', '-m', 'continuous_assurance', 'resources'],
                                 cwd=tmp_path, capture_output=True, text=True)
        assert failure.returncode == 2
        assert 'runtime resources are unavailable; reinstall the distribution' in failure.stderr
        assert 'Traceback' not in failure.stderr
    finally:
        missing_resources.rename(resources)

    # Exercise the installed CLI with no executable search path and no checkout imports.
    env = {**os.environ, 'PATH': str(runtime / 'bin'), 'OPA': str(tmp_path / 'wrong-opa')}
    assert shutil.which('opa', path=env['PATH']) is None
    report = json.loads(subprocess.check_output(validate, cwd=tmp_path, env=env))
    assert (report['outcome'], report['coverage'], report['diagnostics']) == ('pass', 'complete', [])
