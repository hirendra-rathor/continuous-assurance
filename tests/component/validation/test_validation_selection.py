"""Test repository ownership, checkpoint planning, and documentation validation.

Temporary inventories and Git repositories supply controlled changes to the
planner. Maintained-inventory cases check file placement, imports, runtime
guidance bindings, and native wheel inputs. Runner execution and collection
use the integration suite.
"""

from copy import deepcopy
from pathlib import Path

import pytest
import yaml

from tools.testing.inventory import ROOT, SelectionError, load_inventory

from tests.component.validation.selection_support import git_inventory, inventory_root


def test_inventory_covers_every_active_file_and_consumer_closure(inventory_root):
    root, _, _ = inventory_root
    inventory = load_inventory(root)
    assert inventory.consumers({'a'}) == {'a', 'b'}
    assert inventory.consumers({'b'}) == {'b'}
    assert inventory.files['tests/test_a.py'].layer == 'unit'


def test_mutually_dependent_component_groups_expand_together(inventory_root):
    root, data, write = inventory_root
    data['components']['a']['depends_on'] = ['b']
    data['components']['unrelated'] = {'sources': ['src/unrelated/**'], 'depends_on': [],
        'tests': {'unit': [], 'component': [], 'integration': [], 'e2e': []}}
    write(data)
    inventory = load_inventory(root)
    assert inventory.consumers({'a'}) == {'a', 'b'}
    assert inventory.consumers({'b'}) == {'a', 'b'}


@pytest.mark.parametrize('stage', ['pre-commit', 'pre-pr', 'pr', 'main'])
def test_software_checkpoints_always_select_both_static_checks(stage, monkeypatch):
    from tools.testing import selection
    monkeypatch.setattr(selection, 'changed_paths', lambda *args: ('baseline', ['src/continuous_assurance/source_models.py']))
    plan = selection.plan_selection(load_inventory(), ROOT, stage)
    assert {'validate-lint', 'validate-types'} <= set(plan.checks)


@pytest.mark.parametrize('stage', ['pre-commit', 'pre-pr', 'pr'])
def test_documentation_checkpoints_do_not_run_static_analysis(stage, monkeypatch):
    from tools.testing import selection
    monkeypatch.setattr(selection, 'changed_paths', lambda *args: ('baseline', ['README.md']))
    plan = selection.plan_selection(load_inventory(), ROOT, stage)
    assert plan.documentation_only and plan.checks == ['git-diff-check']


def test_static_checks_run_once_on_hosted_shard_zero(tmp_path):
    from tools.testing import selection, __main__ as runner
    inventory = load_inventory()
    plan = selection.plan_selection(inventory, ROOT, 'main')
    for shard in ('0/2', '1/2'):
        commands = runner.commands(plan, inventory, workers='2', pytest=['python', '-m', 'pytest'],
                                   extra=[], shard=shard, coverage=False, directory=tmp_path)
        names = {name for name, _ in commands}
        assert ({'validate-lint', 'validate-types'} <= names) is (shard == '0/2')


@pytest.mark.parametrize('fault,code', [
    ('shape', 'invalid-config'), ('unknown', 'unknown-component'),
    ('duplicate', 'duplicate-owner'),
    ('unclassified', 'inventory-mismatch'), ('missing', 'inventory-mismatch'),
    ('serial', 'unknown-test'), ('check', 'unknown-component'),
    ('static-cadence', 'invalid-config'),
])
def test_inventory_rejects_unreliable_selection_inputs(inventory_root, fault, code):
    root, original, write = inventory_root
    data = deepcopy(original)
    if fault == 'shape': data['components']['a']['surprise'] = True
    elif fault == 'unknown': data['components']['a']['depends_on'] = ['missing']
    elif fault == 'duplicate': data['components']['b']['tests']['unit'] = ['tests/test_a.py']
    elif fault == 'unclassified': (root / 'tests/test_new.py').touch()
    elif fault == 'missing': (root / 'tests/test_a.py').unlink()
    elif fault == 'serial': data['serial'] = ['tests/test_missing.py']
    elif fault == 'check': data['checks'] = {'extra': {'components': ['missing'], 'target': 'validate-extra', 'layer': 'unit'}}
    elif fault == 'static-cadence':
        data['checks'] = {'lint': {'components': [], 'target': 'validate-lint', 'layer': 'static', 'checkpoints': 'always'}}
    write(data)
    with pytest.raises(SelectionError, match='test-selection.' + code): load_inventory(root)


def test_duplicate_yaml_keys_and_missing_config_fail_before_selection(inventory_root):
    root, _, _ = inventory_root
    config = root / 'tools/testing/suites.yaml'
    config.write_text('components: {}\ncomponents: {}\n')
    with pytest.raises(SelectionError, match='invalid-config'): load_inventory(root)
    config.unlink()
    with pytest.raises(SelectionError, match='invalid-config'): load_inventory(root)


def test_real_inventory_classifies_all_retained_tests():
    inventory = load_inventory()
    for path, suite in inventory.files.items():
        parts = Path(path).parts
        if parts[0] == 'tests':
            directory = 'end_to_end' if suite.layer == 'e2e' else suite.layer
            assert parts[1] == directory, path
            if suite.layer != 'e2e':
                assert parts[2] == suite.component.replace('-', '_'), path
    assert inventory.files['apps/design-explorer/tests/design_explorer_browser_smoke.py'].layer == 'e2e'
    assert 'design-explorer' in inventory.consumers({'graph-access'})
    assert 'validation' in inventory.consumers({'foundation'})
    assert 'validation' in inventory.consumers({'areas'})
    core = {'layouts', 'markdown', 'sources', 'areas', 'compiler', 'integrity'}
    assert all(core <= inventory.consumers({component}) for component in core)


def test_test_module_imports_are_reachable_through_declared_consumers():
    """Audit explicit Python imports; selection itself uses only authored ownership.

    Subprocess commands and runtime data reads need the scenario checks below.
    This audit does not infer fixture dependencies or execute imported modules.
    """
    import ast
    import tomllib
    from tools.testing.inventory import matches

    inventory = load_inventory()
    packages = tomllib.loads((ROOT / 'pyproject.toml').read_text())['tool']['setuptools']['package-dir']
    def source(module):
        first, *rest = module.split('.')
        path = ROOT / packages.get(first, packages[''])
        path = path.joinpath(*(rest if first in packages else [first, *rest]))
        for candidate in (path.with_suffix('.py'), path / '__init__.py'):
            if candidate.is_file():
                return candidate.relative_to(ROOT).as_posix()

    failures = set()
    for path, record in inventory.files.items():
        for node in ast.walk(ast.parse((ROOT / path).read_text())):
            modules = [alias.name for alias in node.names] if isinstance(node, ast.Import) else []
            if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                modules += [node.module, *(node.module + '.' + alias.name for alias in node.names)]
            for module in modules:
                imported = source(module)
                if not imported:
                    continue
                owners = {name for name, item in inventory.data['components'].items()
                          if matches(imported, item['sources'])}
                if owners and record.component not in inventory.consumers(owners):
                    failures.add(f'{path}: {module} is not covered by {record.component}')
    assert not failures, '\n'.join(sorted(failures))


