"""Tooling-root fixture for MCP adapter unit tests.

The config fixture supplies real schema and resource paths. Query doubles live
in their test modules; stdio process and reader integration have separate suites.
"""
from pathlib import Path
from types import SimpleNamespace
import pytest

@pytest.fixture
def config():
    return SimpleNamespace(tooling_root=Path(__file__).resolve().parents[3])
