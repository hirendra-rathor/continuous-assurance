"""Shared snapshot lifecycle and retained services for corpus applications."""

from .store import SnapshotLoadError, SnapshotStore
from .access import SnapshotAccess
from .reader import read_workspace

__all__ = ["SnapshotAccess", "SnapshotLoadError", "SnapshotStore", "read_workspace"]