@pytest.mark.parametrize('path', [
    'plugins/continuous-assurance-mcp/skills/design-proposal/SKILL.md',
    'plugins/continuous-assurance-mcp/skills/design-proposal/references/proposal-decisions-and-checks.md',
    'plugins/continuous-assurance-mcp/skills/design-proposal/references/diagrams.md',
    'plugins/continuous-assurance-mcp/skills/design-proposal/agents/openai.yaml',
    'plugins/continuous-assurance-mcp/skills/trace-modeling/SKILL.md',
    'plugins/continuous-assurance-mcp/skills/explore-design/SKILL.md',
    'guidance/software-system-language.md',
    'guidance/using-system-models.md',
    'docs/user/install-standalone-plugin-by-tag.md',
    'docs/maintainers/develop-plugins.md',
    'tests/integration/skills/test_skill_installation.py',
])
def test_public_skill_consumers_select_package_and_bundle_checks_without_full_fallback(path, monkeypatch):
    from tools.testing import selection
    inventory = load_inventory()
    monkeypatch.setattr(selection, 'changed_paths', lambda *args: ('baseline', [path]))
    for stage in ('pre-commit', 'pre-pr', 'pr'):
        plan = selection.plan_selection(inventory, ROOT, stage)
        expected = (['packaging', 'skills'] if path.startswith(('guidance/', 'modelers/', 'product/',
                                                      'plugins/continuous-assurance-mcp/skills/design-proposal/',
                                                      'plugins/continuous-assurance-mcp/skills/trace-modeling/',
                                                      'plugins/continuous-assurance-mcp/skills/explore-design/'))
                    else ['skills'])
        assert plan.direct == expected
        assert plan.affected == ['modeling-skills', 'packaging', 'release-qualification', 'skills']
        assert not plan.full and not plan.documentation_only
        assert 'scope_skills' in plan.expression
        expected_checks = {'validate-lint', 'validate-types'}
        if stage != 'pre-pr':
            expected_checks.add('validate-versions')
        if stage == 'pr':
            expected_checks.update(('validate-design-explorer-frontend', 'validate-schemas'))
        assert set(plan.checks) == expected_checks


def test_shared_skill_installer_selects_both_families_and_wheel_checks(monkeypatch):
    from tools.testing import selection
    monkeypatch.setattr(selection, 'changed_paths', lambda *args: ('baseline', ['tools/skill_packages.py']))
    for stage in ('pre-commit', 'pre-pr', 'pr'):
        plan = selection.plan_selection(load_inventory(), ROOT, stage)
        assert plan.direct == ['modeling-skills', 'skills']
        assert plan.affected == ['modeling-skills', 'packaging', 'release-qualification', 'skills']
        assert not plan.full and not plan.documentation_only


@pytest.mark.parametrize('path', [
    'plugins/continuous-assurance-mcp/skills/design-graph/SKILL.md',
    'plugins/continuous-assurance-mcp/skills/design-graph/references/workspace-setup.md',
    'plugins/continuous-assurance-mcp/skills/design-graph/references/operation.md',
    'plugins/continuous-assurance-mcp/skills/design-graph/agents/openai.yaml',
    'docs/maintainers/test-local-builds.md',
    'src/continuous_assurance/runtime-resources.md',
])
def test_modeling_bundle_selects_distribution_and_wheel_checks(path, monkeypatch):
    from tools.testing import selection
    monkeypatch.setattr(selection, 'changed_paths', lambda *args: ('baseline', [path]))
    plan = selection.plan_selection(load_inventory(), ROOT, 'pre-pr')
    assert {'modeling-skills', 'packaging'} <= set(plan.affected)
    assert not plan.full and not plan.documentation_only


@pytest.mark.parametrize('changed,test_file', [
    ('src/continuous_assurance/cli/__init__.py', 'apps/design-explorer/tests/test_design_explorer_cli.py'),
    ('src/continuous_assurance/cli/__init__.py', 'apps/corpus-mcp/tests/stdio_process_smoke.py'),
    ('src/continuous_assurance/corpus_runtime/workspace.py', 'tests/integration/corpus_cli/test_filesystem_validation.py'),
    ('apps/agent-tools/src/agent_tools/cli.py', 'tests/end_to_end/workspace_preparation/test_command.py'),
    ('apps/agent-tools/src/agent_tools/cli.py', 'tests/end_to_end/runtime_installation/test_runtime_installation.py'),
    ('apps/agent-tools/src/agent_tools/modeler.py', 'tests/end_to_end/runtime_installation/test_runtime_installation.py'),
    ('apps/agent-tools/tests/test_lifecycle_runtime.py', 'apps/design-explorer/tests/test_snapshot_qualification.py'),
    ('apps/agent-tools/src/agent_tools/model_lifecycle/lifecycle.py', 'apps/design-explorer/tests/design_explorer_browser_smoke.py'),
    ('apps/corpus-mcp/src/corpus_mcp/stdio.py', 'tests/integration/packaging/test_corpus_mcp_boundaries.py'),
    ('apps/design-explorer/src/continuous_assurance_design_explorer/runtime.py', 'tests/integration/packaging/test_corpus_mcp_boundaries.py'),
    ('apps/design-explorer/tests/snapshot_browser.mjs', 'apps/design-explorer/tests/design_explorer_browser_smoke.py'),
    ('src/continuous_assurance/corpus_runtime/store.py', 'tests/integration/packaging/test_corpus_mcp_boundaries.py'),
    ('apps/corpus-mcp/src/corpus_mcp/stdio.py', 'apps/corpus-mcp/tests/stdio_process_smoke.py'),
    ('apps/corpus-mcp/src/corpus_mcp/workspace.py', 'apps/design-explorer/tests/test_design_explorer_packaging.py'),
    ('apps/corpus-mcp/src/corpus_mcp/mcp.py', 'apps/corpus-mcp/tests/test_mcp_profiles.py'),
    ('src/continuous_assurance/corpus_snapshots/build.py', 'tests/integration/corpus_cli/test_profile_compilation.py'),
    ('src/continuous_assurance/corpus_snapshots/build.py', 'tests/integration/lenses/test_reconciled_navigation.py'),
    ('src/continuous_assurance/graph_access/service.py', 'tests/integration/graph_access/test_relationship_compilation.py'),
    ('src/continuous_assurance/corpus_lenses/service.py', 'tests/integration/lenses/test_reconciled_navigation.py'),
    ('src/continuous_assurance/graph_access/request_errors.py', 'tests/integration/diagnostics/test_diagnostic_catalog.py'),
    ('src/continuous_assurance/contract_validation/corpus/facet_files.py', 'tests/component/integrity/test_facet_files.py'),
    ('evaluations/system-model/measurement.schema.yaml', 'tests/integration/measurement/test_contracts.py'),
    ('modelers/shared/vocabulary/architecture.md', 'tests/integration/agent_tools/test_prepared_model_workflows.py'),
])
def test_changed_sources_reach_cross_component_and_runtime_input_tests(changed, test_file, monkeypatch):
    from tools.testing import selection
    inventory = load_inventory()
    monkeypatch.setattr(selection, 'changed_paths', lambda *args: ('baseline', [changed]))
    for stage in ('pre-pr', 'pr'):
        plan = selection.plan_selection(inventory, ROOT, stage)
        assert not plan.full
        assert inventory.files[test_file].component in plan.affected
    record = inventory.files[test_file]
    if record.layer == 'unit':
        assert record.component in selection.plan_selection(inventory, ROOT, 'pre-commit').affected


