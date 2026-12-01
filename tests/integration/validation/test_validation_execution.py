"""Integration tests of repository checkpoints across Git, pytest collection, xdist, and coverage.

Temporary repositories and suites isolate subprocess behavior. The shard check uses a maintained application suite.
"""

from pathlib import Path

import pytest

from tools.testing.inventory import ROOT
from tests.component.validation.selection_support import git_inventory as git_inventory, inventory_root as inventory_root


@pytest.fixture
def plugin_suite(inventory_root):
    import os
    import subprocess
    import sys
    root, data, write = inventory_root
    (root / 'conftest.py').write_text(
        f'import sys\nsys.path.insert(0, {str(ROOT)!r})\n'
        'from pathlib import Path\n'
        'from tools.testing import pytest_plugin as plugin\n'
        'from tools.testing.inventory import load_inventory\n'
        'plugin.ROOT = Path(__file__).parent\n'
        'plugin.load_inventory = lambda: load_inventory(plugin.ROOT)\n'
        'pytest_plugins = ["tools.testing.pytest_plugin"]\n'
    )
    def run(*arguments):
        environment = {key: value for key, value in os.environ.items() if key != 'PYTEST_ADDOPTS'}
        return subprocess.run([sys.executable, '-m', 'pytest', '-c', str(root / 'pyproject.toml'),
            '--confcutdir', str(root), '-q', *arguments], cwd=root, env=environment,
            capture_output=True, text=True, timeout=30)
    return root, data, write, run


@pytest.mark.parametrize('workers', ['0', '2'])
def test_agreeing_layer_declarations_and_parameterized_smoke_are_accepted(plugin_suite, workers):
    root, data, write, run = plugin_suite
    data['smoke'] = ['tests/test_a.py::TestComponent::test_ok']
    write(data)
    (root / 'tests/test_a.py').write_text(
        'import pytest\npytestmark = [pytest.mark.component, pytest.mark.contract]\n'
        '@pytest.mark.component\nclass TestComponent:\n'
        ' @pytest.mark.component\n'
        ' @pytest.mark.parametrize("value", [pytest.param(1, marks=pytest.mark.component), 2])\n'
        ' def test_ok(self, value): assert value\n'
    )
    result = run('-n', workers, '--strict-markers', '-m', 'smoke and component and contract and not unit')
    assert result.returncode == 0, result.stdout + result.stderr
    assert '2 passed' in result.stdout


def test_changed_mixed_suite_uses_local_layers_and_all_hosted_cases(plugin_suite, git_inventory):
    from tools.testing.inventory import load_inventory
    from tools.testing.selection import plan_selection

    root, data, write, run = plugin_suite
    _, _, _, git, _ = git_inventory
    path = 'tests/test_a.py'
    data['smoke'] = [path + '::test_journey']
    write(data)
    git('add', '.')
    git('commit', '-m', 'configure smoke case')
    base = git('rev-parse', 'HEAD')
    (root / path).write_text(
        'import pytest\n'
        'def test_unit(): pass\n'
        '@pytest.mark.component\ndef test_component(): pass\n'
        '@pytest.mark.integration\n@pytest.mark.checkpoint_baseline\ndef test_boundary(): pass\n'
        '@pytest.mark.e2e\ndef test_journey(): pass\n'
    )
    inventory = load_inventory(root)
    local = {'test_unit', 'test_component'}
    plans = {stage: plan_selection(inventory, root, stage, base=base) for stage in ('pre-pr', 'pr')}
    for stage, expected in [('pre-pr', local), ('pr', local | {'test_boundary', 'test_journey'})]:
        plan = plans[stage]
        assert plan.direct == ['a'] and not plan.full
        result = run(path, '--collect-only', '-m', plan.expression, '--changed-test', path)
        assert result.returncode == 0, result.stdout + result.stderr
        assert {line.split('::')[-1] for line in result.stdout.splitlines()
                if line.startswith(path + '::')} == expected


