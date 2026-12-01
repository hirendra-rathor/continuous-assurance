"""Fresh-process imports qualify core, Design Explorer and stdio package boundaries.

Graph queries load snapshot data independently of the compiler and policy engine.
Core and Design Explorer do not import the installed MCP SDK. Stdio imports no retired
host or catalog machinery. Serving and installed resources have separate suites.
"""

import json
import subprocess
import sys

import pytest


@pytest.mark.parametrize("module,blocked", [
    ("continuous_assurance.graph_access", [
        "continuous_assurance.corpus_compiler", "continuous_assurance.integrity_engine",
        "continuous_assurance.contract_validation.policy_runtime",
    ]),
    ("continuous_assurance.corpus_runtime", ["corpus_mcp", "mcp", "starlette", "uvicorn"]),
    ("continuous_assurance_design_explorer.runtime", ["corpus_mcp", "mcp", "starlette", "uvicorn"]),
    # The SDK itself supplies HTTP modules even when only stdio is used.
    ("corpus_mcp.stdio", ["corpus_mcp.server", "corpus_mcp.service",
        "corpus_mcp.config", "corpus_service", "corpus_service_tools", "continuous_assurance.corpus_sources.catalog"]),
])
def test_package_imports_respect_ownership_without_loading_server_dependencies(tmp_path, module, blocked):
    probe = """
import importlib
import importlib.abc
import json
import sys
module, blocked = sys.argv[1], json.loads(sys.argv[2])
class Boundary(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if any(fullname == prefix or fullname.startswith(prefix + '.') for prefix in blocked):
            raise AssertionError('Forbidden dependency: ' + fullname)
sys.meta_path.insert(0, Boundary())
importlib.import_module(module)
assert not any(name == prefix or name.startswith(prefix + '.') for name in sys.modules for prefix in blocked)
"""
    result = subprocess.run([sys.executable, "-I", "-c", probe, module, json.dumps(blocked)],
        cwd=tmp_path, capture_output=True, text=True, timeout=15)
    assert result.returncode == 0, result.stdout + result.stderr