def test_every_bundled_tooling_and_modeler_path_selects_guidance_checks(monkeypatch):
    from tools.testing import selection

    inventory = load_inventory()
    bundle_files = sorted(ROOT.glob('modelers/*/workflows/system-model-construction/guidance-bundles.yaml'))
    assert bundle_files
    paths = set()
    for bundle_file in bundle_files:
        modeler = bundle_file.parents[2].relative_to(ROOT)
        bundles = yaml.safe_load(bundle_file.read_text())
        for stage in bundles['stages'].values():
            paths.update(stage['tooling'])
            paths.update((modeler / name).as_posix() for name in stage.get('modeler', []))
    for path in sorted(paths):
        monkeypatch.setattr(selection, 'changed_paths', lambda *args: ('baseline', [path]))
        for stage in ('pre-commit', 'pre-pr', 'pr'):
            plan = selection.plan_selection(inventory, ROOT, stage)
            assert 'agent-tools' in plan.direct, (path, plan.reasons)
            assert 'measurement' in plan.affected
            assert not plan.full and not plan.documentation_only
    # Changes to the bundle itself must rerun this ownership check as well.
    for bundle_file in bundle_files:
        monkeypatch.setattr(selection, 'changed_paths', lambda *args: (
            'baseline', [bundle_file.relative_to(ROOT).as_posix()]))
        assert {'agent-tools', 'validation'} <= set(selection.plan_selection(inventory, ROOT, 'pre-commit').direct)


@pytest.mark.parametrize('path', [
    'apps/agent-tools/operations.md',
    'apps/agent-tools/operation-flow.mmd',
    'modelers/compact/workflows/system-model-reconciliation/main.md',
    'modelers/compact/workflows/system-model-reconciliation/handoff.template.md',
    'modelers/compact/workflows/system-model-reconciliation/workflow.yaml',
])
def test_inventory_and_reconciliation_guidance_selects_its_consumers(path, monkeypatch):
    from tools.testing import selection
    monkeypatch.setattr(selection, 'changed_paths', lambda *args: ('baseline', [path]))
    for stage in ('pre-commit', 'pre-pr', 'pr'):
        plan = selection.plan_selection(load_inventory(), ROOT, stage)
        assert 'agent-tools' in plan.direct and 'measurement' in plan.affected
        assert not plan.full and not plan.documentation_only


def test_mcp_changes_do_not_select_the_corpus_cli_suite(monkeypatch):
    from tools.testing import selection
    inventory = load_inventory()
    monkeypatch.setattr(selection, 'changed_paths', lambda *args: ('baseline', ['apps/corpus-mcp/src/corpus_mcp/mcp.py']))
    for stage in ('pre-pr', 'pr'):
        plan = selection.plan_selection(inventory, ROOT, stage)
        assert not plan.full
        assert 'corpus-mcp' in plan.affected
        assert 'corpus-cli' not in plan.affected


@pytest.mark.parametrize('suffix', ['schema.yaml', 'py', 'sh', 'json', 'png.py'])
def test_unmapped_executable_or_structured_files_are_not_documentation(suffix, monkeypatch):
    from tools.testing import selection
    monkeypatch.setattr(selection, 'changed_paths', lambda *args: ('baseline', ['modeler-factory/new.' + suffix]))
    assert selection.plan_selection(load_inventory(), ROOT, 'pre-pr').full


@pytest.mark.parametrize('changed', [
    'DEVELOPMENT.md', 'apps/design-explorer/AGENTS.md',
    'src/continuous_assurance/model_workspace/design.md',
    'src/continuous_assurance/corpus_sources/component-design.mmd',
    'apps/corpus-mcp/design/main.md',
    'apps/design-explorer/design/workspace-snapshots.mmd',
    'apps/design-explorer/src/continuous_assurance_design_explorer/features/semantic_areas/design.md',
])
@pytest.mark.parametrize('stage', ['pre-commit', 'pre-pr', 'pr'])
def test_development_and_operating_guides_need_no_runtime_suite(changed, stage, monkeypatch):
    from tools.testing import selection
    monkeypatch.setattr(selection, 'changed_paths', lambda *args: ('baseline', [changed]))
    plan = selection.plan_selection(load_inventory(), ROOT, stage)
    assert plan.documentation_only and not plan.full and not plan.affected
    assert plan.checks == ['git-diff-check'] and plan.expression == ''
    assert plan.reasons == [f'{changed}: documentation; no runtime suite']


@pytest.mark.parametrize('changed', [
    'tests/fixtures/new-example.md',
    'apps/corpus-mcp/tests/fixtures/new-example.md',
    'src/continuous_assurance/corpus_runtime/defaults.md',
    'src/continuous_assurance/model_workspace/template.mmd',
    'apps/design-explorer/src/continuous_assurance_design_explorer/features/semantic_areas/template.md',
    'modelers/detailed/resources/prompt.md',
])
def test_unmapped_markdown_inputs_keep_local_and_hosted_fallback(changed, monkeypatch):
    from tools.testing import selection
    inventory = load_inventory()
    monkeypatch.setattr(selection, 'changed_paths', lambda *args: ('baseline', [changed]))
    for stage, expression in [('pre-pr', 'unit or component'),
                              ('pr', 'unit or component or integration or e2e')]:
        plan = selection.plan_selection(inventory, ROOT, stage)
        assert plan.full and not plan.documentation_only
        assert plan.affected == sorted(inventory.data['components'])
        assert plan.expression == expression


