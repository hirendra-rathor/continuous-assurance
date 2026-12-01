"""Repository path discovery shared by local tooling."""

from __future__ import annotations

from pathlib import Path


def resolve_repo_root(start: Path) -> Path:
    """Find the nearest ancestor that has the standalone repository markers."""

    current = start.resolve()
    if current.is_file():
        current = current.parent

    for candidate in (current, *current.parents):
        if (
            (candidate / "pyproject.toml").is_file()
            and (candidate / "contracts").is_dir()
            and ((candidate / "modelers").is_dir() or (candidate / "semantic-areas").is_dir())
        ):
            return candidate
    return current