def test_pr_keeps_downstream_integrations_and_smoke_and_main_runs_every_journey(plugin_suite, git_inventory):
    from tools.testing.inventory import load_inventory
    from tools.testing.selection import plan_selection

    root, data, write, run = plugin_suite
    _, _, _, git, _ = git_inventory
    (root / 'tests/test_a.py').write_text('import pytest\n@pytest.mark.e2e\ndef test_direct(): pass\n')
    (root / 'tests/test_b.py').write_text(
        'import pytest\ndef test_integration(): pass\n'
        '@pytest.mark.e2e\ndef test_smoke(): pass\n@pytest.mark.e2e\ndef test_exhaustive(): pass\n'
    )
    data['smoke'] = ['tests/test_b.py::test_smoke']
    write(data)
    git('add', '.')
    git('commit', '-m', 'add direct and downstream journeys')
    base = git('rev-parse', 'HEAD')
    (root / 'src/a/a.py').write_text('changed\n')
    for stage in ('pr', 'main'):
        plan = plan_selection(load_inventory(root), root, stage, base=base)
        result = run('--collect-only', '-m', plan.expression)
        assert result.returncode == 0, result.stdout + result.stderr
        names = {line.split('::')[-1] for line in result.stdout.splitlines() if line.startswith('tests/')}
        expected = {'test_direct', 'test_integration', 'test_smoke'}
        assert names == (expected | {'test_exhaustive'} if stage == 'main' else expected)