@pytest.mark.parametrize('path,owners', [
    ('contracts/continuous-assurance/model-workspace.md', ['packaging']),
    ('product/design/domain-specification.md', ['packaging']),
    ('product/design/architecture-specification.md', ['areas', 'packaging']),
    ('modelers/compact/semantic-areas/architecture/semantic-model.md', ['areas', 'packaging']),
    ('modelers/compact/qualification/fixtures/parcel-desk/model/architecture/architectural-participants/adapter.md',
     ['areas', 'packaging']),
    ('src/continuous_assurance/model_workspace/lifecycle.py', ['workspace']),
    ('src/continuous_assurance/_tools/visualizers/mermaid/static/diagram.js', ['visualizers']),
])
def test_design_prose_does_not_broaden_a_component_input(path, owners, monkeypatch):
    from tools.testing import selection
    inventory = load_inventory()
    changed = ['src/continuous_assurance/model_workspace/design.md', path]
    monkeypatch.setattr(selection, 'changed_paths', lambda *args: ('baseline', changed))
    plan = selection.plan_selection(inventory, ROOT, 'pr')
    assert plan.direct == owners and plan.affected == sorted(inventory.consumers(set(owners)))
    assert not plan.full and not plan.documentation_only


@pytest.mark.parametrize('changed', [
    'diagram.png',
    'docs/examples/assessment.png',
    'docs/nested/diagram.SVG',
    'modeler-factory/workflows/example.jpg',
    'guidance/images/example.JPEG',
    'docs/images/flow.gif',
    'research/nested/figure.WebP',
    'images/palette.avif',
    'assets/screenshot.bmp',
    'favicon.ico',
    'assets/scan.tif',
    'assets/scan.TIFF',
])
def test_unowned_images_anywhere_need_no_local_runtime_suite(changed, monkeypatch):
    from tools.testing import selection
    inventory = load_inventory()
    monkeypatch.setattr(selection, 'changed_paths', lambda *args: ('baseline', [changed]))
    for stage in ('pre-commit', 'pre-pr', 'pr'):
        plan = selection.plan_selection(inventory, ROOT, stage)
        assert plan.documentation_only and not plan.full and not plan.direct and not plan.affected
        assert plan.checks == ['git-diff-check']
        assert plan.reasons == [f'{changed}: documentation; no runtime suite']


@pytest.mark.parametrize('changed,owner', [
    ('apps/design-explorer/src/continuous_assurance_design_explorer/static/logo.png', 'design-explorer'),
    ('contracts/continuous-assurance/examples/corpus/diagram.svg', 'areas'),
])
def test_image_ownership_retains_component_checks_and_consumers(changed, owner, monkeypatch):
    from tools.testing import selection
    inventory = load_inventory()
    monkeypatch.setattr(selection, 'changed_paths', lambda *args: ('baseline', [changed]))
    plan = selection.plan_selection(inventory, ROOT, 'pre-pr')
    assert not plan.full and plan.direct == [owner]
    assert plan.affected == sorted(inventory.consumers({owner}))
    assert plan.checks
    assert plan.reasons == [f'{changed}: {owner}']


@pytest.mark.parametrize('changed', ['.github/images/diagram.png', 'tools/testing/images/diagram.svg'])
def test_shared_image_inputs_select_all_components_within_pre_pr_layers(changed, monkeypatch):
    from tools.testing import selection
    inventory = load_inventory()
    monkeypatch.setattr(selection, 'changed_paths', lambda *args: ('baseline', [changed]))
    plan = selection.plan_selection(inventory, ROOT, 'pre-pr')
    assert plan.full and plan.affected == sorted(inventory.data['components'])
    assert plan.checks == ['validate-design-explorer-frontend', 'validate-lint', 'validate-types']
    assert plan.reasons == [f'{changed}: shared validation or environment input; select all components']


@pytest.mark.parametrize('patterns', ['["test_*.py"]', '["test_*.py", "*_probe.py"]'])
def test_inventory_uses_configured_pytest_file_patterns(inventory_root, patterns):
    root, data, write = inventory_root
    (root / 'tests/new_probe.py').write_text('def test_ok(): pass\n')
    if 'probe' not in patterns:
        data['components']['a']['tests']['unit'].append('tests/new_probe.py')
        write(data)
    (root / 'pyproject.toml').write_text('[tool.pytest.ini_options]\ntestpaths=["tests"]\npython_files=' + patterns)
    with pytest.raises(SelectionError, match='test-selection.inventory-mismatch'):
        load_inventory(root)


@pytest.mark.parametrize('kind,entry,code', [
    ('serial', 'tests/test_a.py::test_ok', 'invalid-serial'),
    ('smoke', 'tests/test_a.py', 'invalid-smoke'),
    ('smoke', 'tests/test_a.py::', 'invalid-smoke'),
    ('smoke', 'tests/test_a.py::test_ok[one]', 'invalid-smoke'),
    ('smoke', 'tests/missing.py::test_ok', 'unknown-test'),
])
def test_inventory_rejects_incompatible_execution_markers(inventory_root, kind, entry, code):
    root, data, write = inventory_root
    data[kind] = [entry]
    write(data)
    with pytest.raises(SelectionError, match='test-selection.' + code):
        load_inventory(root)


def test_selection_expands_consumers_and_changes_layers_by_checkpoint(git_inventory):
    from tools.testing.selection import plan_selection
    root, _, _, _, base = git_inventory
    (root / 'src/a/a.py').write_text('changed\n')
    inventory = load_inventory(root)
    local = plan_selection(inventory, root, 'pre-commit')
    assert local.direct == ['a'] and local.affected == ['a', 'b'] and not local.full
    assert '(scope_a or scope_b) and (unit or component or checkpoint_baseline)' in local.expression
    assert '(scope_a) and integration' in local.expression
    branch = plan_selection(inventory, root, 'pre-pr', base=base)
    assert branch.expression == '(scope_a or scope_b) and (unit or component)'
    pr = plan_selection(inventory, root, 'pr', base=base)
    assert pr.expression.startswith('unit or component or checkpoint_baseline or smoke or ')
    assert '(scope_a or scope_b) and integration' in pr.expression
    assert '(scope_a) and e2e' in pr.expression
    narrowed = plan_selection(inventory, root, 'component', components=('b',))
    assert narrowed.affected == ['b']
    assert plan_selection(inventory, root, 'main').full


