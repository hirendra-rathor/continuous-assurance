"""Derive checkpoint scope from Git paths and declared component consumers."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
import subprocess

from tools.testing.inventory import Inventory, SelectionError, component_marker, matches
from tools.testing.ruff_update import only_ruff_version_changed
from continuous_assurance.yaml_loader import load_yaml, YamlLoadError

STAGES = ('pre-commit', 'pre-pr', 'pr', 'main', 'component', 'routine', 'sequential')
CHECKPOINTS = frozenset(('pre-commit', 'pre-pr', 'pr', 'main'))
LOCAL_LAYERS = 'unit or component'
BASELINE = f'{LOCAL_LAYERS} or checkpoint_baseline'


@dataclass
class Plan:
    stage: str
    revision: str
    comparison: str | None
    changed: list[str]
    direct: list[str]
    affected: list[str]
    reasons: list[str]
    expression: str
    checks: list[str]
    full: bool
    documentation_only: bool
    pr_mode: str | None = None
    pr_wheels: str | None = None

    def as_dict(self):
        return asdict(self)


def git(root: Path, *args: str) -> str:
    result = subprocess.run(['git', *args], cwd=root, capture_output=True, text=True)
    if result.returncode:
        raise SelectionError(f'test-selection.git-input: {result.stderr.strip()}')
    return result.stdout.strip('\n')


def changed_paths(root: Path, base: str | None, branch: bool) -> tuple[str, list[str]]:
    reference = base or ('origin/main' if branch else 'HEAD')
    resolved = git(root, 'rev-parse', '--verify', '--end-of-options', reference + '^{commit}')
    comparison = git(root, 'merge-base', 'HEAD', resolved) if branch else resolved
    # Disabling rename detection retains both old and new paths. Comparing with
    # the working tree includes staged and unstaged changes; add untracked files.
    paths = git(root, 'diff', '--name-only', '-z', '--no-renames', comparison, '--').split('\0')
    paths += git(root, 'ls-files', '--others', '--exclude-standard', '-z').split('\0')
    return comparison, sorted(set(paths) - {''})


def area_consumers(root: Path, changed: list[str]) -> list[str]:
    """Use existing area manifests; missing or cyclic information widens selection."""
    groups: dict[Path, set[str]] = {}
    for path in changed:
        parts = Path(path).parts
        if len(parts) > 4 and parts[0] == 'modelers' and parts[2] == 'semantic-areas':
            groups.setdefault(root.joinpath(*parts[:3]), set()).add(parts[3])
        elif len(parts) > 2 and parts[0] == 'semantic-areas':
            # Deleted pre-package paths still contribute to relocation checks.
            groups.setdefault(root / 'semantic-areas', set()).add(parts[1])
    return sorted({identity for directory, names in groups.items()
                   for identity in _area_dependents(directory, names)})


def _area_dependents(directory: Path, changed_dirs: set[str]) -> list[str]:
    """Expand one area supply without crossing modeler package boundaries."""
    dependencies, names = {}, {}
    try:
        for path in sorted(directory.glob('*/manifest.yaml')):
            manifest = load_yaml(path)
            identity = manifest['id']
            if identity in dependencies:
                raise ValueError('duplicate area identity')
            dependencies[identity] = {item['target'] for item in manifest['dependencies']}
            names[path.parent.name] = identity
        if not changed_dirs <= names.keys():
            raise ValueError('changed area has no current manifest')
        visited, active = set(), set()
        def visit(identity):
            if identity not in dependencies or identity in active:
                raise ValueError('missing or cyclic area dependency')
            if identity not in visited:
                active.add(identity)
                for target in dependencies[identity]: visit(target)
                active.remove(identity)
                visited.add(identity)
        for identity in dependencies: visit(identity)
    except (OSError, YamlLoadError, KeyError, TypeError, ValueError) as exc:
        raise SelectionError(f'test-selection.area-impact: {exc}') from exc
    affected = {names[name] for name in changed_dirs}
    while True:
        expanded = affected | {name for name, targets in dependencies.items() if affected & targets}
        if expanded == affected:
            return sorted(affected)
        affected = expanded


def disjunction(components: set[str]) -> str:
    return '(' + ' or '.join(component_marker(name) for name in sorted(components)) + ')' if components else 'changed_test'


def _ruff_update(root: Path, comparison: str) -> bool:
    try:
        return only_ruff_version_changed(
            git(root, 'show', f'{comparison}:pyproject.toml'), git(root, 'show', f'{comparison}:uv.lock'),
            (root / 'pyproject.toml').read_text(encoding='utf-8'), (root / 'uv.lock').read_text(encoding='utf-8'),
        )
    except (OSError, UnicodeError, SelectionError):
        return False


def plan_selection(inventory: Inventory, root: Path, stage: str, *, base: str | None = None,
                   components: tuple[str, ...] = (), all_tests: bool = False) -> Plan:
    if stage not in STAGES:
        raise SelectionError(f'test-selection.invalid-stage: {stage}')
    unknown = set(components) - inventory.data['components'].keys()
    if unknown:
        raise SelectionError(f'test-selection.unknown-component: {sorted(unknown)}')
    revision = git(root, 'rev-parse', 'HEAD')
    direct, changed, reasons, comparison = set(components), [], [], None
    wheel_inputs = bool(components)
    full = all_tests or stage in ('main', 'routine', 'sequential')
    if stage in ('pre-commit', 'pre-pr', 'pr'):
        try:
            comparison, changed = changed_paths(root, base, stage != 'pre-commit')
        except SelectionError as exc:
            full = True
            reasons.append(f'Full selection because the comparison is unavailable: {exc}')
        if (stage == 'pr' and comparison and not components and not full
                and set(changed) == {'pyproject.toml', 'uv.lock'} and _ruff_update(root, comparison)):
            return Plan(stage, revision, comparison, changed, [], [], ['Only the locked development Ruff release changed'],
                        '', ['validate-lint', 'validate-ruff-probe'], False, False, 'lint', 'none')
        for path in changed:
            owners = {name for name, item in inventory.data['components'].items()
                      if matches(path, item['sources'])}
            if path in inventory.files:
                owners.add(inventory.files[path].component)
            direct.update(owners)
            if matches(path, inventory.data['broad_changes']):
                full = True
                reasons.append(f'{path}: shared validation or environment input; select all components')
            elif owners:
                reasons.append(f'{path}: {", ".join(sorted(owners))}')
                if stage == 'pr' and matches(path, inventory.data['wheel_inputs']):
                    wheel_inputs = True
            elif not matches(path, inventory.data['documentation']):
                full = True
                reasons.append(f'{path}: unmapped input; select all components')
            else:
                reasons.append(f'{path}: documentation; no runtime suite')
        try:
            areas = area_consumers(root, changed)
            if areas:
                reasons.append('Area dependency impact: ' + ', '.join(areas) + '; shared area suites cover all areas')
        except SelectionError as exc:
            full = True
            reasons.append(str(exc) + '; select all components')
    if stage == 'component' and not components and not full:
        raise SelectionError('test-selection.missing-component: name a component or use --all')
    affected = inventory.consumers(direct) if stage != 'component' else direct
    if full:
        affected = set(inventory.data['components'])
    documentation_only = bool(changed) and not full and not affected
    scope = disjunction(affected)
    if documentation_only:
        expression = ''
    elif stage == 'pre-pr':
        # Changed test files already contribute their owner. Apply the same
        # layer limit to them, optional baseline cases, and full-scope fallbacks.
        expression = LOCAL_LAYERS if full else f'{scope} and ({LOCAL_LAYERS})'
    elif full:
        expression = 'unit or component or integration or e2e'
    elif stage == 'pre-commit':
        expression = f'({scope} and ({BASELINE})) or ({disjunction(direct)} and integration) or changed_test'
    elif stage == 'pr':
        e2e_owners = direct | (affected & {'packaging'})
        expression = (f'{BASELINE} or smoke or ({scope} and integration) '
                      f'or ({disjunction(e2e_owners)} and e2e) or changed_test')
    else:
        expression = f'{scope} or changed_test'
    checks = [item['target'] for item in inventory.data['checks'].values()
              if stage != 'pre-pr' or item['layer'] in ('unit', 'component', 'static')
              if full or set(item['components']) & affected or stage == 'pr'
              or item.get('checkpoints', False) and stage in CHECKPOINTS]
    if documentation_only:
        checks = ['git-diff-check']
    elif stage in ('routine', 'sequential'):
        checks = []
    pr_mode = pr_wheels = None
    if stage == 'pr':
        if documentation_only:
            pr_mode, pr_wheels = 'documentation', 'none'
        else:
            pr_mode = 'software'
            pr_wheels = 'linux' if full or wheel_inputs else 'none'
    return Plan(stage, revision, comparison, changed, sorted(direct), sorted(affected), reasons,
                expression, sorted(set(checks)), full, documentation_only, pr_mode, pr_wheels)
