"""Unit tests for resource-root discovery in tools.repository_paths.

Exercise the product resource markers without assistant-guidance or factory
directories. Design Explorer packaging tests own installed HTTP integration.
"""

from pathlib import Path

import pytest

from tools.repository_paths import resolve_repo_root


def _resource_root(path: Path, area_directory: str = "modelers") -> Path:
    path.mkdir()
    (path / "pyproject.toml").touch()
    (path / "contracts").mkdir()
    (path / area_directory).mkdir()
    return path


@pytest.mark.parametrize("start_is_file", [False, True])
@pytest.mark.parametrize("area_directory", ["modelers", "semantic-areas"])
def test_finds_resource_root_without_authoring_directories(tmp_path, start_is_file, area_directory):
    root = _resource_root(tmp_path / "resources", area_directory)
    start = root / "apps" / "design-explorer"
    start.mkdir(parents=True)
    if start_is_file:
        start = start / "server.py"
        start.touch()

    assert resolve_repo_root(start) == root


@pytest.mark.parametrize("missing", ["pyproject.toml", "contracts", "modelers"])
def test_skips_incomplete_nearer_root(tmp_path, missing):
    root = _resource_root(tmp_path / "resources")
    incomplete = _resource_root(root / "nested")
    marker = incomplete / missing
    if marker.is_dir():
        marker.rmdir()
    else:
        marker.unlink()
    start = incomplete / "child"
    start.mkdir()

    assert resolve_repo_root(start) == root
