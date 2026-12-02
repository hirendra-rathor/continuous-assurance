"""Exercise the retired direct-skill CLI boundaries through their checkout entry points."""

import subprocess
import sys

import pytest


@pytest.mark.parametrize("command", [
    [sys.executable, "-m", "tools.skill_packages", "install", "design-proposal"],
    ["make", "skill-install-explore-design"],
    [sys.executable, "-m", "continuous_assurance", "modeler", "doctor", "--install-root", "skills"],
    [sys.executable, "-m", "continuous_assurance", "setup", "--assistant", "codex", "--skills-root", "skills"],
])
def test_standalone_installation_interfaces_are_retired(command):
    result = subprocess.run(command, capture_output=True, text=True)
    assert result.returncode != 0
    assert any(message in result.stderr for message in ("invalid choice", "No rule to make target", "unrecognized arguments"))
