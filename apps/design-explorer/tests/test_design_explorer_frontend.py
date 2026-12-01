"""Check the Design Explorer browser assets and supported interaction styling."""

from __future__ import annotations

from pathlib import Path
import shutil
import subprocess

import pytest


REPO_ROOT = Path(__file__).resolve().parents[3]
STATIC_ROOT = REPO_ROOT / "apps" / "design-explorer" / "src" / "continuous_assurance_design_explorer" / "static"


def test_active_frontend_modules_parse_as_javascript() -> None:
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node.js is required for Design Explorer frontend tests")

    active_roots = (
        STATIC_ROOT / "shell",
        STATIC_ROOT / "semantic-model",
        STATIC_ROOT / "continuous-assurance",
    )
    scripts = sorted(
        path
        for root in active_roots
        for path in root.rglob("*")
        if path.suffix in {".js", ".mjs"}
    )
    assert scripts

    for script in scripts:
        result = subprocess.run(
            [node, "--input-type=module", "--check"],
            cwd=REPO_ROOT,
            input=script.read_text(encoding="utf-8"),
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        assert result.returncode == 0, (
            f"{script.relative_to(REPO_ROOT)}: {result.stderr or result.stdout}"
        )