@pytest.mark.parametrize('change', [
    'ruff', 'mixed-source', 'project-config', 'other-package', 'runtime-ruff',
    'lock-mismatch', 'lock-revision', 'dependency-marker', 'invalid-lock',
])
def test_only_a_verified_development_ruff_bump_selects_just_lint(git_inventory, change):
    from tools.testing import __main__ as runner
    from tools.testing.selection import plan_selection

    root, _, _, git, _ = git_inventory
    inventory = load_inventory(root)
    project, lock = root / 'pyproject.toml', root / 'uv.lock'
    project.write_text(project.read_text() + '\n[dependency-groups]\ndev = ["ruff==1.0"]\n')
    lock.write_text(
        '[[package]]\nname = "example"\nsource = {editable = "."}\n'
        + ('dependencies = [{name = "ruff"}]\n' if change == 'runtime-ruff' else '')
        + '[package.dev-dependencies]\ndev = [{name = "ruff"}]\n'
        '[package.metadata.requires-dev]\ndev = [{name = "ruff", specifier = "==1.0"}]\n'
        '[[package]]\nname = "ruff"\nsource = {registry = "example"}\n'
        'version = "1.0"\nsdist = {hash = "old"}\nwheels = [{hash = "old"}]\n'
        '[[package]]\nname = "pytest"\nversion = "9"\nsource = {registry = "example"}\n'
    )
    git('add', '.')
    git('commit', '-m', 'pin development tools')
    base = git('rev-parse', 'HEAD')
    project.write_text(project.read_text().replace('ruff==1.0', 'ruff==1.1'))
    updated = lock.read_text().replace('1.0', '1.1').replace('"old"', '"new"')
    if change == 'mixed-source':
        (root / 'src/a/a.py').write_text('modified\n')
    elif change == 'project-config':
        project.write_text(project.read_text() + '\n[build-system]\nrequires = []\n')
    elif change == 'other-package':
        updated = updated.replace('"9"', '"10"')
    elif change == 'lock-mismatch':
        updated = updated.replace('==1.1', '==1.0')
    elif change == 'lock-revision':
        updated = 'revision = 5\n' + updated
    elif change == 'dependency-marker':
        updated += 'dependencies = [{name = "example", marker = "sys_platform == \'win32\'"}]\n'
    elif change == 'invalid-lock':
        updated += '\n['
    lock.write_text(updated)
    plan = plan_selection(inventory, root, 'pr', base=base)
    if change == 'ruff':
        assert (plan.pr_mode, plan.pr_wheels) == ('lint', 'none')
        assert not plan.documentation_only and not plan.expression
        commands = runner.commands(plan, inventory, workers='2', pytest=['pytest'], extra=[],
                                   shard=None, coverage=False, directory=root)
        assert commands == [(name, ['make', '--no-print-directory', name])
                            for name in ('validate-lint', 'validate-ruff-probe')]
        assert plan_selection(inventory, root, 'pr', base=base, all_tests=True).full
        assert plan_selection(inventory, root, 'main').full
    else:
        assert (plan.pr_mode, plan.pr_wheels) == ('software', 'linux') and plan.full


@pytest.mark.parametrize('paths,mode,wheels', [
    (['README.md'], 'documentation', 'none'),
    (['docs/README.md'], 'documentation', 'none'),
    (['distribution/python-package-description.md'], 'software', 'linux'),
    (['README.md', 'src/continuous_assurance/json_values.py'], 'software', 'linux'),
    (['contracts/continuous-assurance/vocabularies/corpus-diagnostics.yaml'], 'software', 'linux'),
    (['src/continuous_assurance/json_values.py', 'src/continuous_assurance/windows_files.py'], 'software', 'linux'),
    (['src/continuous_assurance/_tools/visualizers/mermaid/renderer.py'], 'software', 'linux'),
    (['apps/agent-tools/tests/test_lifecycle_job_runner.py'], 'software', 'linux'),
    (['modelers/compact/qualification/semantic-cases.md',
      'modelers/compact/semantic-areas/verification/local-methods/tests.md',
      'modelers/compact/workflows/system-model-construction/handoff.template.md'], 'software', 'linux'),
    (['tools/package_backend.py'], 'software', 'linux'),
    (['distribution/opa/release.json'], 'software', 'linux'),
    (['uv.lock'], 'software', 'linux'),
    (['unmapped/input'], 'software', 'linux'),
    (['apps/design-explorer/tests/test_reading_concurrency.py'], 'software', 'none'),
    (['tests/end_to_end/corpus_validation/test_committed_cli.py'], 'software', 'none'),
    (['tests/integration/packaging/test_shell_installer.py'], 'software', 'none'),
    (['tools/construction_measurement/analysis.py'], 'software', 'none'),
    (['tools/corpus_timing/report.py'], 'software', 'none'),
    (['tools/release_qualification/plan.py'], 'software', 'none'),
    (['evaluations/system-model/result.json'], 'software', 'none'),
    (['docs/api/read-and-compile-system-models.md'], 'software', 'none'),
    (['VERSIONS.md'], 'software', 'none'),
    (['tests/component/packaging/test_python_release.py', 'src/continuous_assurance/json_values.py'], 'software', 'linux'),
    (['tools/release_qualification/plan.py', 'install.sh'], 'software', 'linux'),
])
def test_pr_wheels_follow_all_changed_software_inputs(paths, mode, wheels, monkeypatch):
    from tools.testing import selection
    monkeypatch.setattr(selection, 'changed_paths', lambda *args: ('baseline', paths))
    plan = selection.plan_selection(load_inventory(), ROOT, 'pr')
    assert (plan.pr_mode, plan.pr_wheels) == (mode, wheels)


