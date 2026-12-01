"""Provide temporary suite inventories and Git history for planner and runner tests."""

import shutil

import pytest
import yaml

from tools.testing.inventory import ROOT


@pytest.fixture
def inventory_root(tmp_path):
    (tmp_path / 'tools/testing').mkdir(parents=True)
    shutil.copy(ROOT / 'tools/testing/suites.schema.yaml', tmp_path / 'tools/testing/suites.schema.yaml')
    (tmp_path / 'pyproject.toml').write_text('[tool.pytest.ini_options]\ntestpaths = ["tests"]\n')
    (tmp_path / 'tests').mkdir()
    for name in ('a','b'):
        (tmp_path / f'tests/test_{name}.py').write_text('def test_ok(): pass\n')
    data = {'components': {
        'a': {'sources': ['src/a/**'], 'depends_on': [], 'tests': {'unit': ['tests/test_a.py'], 'component': [], 'integration': [], 'e2e': []}},
        'b': {'sources': ['src/b/**'], 'depends_on': ['a'], 'tests': {'unit': [], 'component': [], 'integration': ['tests/test_b.py'], 'e2e': []}},
    }, 'serial': [], 'journey': [], 'smoke': [], 'broad_changes': ['pyproject.toml'],
        'wheel_inputs': ['src/**'], 'documentation': ['docs/**'], 'checks': {}}
    def write(value=data):
        (tmp_path / 'tools/testing/suites.yaml').write_text(yaml.safe_dump(value))
        return tmp_path
    write()
    return tmp_path, data, write


@pytest.fixture
def git_inventory(inventory_root):
    import subprocess
    root, data, write = inventory_root
    def git(*args):
        return subprocess.check_output(['git', '-c', 'commit.gpgsign=false', *args], cwd=root, text=True).strip()
    git('init', '-b', 'main')
    git('config', 'user.name', 'Test Author')
    git('config', 'user.email', 'test@example.invalid')
    (root / 'src/a').mkdir(parents=True)
    (root / 'src/b').mkdir(parents=True)
    (root / 'src/a/a.py').write_text('original\n')
    (root / 'src/b/b.py').write_text('original\n')
    git('add', '.')
    git('commit', '-m', 'baseline')
    base = git('rev-parse', 'HEAD')
    git('branch', 'task')
    git('switch', 'task')
    return root, data, write, git, base