def test_explorer_asset_change_selects_installed_packaging_consumer(monkeypatch):
    import os
    import subprocess
    import sys
    from tools.testing import selection
    from tools.testing.inventory import load_inventory

    monkeypatch.setattr(selection, 'changed_paths', lambda *args: (
        'baseline', ['apps/design-explorer/src/continuous_assurance_design_explorer/static/shell/launch.js']))
    plan = selection.plan_selection(load_inventory(), ROOT, 'pr')
    assert 'packaging' in plan.affected and 'packaging' not in plan.direct and not plan.full
    path = 'apps/design-explorer/tests/test_design_explorer_packaging.py'
    environment = {key: value for key, value in os.environ.items() if key != 'PYTEST_ADDOPTS'}
    result = subprocess.run([sys.executable, '-m', 'pytest', '-o', 'addopts=', '--collect-only', '-q',
                             '-m', plan.expression, path],
                            cwd=ROOT, env=environment, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stdout + result.stderr
    assert 'test_wheel_serves_assets_and_corpus_without_checkout_application' in result.stdout
    assert 'test_source_archive_rebuilds_the_owned_runtime' in result.stdout


@pytest.mark.parametrize('workers', ['0', '2'])
@pytest.mark.parametrize('fault,code', [
    ('conflict', 'conflicting-layers'), ('unclassified', 'unclassified-test'),
    ('shard', 'invalid-shard'), ('renamed-smoke', 'stale-smoke'), ('empty-smoke', 'stale-smoke'),
])
def test_collection_rejections_keep_diagnostics_across_worker_boundary(plugin_suite, workers, fault, code):
    root, data, write, run = plugin_suite
    arguments = ['-n', workers]
    if fault == 'conflict':
        (root / 'tests/test_a.py').write_text('import pytest\npytestmark=[pytest.mark.unit, pytest.mark.component]\ndef test_ok(): pass\n')
    elif fault == 'unclassified':
        # Explicit pytest paths can collect a file outside configured testpaths.
        (root / 'outside_test.py').write_text('def test_ok(): pass\n')
        arguments += ['outside_test.py']
    elif fault == 'shard':
        arguments += ['--validation-shard', '2/2']
    else:
        data['smoke'] = ['tests/test_a.py::test_missing']
        write(data)
        if fault == 'empty-smoke': (root / 'tests/test_a.py').write_text('# no remaining tests\n')
    result = run(*arguments)
    assert result.returncode != 0
    assert 'test-selection.' + code in result.stdout + result.stderr
    assert 'INTERNALERROR' not in result.stdout + result.stderr


def test_explicit_node_and_unrelated_file_selection_need_not_collect_smoke(plugin_suite):
    root, data, write, run = plugin_suite
    data['smoke'] = ['tests/test_a.py::test_other']
    write(data)
    (root / 'tests/test_a.py').write_text('def test_ok(): pass\ndef test_other(): pass\n')
    for selected in ('tests/test_a.py::test_ok', 'tests/test_b.py'):
        result = run(selected)
        assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.checkpoint_baseline
def test_windows_source_manifest_collects_every_pytest_id(monkeypatch):
    import subprocess
    import sys
    from tools.testing.windows_source import selected_cases

    selected = selected_cases()
    files = sorted({node.split('::', 1)[0] for node in selected})
    monkeypatch.delenv('PYTEST_ADDOPTS', raising=False)
    result = subprocess.run([sys.executable, '-m', 'pytest', '-o', 'addopts=', '--collect-only', '-q',
                             *files], cwd=ROOT, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stdout + result.stderr
    missing = sorted(set(selected) - set(result.stdout.splitlines()))
    assert not missing, '\n'.join(missing)


def test_disposable_profile_preserves_fixture_bytes_with_system_git_conversion(git_inventory, monkeypatch):
    root, _, _, git, _ = git_inventory
    system = root / 'system.gitconfig'
    system.write_text('[core]\n\tautocrlf = true\n', encoding='utf-8')
    monkeypatch.setenv('GIT_CONFIG_SYSTEM', str(system))
    monkeypatch.delenv('GIT_CONFIG_NOSYSTEM', raising=False)
    assert git('config', '--system', '--get', 'core.autocrlf') == 'true'

    member = root / 'line-endings.txt'
    member.write_bytes(b'first\r\nsecond\r\n')
    git('add', '--', member.name)
    assert git('ls-files', '--eol', '--', member.name).split()[:2] == ['i/crlf', 'w/crlf']

    git('config', 'core.autocrlf', 'true')
    git('add', '--renormalize', '--', member.name)
    assert git('ls-files', '--eol', '--', member.name).split()[:2] == ['i/lf', 'w/crlf']


def test_windows_source_retains_pytest_results_when_cleanup_fails(git_inventory, monkeypatch):
    from contextlib import contextmanager
    import json
    from xml.etree import ElementTree
    from tools.testing import windows_source

    root, _, _, _, revision = git_inventory
    (root / 'tests/test_b.py').write_text("def test_ok(): assert False, 'fixture failure'\n")
    selected = {'tests/test_a.py::test_ok': 'windows', 'tests/test_b.py::test_ok': 'windows'}
    output = root / 'evidence'
    step_summary = root / 'step-summary.md'
    scratch = root / 'scratch'
    scratch.mkdir()

    @contextmanager
    def failed_cleanup():
        yield str(scratch)
        raise PermissionError('fixture handle still open')

    monkeypatch.setattr(windows_source, 'ROOT', root)
    monkeypatch.setattr(windows_source, 'selected_cases', lambda: selected)
    checked_volumes = []
    monkeypatch.setattr(windows_source, 'ntfs_volume', lambda path: checked_volumes.append(path) or 'NTFS')
    monkeypatch.setattr(windows_source, 'TemporaryDirectory', failed_cleanup)
    monkeypatch.setenv('GITHUB_STEP_SUMMARY', str(step_summary))
    with pytest.raises(PermissionError, match='fixture handle still open'):
        windows_source.main(output)

    report = json.loads((output / 'results.json').read_text(encoding='utf-8'))
    assert checked_volumes == [root, scratch]
    assert report['revision'] == revision and report['pytest_exit'] == 1
    assert {case['node']: case['outcome'] for case in report['cases']} == {
        'tests/test_a.py::test_ok': 'passed', 'tests/test_b.py::test_ok': 'failed'}
    assert len(list(ElementTree.parse(output / 'windows-source.xml').iter('testcase'))) == 2
    summary = step_summary.read_text(encoding='utf-8')
    assert summary == (output / 'summary.md').read_text(encoding='utf-8')
    assert '1 passed, 1 failed' in summary


@pytest.mark.checkpoint_baseline
def test_pytest_layers_and_shards_partition_real_collection(tmp_path):
    import subprocess
    import sys
    path = 'apps/agent-tools/tests/test_files.py'
    def collect(*args):
        completed = subprocess.run([sys.executable, '-m', 'pytest', path, '--collect-only', '-o', 'addopts=', '-q', *args],
                                   cwd=ROOT, capture_output=True, text=True, timeout=30)
        assert completed.returncode == 0, completed.stdout + completed.stderr
        return {line for line in completed.stdout.splitlines() if line.startswith(path + '::')}
    all_tests = collect()
    units, journeys = collect('-m', 'unit'), collect('-m', 'e2e')
    assert units and journeys and units.isdisjoint(journeys)
    assert units | journeys == all_tests
    shards = [collect('--validation-shard', f'{index}/2') for index in range(2)]
    assert shards[0].isdisjoint(shards[1]) and set.union(*shards) == all_tests


@pytest.mark.checkpoint_baseline
def test_commit_and_branch_scopes_include_dirty_untracked_deleted_and_renamed_paths(git_inventory):
    from tools.testing.selection import changed_paths
    root, _, _, git, base = git_inventory
    (root / 'src/a/a.py').write_text('first commit\n')
    git('add', '.')
    git('commit', '-m', 'first change')
    (root / 'src/a/a.py').rename(root / 'src/a/renamed.py')
    git('add', '.')
    (root / 'src/b/b.py').unlink()
    (root / 'src/b/untracked.py').write_text('new\n')
    _, changed = changed_paths(root, None, False)
    assert set(changed) == {'src/a/a.py', 'src/a/renamed.py', 'src/b/b.py', 'src/b/untracked.py'}
    (root / 'src/a/renamed.py').rename(root / 'src/a/a.py')
    git('reset', '--mixed', 'HEAD')
    _, local = changed_paths(root, None, False)
    _, branch = changed_paths(root, base, True)
    assert 'src/a/a.py' not in local and 'src/a/a.py' in branch


@pytest.mark.parametrize('state,invalid', [
    ('modified', False), ('modified', True), ('staged', False), ('staged', True),
    ('untracked', False), ('untracked', True), ('deleted', False), ('vanished', True),
])
def test_documentation_checkpoint_checks_git_inputs_without_collecting_tests(
    git_inventory, monkeypatch, state, invalid,
):
    import json
    from tools.testing import __main__ as runner
    root, _, _, git, _ = git_inventory
    (root / 'docs').mkdir()
    document = root / 'docs/example.md'
    document.write_text('Original explanation.\n')
    for path in (root / 'tests').glob('*.py'):
        path.write_text('raise RuntimeError("Software tests must not be collected")\n')
    git('add', '.')
    git('commit', '-m', 'documentation baseline with unusable software tests')
    base = git('rev-parse', 'HEAD')
    if state == 'deleted':
        document.unlink()
    else:
        if state in ('untracked', 'vanished'): document = root / 'docs/new document.md'
        document.write_text('Revised explanation.' + (' ' if invalid else '') + '\n')
        if state == 'staged': git('add', 'docs')
    monkeypatch.setattr(runner, 'ROOT', root)
    for name in ('PYTEST_ARGS', 'TEST_SHARD', 'TEST_LANE', 'COVERAGE'):
        monkeypatch.delenv(name, raising=False)
    if state == 'vanished':
        make_commands = runner.commands
        def remove_after_selection(*args, **kwargs):
            selected = make_commands(*args, **kwargs)
            document.unlink()
            return selected
        monkeypatch.setattr(runner, 'commands', remove_after_selection)
    assert runner.main(['--stage', 'pr', '--base', base]) == (1 if invalid else 0)
    directory, = (root / '.validation-reports').iterdir()
    report = json.loads((directory / 'result.json').read_text())
    assert report['documentation_only'] and report['outcome'] == ('fail' if invalid else 'pass')
    assert report['commands'] and all(item['argv'][0] == 'git' for item in report['commands'])
    assert not list(directory.glob('*.xml'))


@pytest.mark.checkpoint_baseline
def test_ambient_plan_base_and_pytest_command_cannot_narrow_checkpoint(git_inventory, monkeypatch, capsys):
    import json
    import sys
    from tools.testing import __main__ as runner
    root, _, _, _, _ = git_inventory
    (root / 'pyproject.toml').write_text('[tool.pytest.ini_options]\ntestpaths=["tests"]\nmarkers=["unit", "serial"]\n')
    (root / 'tests/test_a.py').write_text('import pytest\n@pytest.mark.unit\ndef test_fail(): assert False\n')
    (root / 'tests/test_b.py').write_text('import pytest\n@pytest.mark.unit\n@pytest.mark.serial\ndef test_ok(): pass\n')
    monkeypatch.setattr(runner, 'ROOT', root)
    for name in ('PYTEST_ARGS', 'TEST_SHARD', 'TEST_LANE', 'COVERAGE'): monkeypatch.delenv(name, raising=False)
    for key, value in {'PLAN': '1', 'BASE': 'HEAD', 'PYTEST': 'false -k absent', 'PYTEST_WORKERS': '0'}.items():
        monkeypatch.setenv(key, value)
    assert runner.main(['--stage', 'pre-pr']) == 1
    directory, = (root / '.validation-reports').iterdir()
    report = json.loads((directory / 'result.json').read_text())
    assert report['outcome'] == 'fail' and report['full']
    assert report['comparison'] is None  # No origin/main exists in the fixture.
    assert all(command['argv'][:3] == [sys.executable, '-m', 'pytest'] for command in report['commands'])


@pytest.mark.checkpoint_baseline
def test_runner_keeps_independent_failure_evidence_and_combines_fresh_coverage(git_inventory, monkeypatch, tmp_path):
    import json
    import sys
    from tools.testing import __main__ as runner
    root, _, _, _, _ = git_inventory
    (root / 'pyproject.toml').write_text('[tool.pytest.ini_options]\ntestpaths=["tests"]\nmarkers=["unit", "serial"]\n[tool.coverage.run]\nsource=["sample"]\nbranch=true\n')
    (root / 'sample.py').write_text('def first(): return 1\ndef second(): return 2\n')
    (root / 'tests/test_a.py').write_text('import pytest\nfrom sample import first\n@pytest.mark.unit\ndef test_first():\n assert first() == 99\n')
    (root / 'tests/test_b.py').write_text('import pytest\nfrom sample import second\n@pytest.mark.unit\n@pytest.mark.serial\ndef test_second():\n assert second() == 2\n')
    monkeypatch.setattr(runner, 'ROOT', root)
    monkeypatch.setenv('PYTEST', f'{sys.executable} -m pytest')
    monkeypatch.setenv('PYTEST_WORKERS', '0')
    monkeypatch.delenv('PYTEST_ARGS', raising=False)
    monkeypatch.setenv('PYTEST_ADDOPTS', '-k nonexistent')
    monkeypatch.delenv('TEST_SHARD', raising=False)
    monkeypatch.delenv('TEST_LANE', raising=False)
    assert runner.main(['--stage', 'main', '--coverage']) == 1
    directory, = (root / '.validation-reports').iterdir()
    report = json.loads((directory / 'result.json').read_text())
    assert report['outcome'] == 'fail'
    assert [item['exit_code'] for item in report['commands']] == [1, 0]
    assert all(item['seconds'] > 0 for item in report['commands'])
    assert (directory / 'parallel.xml').exists() and (directory / 'serial.xml').exists()
    import xml.etree.ElementTree as ET
    sample = ET.parse(directory / 'coverage.xml').find('.//class[@filename="sample.py"]')
    assert all(int(line.get('hits')) > 0 for line in sample.findall('./lines/line'))
    assert (directory / 'htmlcov/index.html').exists()


def test_failed_static_check_retains_evidence_and_does_not_suppress_tests(git_inventory, monkeypatch):
    import json
    from tools.testing import __main__ as runner
    root, data, write, _, _ = git_inventory
    data['checks'] = {
        'lint': {'components': [], 'target': 'validate-lint', 'layer': 'static', 'checkpoints': True},
        'types': {'components': [], 'target': 'validate-types', 'layer': 'static', 'checkpoints': True},
    }
    write(data)
    (root / 'Makefile').write_text('validate-lint:\n\t@echo lint-rejected\n\t@false\n'
                                  'validate-types:\n\t@echo types-passed\n')
    (root / 'pyproject.toml').write_text('[tool.pytest.ini_options]\ntestpaths=["tests"]\nmarkers=["unit", "serial"]\n')
    for name in ('a', 'b'):
        (root / f'tests/test_{name}.py').write_text('import pytest\n@pytest.mark.unit\ndef test_ok(): pass\n')
    monkeypatch.setattr(runner, 'ROOT', root)
    monkeypatch.setenv('PYTEST_WORKERS', '0')
    for name in ('PYTEST_ARGS', 'TEST_SHARD', 'TEST_LANE', 'COVERAGE'):
        monkeypatch.delenv(name, raising=False)
    assert runner.main(['--stage', 'main']) == 1
    directory, = (root / '.validation-reports').iterdir()
    report = json.loads((directory / 'result.json').read_text())
    statuses = {item['name']: item['exit_code'] for item in report['commands']}
    assert report['outcome'] == 'fail'
    assert statuses['validate-lint'] != 0 and statuses['validate-types'] == statuses['parallel'] == 0
    assert 'lint-rejected' in (directory / 'validate-lint.log').read_text()
    assert (directory / 'parallel.xml').is_file()


@pytest.mark.checkpoint_baseline
def test_coverage_reports_copied_runtime_after_worker_files_disappear(tmp_path, monkeypatch):
    import json
    import tomllib
    from coverage import Coverage, CoverageData
    from coverage.exceptions import NoSource

    aliases = tomllib.loads((ROOT / 'pyproject.toml').read_text())['tool']['coverage']['paths']
    configuration = tmp_path / 'pyproject.toml'
    configuration.write_text('[tool.coverage.run]\nbranch=true\nsource=' +
        json.dumps([paths[0] for paths in aliases.values()]) + '\n[tool.coverage.paths]\n' +
        '\n'.join(f'{name}={json.dumps(paths)}' for name, paths in aliases.items()))
    shards = [CoverageData(basename=str(tmp_path / f'.coverage.worker{i}')) for i in range(2)]
    canonical = []
    for paths in aliases.values():
        source = tmp_path / paths[0] / 'probe.py'
        source.parent.mkdir(parents=True)
        source.write_text('first = 1\nsecond = 2\n')
        canonical.append(str(source))
        package = Path(paths[0]).name
        copies = [f'/expired/checkout/{paths[0]}/probe.py',
                  f'/expired/fixture/installed/{package}/probe.py' if package != 'tools'
                  else '/expired/fixture/tools/probe.py']
        for number, (data, copy) in enumerate(zip(shards, copies), start=1):
            data.add_arcs({copy: [(-1, number), (number, -1)]})
    for data in shards:
        data.write()
    monkeypatch.chdir(tmp_path)
    coverage = Coverage(config_file=str(configuration), data_file=str(tmp_path / '.coverage'))
    coverage.combine(data_paths=[data.data_filename() for data in shards], strict=True, keep=True)
    assert set(coverage.get_data().measured_files()) == set(canonical)
    assert all(set(coverage.get_data().lines(path)) == {1, 2} for path in canonical)
    coverage.xml_report(outfile=str(tmp_path / 'coverage.xml'))
    coverage.html_report(directory=str(tmp_path / 'htmlcov'))
    assert (tmp_path / 'htmlcov/index.html').is_file()

    # An unrelated missing source must still fail instead of disappearing from reporting.
    coverage.get_data().add_arcs({'/expired/unknown/probe.py': [(-1, 1), (1, -1)]})
    with pytest.raises(NoSource, match='/expired/unknown/probe.py'):
        coverage.xml_report(outfile=str(tmp_path / 'incomplete.xml'))


@pytest.mark.parametrize('workers', ['0', '2'])
def test_directory_layer_conflicts_fail_across_worker_boundary(plugin_suite, workers):
    root, data, write, run = plugin_suite
    target = root / 'tests/unit/a/test_a.py'
    target.parent.mkdir(parents=True)
    (root / 'tests/test_a.py').rename(target)
    target.write_text('import pytest\n@pytest.mark.integration\ndef test_ok(): pass\n')
    data['components']['a']['tests']['unit'] = ['tests/unit/a/test_a.py']
    write(data)
    result = run('-n', workers)
    assert result.returncode != 0 and 'test-selection.directory-layer' in result.stdout + result.stderr
    assert 'INTERNALERROR' not in result.stdout + result.stderr


def test_hosted_lanes_partition_collection_and_local_journey_starts_first(plugin_suite, tmp_path):
    from types import SimpleNamespace
    from tools.testing.__main__ import commands
    from tools.testing.inventory import load_inventory
    root, data, write, run = plugin_suite
    journey = root / 'tests/test_journey.py'
    journey.write_text('def test_long_workflow(): pass\n')
    data['components']['a']['tests']['e2e'] = ['tests/test_journey.py']
    data['journey'] = ['tests/test_journey.py']
    data['serial'] = ['tests/test_b.py']
    write(data)
    inventory = load_inventory(root)
    plan = SimpleNamespace(documentation_only=False, checks=[], stage='main', changed=[],
                           expression='unit or component or integration or e2e')
    def collect(*arguments):
        result = run('--collect-only', *arguments)
        assert result.returncode in (0, 5), result.stdout + result.stderr
        return [line for line in result.stdout.splitlines() if line.startswith('tests/') and '::' in line]
    complete = collect()
    assert complete[0] == 'tests/test_journey.py::test_long_workflow'
    partitions = []
    for lane, shard in [('parallel', '0/2'), ('parallel', '1/2'), ('serial', None), ('journey', None)]:
        selected = commands(plan, inventory, workers='2', pytest=['pytest'], extra=[],
                            lane=lane, shard=shard, coverage=False, directory=tmp_path)
        assert [name for name, _ in selected] == [lane]
        argv = selected[0][1]
        assert ('-n' in argv) is (lane == 'parallel')
        marker = argv[argv.index('-m') + 1]
        arguments = ['-m', marker] + (['--validation-shard', shard] if shard else [])
        partitions.append(set(collect(*arguments)))
    assert set.union(*partitions) == set(complete)
    assert sum(map(len, partitions)) == len(complete)
    assert partitions[-1] == {complete[0]}
    local = commands(plan, inventory, workers='4', pytest=['pytest'], extra=[],
                     lane='all', shard=None, coverage=False, directory=tmp_path)
    local_cases = [set(collect('-m', argv[argv.index('-m') + 1])) for _, argv in local]
    assert set.union(*local_cases) == set(complete) and local_cases[0].isdisjoint(local_cases[1])
    assert complete[0] in local_cases[0]
