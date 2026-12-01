"""Supply disposable guidance selectors and a module-local JSON decoder failure for Agent Tools tests.

Lifecycle suites own their explicit Git/model fixtures; no
retired input packet, inventory or report producer runs during fixture setup.
"""
from types import SimpleNamespace

import pytest
from agent_tools.construction.context import TOOLING
from agent_tools.construction.guidance_context import GuidanceContext


@pytest.fixture
def exhaust_json_decoder(monkeypatch):
    """Make only the selected reader observe a decoder that exhausted its stack."""
    def exhausted(_payload):
        raise RecursionError("decoder stack exhausted")

    def install(module):
        monkeypatch.setattr(module, "json", SimpleNamespace(loads=exhausted))

    return install


@pytest.fixture
def invocation(tmp_path):
    corpus = tmp_path / "model-root"
    (corpus / "model").mkdir(parents=True)
    return GuidanceContext.from_values({"modeler_root": str(TOOLING / "modelers/compact"),
        "perspective_group": "state-and-subsystem", "corpus": {"root": str(corpus)}})