@pytest.mark.parametrize('path', [
    'tools/windows_workflow/model.py', 'tools/windows_workflow/hosts/package-lock.json',
    'tools/verify_windows_wheel.py', 'tools/runtime_install.py',
    'src/continuous_assurance/windows_setup.py', 'src/continuous_assurance/windows_process.py',
    'src/continuous_assurance/windows_private_workspace.py', 'src/continuous_assurance/windows_files.py',
    'src/continuous_assurance/assistant_setup.py', 'src/continuous_assurance/private_workspace.py',
    'src/continuous_assurance/file_boundary.py', 'src/continuous_assurance/setup_transaction.py',
    'install.sh', 'apps/corpus-mcp/src/corpus_mcp/mcp.py',
    'apps/corpus-mcp/src/corpus_mcp/mcp_knowledge.py',
    'apps/corpus-mcp/src/corpus_mcp/queries.py',
    'apps/corpus-mcp/src/corpus_mcp/registry_presentation.py',
    'apps/agent-tools/src/agent_tools/paths.py',
    'apps/design-explorer/src/continuous_assurance_design_explorer/static/shell/launch.js',
    'apps/design-explorer/src/continuous_assurance_design_explorer/resources/continuous-assurance-api.openapi.yaml',
    'apps/design-explorer/src/continuous_assurance_design_explorer/features/semantic_areas/service.py',
    'plugins/continuous-assurance-mcp/skills/design-graph/SKILL.md',
    'modelers/compact/workflows/system-model-maintenance/main.md',
    'modelers/shared/model-lifecycle.md', 'contracts/cli/modeler-doctor.schema.yaml',
    'src/continuous_assurance/source_markdown/positions.py',
    'src/continuous_assurance/corpus_markdown/structural.py',
])
def test_native_adapters_and_installed_host_inputs_select_linux_wheel(path, monkeypatch):
    from tools.testing import selection
    monkeypatch.setattr(selection, 'changed_paths', lambda *args: ('baseline', [path]))
    plan = selection.plan_selection(load_inventory(), ROOT, 'pr')
    assert plan.pr_wheels == 'linux'


def test_wheel_input_inventory_covers_declared_packages_and_resources():
    import tomllib
    from tools.testing.inventory import matches
    config = tomllib.loads((ROOT / 'pyproject.toml').read_text())['tool']['setuptools']
    inputs = load_inventory().data['wheel_inputs']
    directories = config['package-dir']
    for package in config['packages']:
        parts = package.split('.')
        directory = Path(directories.get(parts[0], directories['']))
        suffix = parts[1:] if parts[0] in directories else parts
        # The build command deliberately keeps the resource namespace data-only.
        patterns = [] if package == 'continuous_assurance_resources' else ['*.py']
        patterns += config['package-data'].get(package, [])
        for pattern in patterns:
            for path in (ROOT / directory.joinpath(*suffix)).glob(pattern):
                if path.is_file():
                    assert matches(path.relative_to(ROOT).as_posix(), inputs), path


@pytest.mark.parametrize('kind', ['unknown', 'shared', 'missing-base'])
def test_uncertain_or_cross_cutting_changes_select_full_scope_within_checkpoint_limits(git_inventory, kind):
    from tools.testing.selection import plan_selection
    root, _, _, _, base = git_inventory
    (root / 'docs').mkdir()
    (root / 'docs/example.md').write_text('explanation\n')
    if kind == 'unknown': (root / 'unknown.txt').write_text('new')
    elif kind == 'shared':
        p = root / 'pyproject.toml'; p.write_text(p.read_text() + '\n# changed\n')
    else: base = 'unavailable-ref'
    inventory = load_inventory(root)
    pr = plan_selection(inventory, root, 'pr', base=base)
    assert pr.full and pr.pr_wheels == 'linux'
    plan = plan_selection(inventory, root, 'pre-pr', base=base)
    assert plan.full and plan.affected == ['a', 'b'] and plan.reasons
    assert plan.expression == 'unit or component'
    assert not plan.documentation_only


@pytest.mark.parametrize('stage', ['pre-commit', 'pre-pr', 'pr'])
def test_documentation_only_has_no_runtime_selection_but_explicit_requests_broaden_it(git_inventory, stage):
    from tools.testing.selection import plan_selection
    root, _, _, _, base = git_inventory
    (root / 'docs').mkdir()
    (root / 'docs/example.md').write_text('explanation')
    inventory = load_inventory(root)
    plan = plan_selection(inventory, root, stage, base=base)
    assert plan.documentation_only and not plan.affected and not plan.full
    assert plan.checks == ['git-diff-check']
    for options in ({'components': ('a',)}, {'all_tests': True}):
        broader = plan_selection(inventory, root, stage, base=base, **options)
        assert broader.affected == ['a', 'b'] and not broader.documentation_only
        if stage == 'pr':
            assert broader.pr_wheels == 'linux'
        if stage == 'pre-pr' and options.get('all_tests'):
            assert broader.expression == 'unit or component'


def test_documentation_does_not_suppress_machine_inputs_or_mixed_changes(monkeypatch):
    from tools.testing import selection
    inventory = load_inventory()
    for path, owner in [
        ('product/design/architecture-specification.md', 'areas'),
        ('apps/corpus-mcp/src/corpus_mcp/mcp.py', 'corpus-mcp'),
    ]:
        monkeypatch.setattr(selection, 'changed_paths', lambda *args: (
            'baseline', ['DEVELOPMENT.md', path]))
        plan = selection.plan_selection(inventory, ROOT, 'pr')
        assert owner in plan.affected and not plan.documentation_only
        assert plan.expression.startswith('unit or component or checkpoint_baseline or smoke or ')


@pytest.mark.parametrize('change', ['delete', 'rename', 'symlink'])
def test_structural_changes_to_bundled_modeler_text_select_software_checks(git_inventory, change):
    from tools.testing.selection import plan_selection

    root, _, _, git, _ = git_inventory
    path = root / 'modelers/compact/methodology/main.md'
    path.parent.mkdir(parents=True)
    path.write_text('Mandatory construction guidance.\n')
    git('add', '.')
    git('commit', '-m', 'bundled modeler guidance')
    base = git('rev-parse', 'HEAD')
    if change == 'rename':
        path.rename(path.with_name('renamed.md'))
    else:
        path.unlink()
        if change == 'symlink':
            path.symlink_to('missing.md')

    plan = plan_selection(load_inventory(), root, 'pr', base=base)
    assert not plan.documentation_only
    assert 'agent-tools' in plan.direct and 'measurement' in plan.affected
    assert plan.expression and plan.checks == ['validate-design-explorer-frontend', 'validate-lint', 'validate-schemas', 'validate-types', 'validate-versions']


def test_main_keeps_full_validation_after_documentation_changes(git_inventory):
    from tools.testing.selection import plan_selection
    root, _, _, _, _ = git_inventory
    (root / 'docs').mkdir()
    (root / 'docs/example.md').write_text('explanation\n')
    plan = plan_selection(load_inventory(root), root, 'main')
    assert plan.full and not plan.documentation_only
    assert plan.affected == ['a', 'b'] and plan.expression == 'unit or component or integration or e2e'


