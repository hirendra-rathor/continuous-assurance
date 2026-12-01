"""Load and validate the single component/test inventory before selecting checks."""

from __future__ import annotations

from dataclasses import dataclass
from fnmatch import fnmatchcase
from pathlib import Path
import tomllib

from jsonschema import Draft202012Validator
from continuous_assurance.yaml_loader import load_yaml, YamlLoadError

ROOT = Path(__file__).resolve().parents[2]
LAYERS = frozenset(('unit', 'component', 'integration', 'e2e'))


class SelectionError(ValueError):
    """A selection cannot establish its inputs or complete test ownership."""


@dataclass(frozen=True)
class TestFile:
    component: str
    layer: str


@dataclass
class Inventory:
    data: dict
    files: dict[str, TestFile]

    def consumers(self, components: set[str]) -> set[str]:
        result = set(components)
        while True:
            expanded = result | {name for name, item in self.data['components'].items()
                                 if result.intersection(item['depends_on'])}
            if expanded == result:
                return result
            result = expanded


def matches(path: str, patterns: list[str]) -> bool:
    return any(fnmatchcase(path, pattern) for pattern in patterns)


def directory_layer(path: str) -> str | None:
    """Shared directories declare the layer; flat application suites use the inventory."""
    parts = Path(path).parts
    if len(parts) > 2 and parts[0] == 'tests':
        return {'unit': 'unit', 'component': 'component', 'integration': 'integration',
                'end_to_end': 'e2e'}.get(parts[1])
    return None


def load_inventory(root: Path = ROOT) -> Inventory:
    """Fail fast on unusable configuration, then on missing or ambiguous ownership."""
    try:
        data = load_yaml(root / 'tools/testing/suites.yaml')
        schema = load_yaml(root / 'tools/testing/suites.schema.yaml')
        Draft202012Validator.check_schema(schema)
        errors = sorted(Draft202012Validator(schema).iter_errors(data), key=lambda e: str(e.path))
        if errors:
            raise SelectionError(f'test-selection.invalid-config: {errors[0].message}')
        options = tomllib.loads((root / 'pyproject.toml').read_text())['tool']['pytest']['ini_options']
    except (OSError, YamlLoadError, KeyError, tomllib.TOMLDecodeError) as exc:
        raise SelectionError(f'test-selection.invalid-config: {exc}') from exc
    components = data['components']
    for component in components.values():
        for dependency in component['depends_on']:
            if dependency not in components:
                raise SelectionError(f'test-selection.unknown-component: {dependency}')
    files = {}
    for name, component in components.items():
        for layer, paths in component['tests'].items():
            for path in paths:
                if path in files:
                    raise SelectionError(f'test-selection.duplicate-owner: {path}')
                declared = directory_layer(path)
                if declared is not None and declared != layer:
                    raise SelectionError(f'test-selection.directory-layer: {path} is {declared}, inventory declares {layer}')
                files[path] = TestFile(name, layer)
    discovered = {path.relative_to(root).as_posix()
                  for folder in options['testpaths'] for path in (root / folder).rglob('*.py')
                  if matches(path.name, options.get('python_files', ['test_*.py', '*_test.py']))}
    if discovered != files.keys():
        raise SelectionError('test-selection.inventory-mismatch: '
                             f'unclassified={sorted(discovered - files.keys())}; '
                             f'missing={sorted(files.keys() - discovered)}')
    for kind in ('serial', 'journey', 'smoke'):
        for path in data[kind]:
            parts = path.split('::')
            if (kind in ('serial', 'journey') and len(parts) != 1) or (kind == 'smoke' and
                    (len(parts) < 2 or not all(parts) or '[' in path)):
                raise SelectionError(f'test-selection.invalid-{kind}: {path}')
            if parts[0] not in files:
                raise SelectionError(f'test-selection.unknown-test: {path}')
    for path in data['journey']:
        if files[path].layer != 'e2e' or path in data['serial']:
            raise SelectionError(f'test-selection.invalid-journey: {path} must be an e2e suite outside the serial lane')
    for check in data['checks'].values():
        for component in check['components']:
            if component not in components:
                raise SelectionError(f'test-selection.unknown-component: {component}')
    return Inventory(data, files)


def component_marker(name: str) -> str:
    return 'scope_' + name.replace('-', '_')
