"""Exercise the Python release check against loopback indexes with real venv, pip and ca launchers.

The integration fixture substitutes the application and published wheel, keeping public indexes offline.
"""

import hashlib
import json

import pytest

from tools.verify_python_release import check_installation
from tests.integration.release_qualification.index_support import publish
from tests.integration.release_qualification.smoke_support import smoke_wheel
from tests.integration.release_qualification.test_installation import candidate as candidate


@pytest.mark.parametrize("fault", [None, "wrong-hash", "wrong-version", "bad-help"])
def test_installed_release_uses_the_selected_index_and_disposable_environment(tmp_path, candidate, fault):
    plan, case, selected, _ = candidate
    extra = {}
    if fault in {"wrong-version", "bad-help"}:
        version, help_text = ("0.1", "usage: ca") if fault == "wrong-version" else ("0.11.0", "broken")
        extra["continuous_assurance/command.py"] = (
            f"import sys\ndef main(): print({version!r} if '--version' in sys.argv else {help_text!r})\n"
        ).encode()
    smoke_wheel(selected.parent, platform=".".join(case["wheel_platforms"]), extra=extra)
    publish(selected.parent, selected)
    digest = "0" * 64 if fault == "wrong-hash" else hashlib.sha256(selected.read_bytes()).hexdigest()
    request = {**plan["request"], "expected_artifacts": [{"filename": selected.name, "sha256": digest}]}
    output = tmp_path / "verification"
    if fault:
        message = {"wrong-hash": "publisher-mismatch", "wrong-version": "smoke-version", "bad-help": "smoke-cli-output"}
        with pytest.raises(ValueError, match=message[fault]):
            check_installation(request, case, output)
    else:
        assert check_installation(request, case, output) == selected.name
    run, = output.iterdir()
    assert not (run / "workspace").exists()
    commands = json.loads((run / "commands.json").read_text())
    stages = [command["stage"] for command in commands]
    if fault == "wrong-hash":
        assert "install" not in stages
    else:
        assert stages[-3:] == ["install", "smoke-ca-help", "smoke-ca-version"]
