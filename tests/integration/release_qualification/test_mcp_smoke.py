"""Exercise qualification's SDK transport and process ownership across real pipes.

A deliberately small server substitutes the candidate to inject protocol and
lifecycle faults. The packaging journey owns the real installed server acceptance.
"""

import json
import os
from pathlib import Path
import sys

import pytest

from tools.release_qualification.mcp_smoke import MCP_EXPECTATION, mcp_check
from tools.release_qualification.package_smoke import SmokeChecks
from tools.release_qualification.sandbox import Sandbox


@pytest.mark.parametrize("fault,code", [
    ("valid", None), ("published-roots", None), ("published-missing-roots", "roots"),
    ("crash", "exchange"), ("timeout", "timeout"),
    ("noise", "protocol"), ("identity", "identity"), ("tools", "tools"), ("schema", "tools"), ("input-schema", "tools"),
    ("tool-error", "tool"), ("status", "status"), ("close", "close"),
    ("eof-hang", "timeout"), pytest.param("child-eof", "timeout", marks=pytest.mark.skipif(os.name == "nt", reason="POSIX process-group descendant probe")), ("eof-error", "exit"), ("trailing-noise", "protocol"),
    ("partial-frame", "protocol"), ("partial-hang", "timeout"),
    ("schema-invalid", "exchange"), ("open", "open"), ("roots", "roots"), ("elicitation", "elicitation"), ("mutation", "mutation"),
])
def test_sdk_exchange_retains_evidence_and_requires_natural_clean_exit(tmp_path, monkeypatch, fault, code):
    sandbox = Sandbox(tmp_path, 3)
    checker = SmokeChecks(sandbox, {"codex-mcp": MCP_EXPECTATION})
    monkeypatch.setattr(checker, "probe", lambda operation: {"modeler": {"id": "compact", "revision": 13}, "domain_version": "0.8.0"})
    registration = {"command": sys.executable, "args": ["-I", str(Path(__file__).with_name("mcp_server_fixture.py")), fault]}
    version = "0.10.0rc2" if fault.startswith("published-") else "1.2.3"
    mcp_check(checker, "codex", registration, {"version": version})
    check = checker.checks[0]
    assert check["outcome"] == ("failed" if code else "passed"), check
    if code:
        assert check["diagnostic"]["code"] == "release-qualification.smoke-mcp-" + code, check
    command, = json.loads((sandbox.root / "commands.json").read_text())
    assert check["commands"] == [0]
    assert command["argv"] == [registration["command"], *registration["args"]]
    assert command["returncode"] is not None
    assert "fixture server stderr" in (sandbox.root / command["stderr"]).read_text()
    if fault in ("timeout", "eof-hang", "child-eof", "partial-hang"):
        assert command["timed_out"] and command["forced_termination"]
    if fault == "partial-hang":
        assert (sandbox.root / command["stdout"]).read_bytes() == b'{"jsonrpc":"2.0","id":'
    if fault in ("noise", "eof-error", "trailing-noise", "partial-frame", "roots", "mutation"):
        assert not command.get("forced_termination")
    if fault == "mutation":
        assert check["observed"]["fixture_unchanged"] is False
    if fault == "valid":
        assert command["returncode"] == 0 and not command.get("forced_termination")
        assert check["observed"]["fixture_unchanged"] and check["observed"]["stdin_closed"]
    if fault == "published-roots":
        assert check["observed"]["roots_requested"] and check["observed"]["fixture_unchanged"]
    if fault == "close":
        assert check["observed"]["close_workspace"]["structuredContent"]["closed"] is False


def test_invalid_registration_blocks_launch_without_hiding_other_checks(tmp_path):
    sandbox = Sandbox(tmp_path, 3)
    checker = SmokeChecks(sandbox, {"codex-mcp": MCP_EXPECTATION})
    mcp_check(checker, "codex", None, {"version": "1.2.3"})
    assert checker.checks[0]["outcome"] == "blocked" and sandbox.commands == []
