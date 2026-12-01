"""Repository path presentation shared by visualizer adapters."""

from __future__ import annotations

from pathlib import Path


def repo_relative(repo_root: Path, path: Path) -> str:
    try:
        return path.resolve().relative_to(repo_root.resolve()).as_posix()
    except ValueError:
        return path.resolve().as_posix()
