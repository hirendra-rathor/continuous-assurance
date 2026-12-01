"""Expose inventory classifications as ordinary pytest markers before filtering."""

from pathlib import Path
import hashlib

import pytest
from tools.testing.inventory import ROOT, LAYERS, SelectionError, component_marker, directory_layer, load_inventory


def pytest_addoption(parser):
    group = parser.getgroup('repository validation')
    group.addoption('--changed-test', action='append', default=[], help='Include this changed test file in checkpoint selection.')
    group.addoption('--validation-shard', help='Run deterministic shard INDEX/COUNT (zero-based).')


def pytest_configure(config):
    for marker in sorted(LAYERS | {'serial', 'journey', 'smoke', 'changed_test'}):
        config.addinivalue_line('markers', f'{marker}: repository test classification; see tools/testing/design.md')
    config.addinivalue_line('markers', 'contract: checks a declared exchange, record, vocabulary, or compatibility rule')
    config.addinivalue_line('markers', 'checkpoint_baseline: run this broader check at the unit and component cadence')
    try:
        inventory = load_inventory()
    except SelectionError as exc:
        raise pytest.UsageError(str(exc)) from exc
    config._validation_inventory = inventory
    config._validation_collected_files = set()
    shard = config.getoption('--validation-shard')
    config._validation_shard = None
    if shard:
        try:
            index, count = map(int, shard.split('/'))
            if not 0 <= index < count:
                raise ValueError
        except ValueError as exc:
            raise pytest.UsageError('test-selection.invalid-shard: use INDEX/COUNT with 0 <= INDEX < COUNT') from exc
        config._validation_shard = (index, count)
    for name in inventory.data['components']:
        config.addinivalue_line('markers', f'{component_marker(name)}: tests owned by {name}')


def pytest_collectstart(collector):
    if isinstance(collector, pytest.Module):
        collector.config._validation_collected_files.add(Path(collector.path).resolve())


@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(config, items):
    inventory = config._validation_inventory
    errors, smoke = [], set()
    for item in items:
        try:
            path = Path(item.path).resolve().relative_to(ROOT).as_posix()
        except ValueError:
            # Temporary suites used to qualify pytest/coverage have independent configuration.
            continue
        record = inventory.files.get(path)
        if record is None:
            errors.append(f'test-selection.unclassified-test: {path}')
            continue
        layers = {mark.name for mark in item.iter_markers() if mark.name in LAYERS}
        if len(layers) > 1:
            errors.append(f'test-selection.conflicting-layers: {item.nodeid}')
            continue
        declared = directory_layer(path)
        if declared is not None and layers and layers != {declared}:
            errors.append(f'test-selection.directory-layer: {item.nodeid} is in {declared}, marked {sorted(layers)}')
            continue
        if not layers:
            item.add_marker(getattr(pytest.mark, record.layer))
        item.add_marker(getattr(pytest.mark, component_marker(record.component)))
        if path in inventory.data['serial']:
            item.add_marker(pytest.mark.serial)
        if path in inventory.data['journey']:
            item.add_marker(pytest.mark.journey)
        if item.get_closest_marker('journey') and item.get_closest_marker('serial'):
            errors.append(f'test-selection.conflicting-lanes: {item.nodeid}')
        if item.get_closest_marker('journey') and (layers or {record.layer}) != {'e2e'}:
            errors.append(f'test-selection.invalid-journey: {item.nodeid} must be an e2e case')
        node = path + '::' + item.nodeid.split('::', 1)[1].split('[', 1)[0]
        if node in inventory.data['smoke']:
            item.add_marker(pytest.mark.smoke)
            smoke.add(node)
        if path in config.getoption('--changed-test'):
            item.add_marker(pytest.mark.changed_test)
    # Explicit node selection need not include the other smoke cases in that file.
    # Directory and whole-file selections must still match every declared smoke.
    complete_paths = {path for path in config._validation_collected_files if any(
        '::' not in arg and path.is_relative_to(Path(config.invocation_params.dir / arg).resolve())
        for arg in config.args)}
    for node in sorted(set(inventory.data['smoke']) - smoke):
        if ROOT / node.split('::')[0] in complete_paths:
            errors.append(f'test-selection.stale-smoke: {node}')
    if errors:
        # A collection report crosses the xdist worker boundary; UsageError from
        # this hook is otherwise reduced to a worker-crash assertion by xdist.
        config.hook.pytest_collectreport(report=pytest.CollectReport(
            nodeid='repository test selection', outcome='failed', longrepr='\n'.join(errors), result=[]))
        items.clear()
        return
    # Start the workflow journey immediately in local full selections, so its
    # duration overlaps the other workers instead of becoming a late tail.
    items.sort(key=lambda item: item.get_closest_marker('journey') is None)
    if config._validation_shard:
        index, count = config._validation_shard
        kept, omitted = [], []
        for item in items:
            number = int(hashlib.sha256(item.nodeid.encode()).hexdigest(), 16) % count
            (kept if number == index else omitted).append(item)
        items[:] = kept
        config.hook.pytest_deselected(items=omitted)
