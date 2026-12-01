"""Check Make routing and local software, lint and documentation checks.

Make dry runs and a shell stand-in for Make verify which checks each checkpoint runs.
Small temporary suites qualify serial debugging. Static-check probes use the
locked tools to reject invalid code. Selector tests own combined coverage.
"""

from pathlib import Path
import shlex
import subprocess
import sys

import pytest


REPO_ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture(autouse=True)
def isolated_make_environment(monkeypatch):
    # Check defaults independently of the Make invocation running this test.
    for name in ("MAKEFLAGS", "MFLAGS", "PYTEST_WORKERS", "PYTEST_ADDOPTS", "PLAN", "BASE", "TEST_SHARD", "TEST_LANE"):
        monkeypatch.delenv(name, raising=False)


@pytest.mark.parametrize("target", ["design-explorer", "corpus-mcp", "validate-corpus-files",
                                    "runtime-check", "skill-install-design-graph"])
def test_installed_operations_have_no_make_alias(target):
    result = subprocess.run(["make", "--no-print-directory", "-n", target], cwd=REPO_ROOT,
                            text=True, capture_output=True)
    assert result.returncode != 0 and "No rule to make target" in result.stderr


@pytest.mark.parametrize("stage", ["pre-commit", "pre-pr", "pr", "main", "routine", "sequential"])
def test_checkpoint_targets_use_the_shared_selector(stage):
    output = subprocess.check_output([
        "make", "--no-print-directory", "-n", "validate-" + stage,
        "PYTHON=python", "PYTEST_WORKERS=2",
    ], cwd=REPO_ROOT, text=True)
    assert shlex.split(output) == ["python", "-m", "tools.testing", "--stage", stage]


@pytest.mark.parametrize("targets", [[], ["plugin"]])
def test_default_make_target_builds_the_skills_only_plugin(targets):
    output = subprocess.check_output(["make", "--no-print-directory", "-n", *targets],
                                     cwd=REPO_ROOT, text=True)
    assert shlex.split(output) == ["python3", "scripts/build_plugin.py"]


@pytest.mark.parametrize("target,component", [
    ("validate-agent-tools", "agent-tools"), ("validate-compilation", "compiler"),
    ("validate-integrity", "integrity"), ("validate-graph-access", "graph-access"),
    ("validate-corpus-lenses", "lenses"), ("validate-design-explorer", "design-explorer"),
])
def test_focused_targets_delegate_membership_to_the_inventory(target, component):
    command = shlex.split(subprocess.check_output([
        "make", "--no-print-directory", "-n", target, "PYTHON=python",
    ], cwd=REPO_ROOT, text=True))
    assert command == ["python", "-m", "tools.testing", "--stage", "component", "--component", component]


@pytest.mark.parametrize('tool,content,diagnostic', [
    ('ruff', 'missing_name()\n', 'F821'),
    ('mypy', 'value: int = "wrong type"\n', 'assignment'),
], ids=['ruff', 'mypy'])
def test_configured_static_tools_reject_invalid_code(tmp_path, tool, content, diagnostic):
    source = tmp_path / 'invalid_static_probe.py'
    source.write_text(content)
    arguments = (['check', '--config', str(REPO_ROOT / 'pyproject.toml')] if tool == 'ruff'
                 else ['--config-file', str(REPO_ROOT / 'pyproject.toml')])
    result = subprocess.run([sys.executable, '-m', tool, *arguments, str(source)],
                            cwd=REPO_ROOT, capture_output=True, text=True, timeout=30)
    assert result.returncode != 0 and diagnostic in result.stdout, result.stdout + result.stderr


def test_ruff_probe_target_runs_the_existing_rejection_case():
    command = subprocess.check_output([
        'make', '--no-print-directory', '-n', 'validate-ruff-probe', 'PYTHON=python',
    ], cwd=REPO_ROOT, text=True)
    assert shlex.split(command) == [
        'python', '-m', 'pytest', '-o', 'addopts=-q --strict-markers',
        'tests/integration/validation/test_validation_lifecycle.py::test_configured_static_tools_reject_invalid_code[ruff]',
    ]


@pytest.mark.parametrize("workers", [0, 2])
def test_unrestricted_pytest_entrypoint_keeps_worker_controls(workers):
    command = shlex.split(subprocess.check_output([
        "make", "--no-print-directory", "-n", "test", "PYTEST=pytest",
        f"PYTEST_WORKERS={workers}", "PYTEST_ARGS=-x",
    ], cwd=REPO_ROOT, text=True))
    assert command == ["pytest", "-n", str(workers), "--dist=worksteal", "-x"]


@pytest.mark.parametrize("workers,options", [("0", "--pdb"), ("", "-p no:xdist")])
def test_serial_modes_execute_without_distribution(tmp_path, workers, options):
    config = tmp_path / "pytest.ini"
    config.write_text("[pytest]\naddopts = -q\n")
    case = tmp_path / "test_serial.py"
    case.write_text(
        "def test_serial(request):\n"
        "    assert not hasattr(request.config, 'workerinput')\n"
    )
    result = subprocess.run([
        "make", "--no-print-directory", "test",
        f"PYTEST={shlex.quote(sys.executable)} -m pytest",
        f"PYTEST_WORKERS={workers}",
        f"PYTEST_ARGS=-c {shlex.quote(str(config))} {shlex.quote(str(case))} {options}",
    ], cwd=REPO_ROOT, text=True, capture_output=True, timeout=30)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "1 passed" in result.stdout


def test_ci_target_runs_the_main_suite_with_coverage():
    output = subprocess.check_output([
        "make", "--no-print-directory", "-n", "validate-ci", "PYTHON=python",
    ], cwd=REPO_ROOT, text=True)
    assert shlex.split(output) == ["python", "-m", "tools.testing", "--stage", "main", "--coverage"]


@pytest.mark.parametrize('explicit', [False, True])
def test_plan_and_base_are_forwarded_only_from_make_arguments(monkeypatch, explicit):
    monkeypatch.setenv('PLAN', '1')
    monkeypatch.setenv('BASE', 'HEAD')
    arguments = ['PLAN=1', "BASE=refs/heads/example'branch"] if explicit else []
    output = subprocess.check_output(['make', '--no-print-directory', '-n', 'validate-pre-pr',
        'PYTHON=python', *arguments], cwd=REPO_ROOT, text=True)
    expected = ['python', '-m', 'tools.testing', '--stage', 'pre-pr']
    assert shlex.split(output) == expected + (['--plan', '--base', "refs/heads/example'branch"] if explicit else [])