@pytest.mark.parametrize('args,code', [
    ({'stage': 'invalid'}, 'invalid-stage'),
    ({'stage': 'component'}, 'missing-component'),
    ({'stage': 'component', 'components': ('missing',)}, 'unknown-component'),
])
def test_invalid_selection_requests_fail_with_diagnostics(git_inventory, args, code):
    from tools.testing.selection import plan_selection
    root = git_inventory[0]
    with pytest.raises(SelectionError, match=code): plan_selection(load_inventory(root), root, **args)


def test_area_impact_uses_manifests_and_rejects_incomplete_dependency_graphs(tmp_path):
    from tools.testing.selection import area_consumers
    def area(name, targets):
        path = tmp_path / 'semantic-areas' / name / 'manifest.yaml'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(yaml.safe_dump({'id': 'area:' + name, 'dependencies': [{'target': 'area:' + n} for n in targets]}))
    area('a', [])
    area('b', ['a'])
    area('c', ['b'])
    assert area_consumers(tmp_path, ['semantic-areas/a/model.md']) == ['area:a', 'area:b', 'area:c']
    for changed in ['semantic-areas/missing/model.md']:
        with pytest.raises(SelectionError, match='area-impact'): area_consumers(tmp_path, [changed])
    area('a', ['c'])
    with pytest.raises(SelectionError, match='area-impact'): area_consumers(tmp_path, ['semantic-areas/a/model.md'])
    area('a', ['missing'])
    with pytest.raises(SelectionError, match='area-impact'): area_consumers(tmp_path, ['semantic-areas/a/model.md'])


@pytest.mark.parametrize('arguments,environment,code', [
    (['--shard', '2/2'], {}, 'invalid-shard'),
    ([], {'TEST_LANE': 'parallel'}, 'local-lane'),
    (['--stage', 'main'], {'TEST_LANE': 'unknown'}, 'invalid-lane'),
    (['--stage', 'pre-pr', '--lane', 'serial'], {}, 'local-lane'),
    (['--stage', 'main', '--lane', 'journey', '--shard', '0/2'], {}, 'invalid-lane'),
    (['--stage', 'routine', '--lane', 'parallel'], {}, 'invalid-lane'),
    ([], {'PYTEST_WORKERS': 'auto'}, 'invalid-workers'),
    ([], {'PYTEST_ARGS': '-k selected'}, 'checkpoint-filter'),
    (['--shard', '0/2'], {}, 'local-shard'),
    (['--stage', 'pre-pr'], {'TEST_SHARD': '1/2'}, 'local-shard'),
])
def test_checkpoint_rejects_accidental_filters_and_invalid_execution_options(arguments, environment, code, monkeypatch, capsys):
    from tools.testing.__main__ import main
    for name in ('PYTEST_WORKERS','PYTEST_ARGS','TEST_SHARD', 'TEST_LANE'): monkeypatch.delenv(name, raising=False)
    for name, value in environment.items(): monkeypatch.setenv(name, value)
    assert main(arguments) == 2
    assert code in capsys.readouterr().err


@pytest.mark.parametrize('options', ['-m serial', '-mserial', '-xm serial', '-vm serial', '-qxm serial',
                                   '-lm serial', '--ignore=tests', '--deselect=tests/test_a.py::test_ok'])
def test_investigation_cannot_replace_lane_markers_or_exclude_paths(options, monkeypatch, capsys):
    from tools.testing.__main__ import main
    for name in ('PYTEST_WORKERS', 'TEST_SHARD', 'TEST_LANE'): monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv('PYTEST_ARGS', options)
    assert main(['--stage', 'component', '--component', 'design-explorer']) == 2
    assert 'test-selection.checkpoint-filter' in capsys.readouterr().err


def test_invalid_git_repository_is_not_successful_empty_validation(inventory_root, monkeypatch, capsys):
    from tools.testing import __main__ as runner
    for name in ('PYTEST_WORKERS', 'PYTEST_ARGS', 'TEST_SHARD', 'TEST_LANE'): monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(runner, 'ROOT', inventory_root[0])
    assert runner.main(['--stage', 'main']) == 2
    assert 'test-selection.git-input' in capsys.readouterr().err


def test_plan_exposes_ci_partition_without_running_checks(git_inventory, monkeypatch, capsys):
    import json
    from tools.testing import __main__ as runner
    root, _, _, _, base = git_inventory
    monkeypatch.setattr(runner, 'ROOT', root)
    monkeypatch.delenv('TEST_LANE', raising=False)
    monkeypatch.setenv('TEST_SHARD', '1/2')
    monkeypatch.setenv('PYTEST_WORKERS', '2')
    monkeypatch.delenv('PYTEST_ARGS', raising=False)
    assert runner.main(['--stage', 'pr', '--base', base, '--plan']) == 0
    plan = json.loads(capsys.readouterr().out)
    assert plan['shard'] == '1/2' and plan['workers'] == '2' and plan['lane'] == 'parallel'
    assert not (root / '.validation-reports').exists()


@pytest.mark.parametrize('fault', [None, 'missing-parallel', 'missing-serial', 'missing-journey',
                                  'duplicate', 'stage', 'coverage-disabled', 'revision', 'run', 'attempt',
                                  'failed', 'data', 'overlap', 'wrong-session'])
def test_complete_coverage_requires_all_fixed_partitions(tmp_path, fault):
    import json
    from tools.testing.coverage_report import shard_files
    partitions = [('parallel', '0/2'), ('parallel', '1/2'), ('serial', None), ('journey', None)]
    expected = []
    for i, (lane, shard) in enumerate(partitions):
        folder = tmp_path / str(i)
        folder.mkdir()
        if fault == 'missing-' + lane and (lane != 'parallel' or i == 1): continue
        report = {'stage': 'main', 'lane': lane, 'shard': shard,
                  'revision': 'abc', 'ci_run': '123', 'ci_attempt': '1',
                  'outcome': 'pass', 'full': True, 'coverage': True,
                  'commands': [{'name': lane}]}
        if i == 1:
            if fault == 'duplicate': report['shard'] = '0/2'
            if fault == 'stage': report['stage'] = 'pr'
            if fault == 'coverage-disabled': report['coverage'] = False
            if fault == 'revision': report['revision'] = 'other'
            if fault == 'run': report['ci_run'] = 'other'
            if fault == 'attempt': report['ci_attempt'] = '2'
            if fault == 'failed': report['outcome'] = 'fail'
            if fault == 'overlap': report['commands'].append({'name': 'serial'})
            if fault == 'wrong-session': report['commands'] = [{'name': 'journey'}]
        (folder / 'result.json').write_text(json.dumps(report))
        if fault != 'data' or i != 1: (folder / '.coverage').write_text('fixture')
        expected.append(folder / '.coverage')
    if fault:
        with pytest.raises(SelectionError, match='incomplete-coverage'):
            shard_files(tmp_path, 2, revision='abc', run='123', attempt='1')
    else:
        assert shard_files(tmp_path, 2, revision='abc', run='123', attempt='1') == expected


@pytest.mark.parametrize('retry', ['coverage-only', 'failed-partition', 'latest-failed'])
@pytest.mark.parametrize('lane', ['parallel', 'serial', 'journey'])
def test_coverage_reuses_successful_partitions_but_never_hides_latest_failure(tmp_path, retry, lane):
    import json
    from tools.testing.coverage_report import shard_files
    def evidence(category, attempt, outcome):
        # Distinct artifacts can contain the same runner-local session name.
        folder = tmp_path / f'validation-{category}-attempt-{attempt}' / 'main-12345678'
        folder.mkdir(parents=True)
        (folder / 'result.json').write_text(json.dumps({
            'stage': 'main', 'lane': category, 'shard': '0/1' if category == 'parallel' else None,
            'revision': 'abc', 'ci_run': '123', 'ci_attempt': str(attempt),
            'outcome': outcome, 'full': True, 'coverage': True, 'commands': [{'name': category}],
        }))
        data = folder / '.coverage'
        data.write_text('fixture')
        return data
    expected = {category: evidence(category, 1, 'fail' if category == lane and retry == 'failed-partition' else 'pass')
                for category in ('parallel', 'serial', 'journey')}
    if retry != 'coverage-only':
        expected[lane] = evidence(lane, 2, 'fail' if retry == 'latest-failed' else 'pass')
    if retry == 'latest-failed':
        with pytest.raises(SelectionError, match='incomplete-coverage: failed latest attempt'):
            shard_files(tmp_path, 1, revision='abc', run='123', attempt='2')
    else:
        assert shard_files(tmp_path, 1, revision='abc', run='123', attempt='2') == list(expected.values())


@pytest.mark.parametrize('attempt', ['', 'invalid', '0'])
def test_coverage_requires_a_positive_current_attempt(tmp_path, attempt):
    from tools.testing.coverage_report import shard_files
    with pytest.raises(SelectionError, match='test-selection.incomplete-coverage'):
        shard_files(tmp_path, 2, revision='abc', run='123', attempt=attempt)


def test_area_impact_does_not_merge_different_modelers_with_the_same_area_ids(tmp_path):
    from tools.testing.selection import area_consumers

    for modeler, name, targets in [('compact', 'a', []), ('compact', 'b', ['a']), ('detailed', 'a', ['a'])]:
        path = tmp_path / 'modelers' / modeler / 'semantic-areas' / name / 'manifest.yaml'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(yaml.safe_dump({'id': 'area:' + name,
                                       'dependencies': [{'target': 'area:' + target} for target in targets]}))
    assert area_consumers(tmp_path, ['modelers/compact/semantic-areas/a/model.md']) == ['area:a', 'area:b']
    with pytest.raises(SelectionError, match='area-impact'):
        area_consumers(tmp_path, ['modelers/detailed/semantic-areas/a/model.md'])


@pytest.mark.parametrize("path,full", [
    ("distribution/opa/release.json", True),
    ("distribution/opa/THIRD-PARTY-NOTICES.txt", False),
])
def test_opa_pin_qualifies_all_consumers_but_notices_retain_packaging_scope(path, full, monkeypatch):
    from tools.testing import selection
    monkeypatch.setattr(selection, "changed_paths", lambda *args: ("baseline", [path]))
    for stage in ("pre-commit", "pre-pr", "pr"):
        plan = selection.plan_selection(load_inventory(), ROOT, stage)
        assert plan.full == full
        assert "packaging" in plan.affected
        assert not plan.documentation_only


@pytest.mark.parametrize('declared', ['unit', 'component', 'integration', 'e2e'])
def test_inventory_layer_must_agree_with_shared_directory(inventory_root, declared):
    root, data, write = inventory_root
    target = root / 'tests/unit/a/test_a.py'
    target.parent.mkdir(parents=True)
    (root / 'tests/test_a.py').rename(target)
    data['components']['a']['tests']['unit'] = []
    data['components']['a']['tests'][declared] = ['tests/unit/a/test_a.py']
    write(data)
    if declared == 'unit':
        assert load_inventory(root).files['tests/unit/a/test_a.py'].layer == 'unit'
    else:
        with pytest.raises(SelectionError, match='directory-layer'): load_inventory(root)


@pytest.mark.parametrize('fault', ['wrong-layer', 'serial'])
def test_journey_inventory_requires_parallel_safe_end_to_end_suite(inventory_root, fault):
    root, data, write = inventory_root
    data['journey'] = ['tests/test_a.py']
    if fault == 'serial':
        data['components']['a']['tests']['e2e'] = data['components']['a']['tests'].pop('unit')
        data['components']['a']['tests']['unit'] = []
        data['serial'] = ['tests/test_a.py']
    write(data)
    with pytest.raises(SelectionError, match='invalid-journey'): load_inventory(root)


def test_application_changes_select_consumers_without_the_old_dependency_cycle(monkeypatch):
    from tools.testing import selection
    inventory = load_inventory()
    monkeypatch.setattr(selection, 'changed_paths', lambda *args: ('baseline', ['apps/design-explorer/src/continuous_assurance_design_explorer/runtime.py']))
    plan = selection.plan_selection(inventory, ROOT, 'pre-pr')
    assert 'design-explorer' in plan.affected and 'packaging' in plan.affected
    assert 'agent-tools' not in plan.affected and 'measurement' not in plan.affected
    monkeypatch.setattr(selection, 'changed_paths', lambda *args: ('baseline', ['apps/agent-tools/src/agent_tools/model_lifecycle/lifecycle.py']))
    plan = selection.plan_selection(inventory, ROOT, 'pre-pr')
    assert {'agent-tools', 'design-explorer', 'corpus-mcp', 'measurement'} <= set(plan.affected)


@pytest.mark.parametrize("changed", ["VERSIONS.md", "tools/version_inventory.template.md", "tools/version_inventory.py"])
def test_version_guide_inputs_select_validation(changed, monkeypatch):
    from tools.testing import selection

    monkeypatch.setattr(selection, "changed_paths", lambda *args: ("baseline", [changed]))
    for stage in ("pre-commit", "pre-pr", "pr"):
        plan = selection.plan_selection(load_inventory(), ROOT, stage)
        assert "version-inventory" in plan.direct
        assert not plan.documentation_only
        assert ("validate-versions" in plan.checks) == (stage != "pre-pr")
