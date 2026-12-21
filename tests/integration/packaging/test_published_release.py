"""Exercise the Python release check against loopback indexes with real venv, pip and ca launchers.

The integration fixture substitutes the application and published wheel, keeping public indexes offline.
"""

import hashlib
import json

import pytest

from tools import verify_python_release
from tests.integration.release_qualification.index_support import publish
from tests.integration.release_qualification.smoke_support import smoke_wheel
from tests.integration.release_qualification.test_installation import candidate as candidate


@pytest.mark.parametrize("fault", [None, "wrong-hash", "pip-hash", "wrong-version", "bad-help"])
def test_installed_release_uses_the_selected_index_and_disposable_environment(tmp_path, candidate, monkeypatch, fault):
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
    if fault == "pip-hash":
        page = selected.parent / "simple/continuous-assurance/index.html"
        page.write_text(page.read_text().replace(digest, "0" * 64))
    request = {**plan["request"], "expected_artifacts": [{"filename": selected.name, "sha256": digest}]}
    output = tmp_path / "verification"
    monkeypatch.setattr(verify_python_release, "sleep", lambda _: pytest.fail("Unexpected index retry"))
    if fault:
        message = {"wrong-hash": "publisher-mismatch", "pip-hash": "command-failed: download",
                   "wrong-version": "smoke-version", "bad-help": "smoke-cli-output"}
        with pytest.raises(ValueError, match=message[fault]):
            verify_python_release.check_installation(request, case, output, retries=6)
    else:
        assert verify_python_release.check_installation(request, case, output, retries=6) == selected.name
    run, = output.iterdir()
    assert not (run / "workspace").exists()
    commands = json.loads((run / "commands.json").read_text())
    stages = [command["stage"] for command in commands]
    if fault in {"wrong-hash", "pip-hash"}:
        assert "install" not in stages
    else:
        assert stages[-3:] == ["install", "smoke-ca-help", "smoke-ca-version"]


@pytest.mark.parametrize("appears", [True, False])
def test_pip_uses_only_the_retries_left_after_release_metadata_propagates(tmp_path, candidate, monkeypatch, appears):
    plan, case, selected, _ = candidate
    smoke_wheel(selected.parent, platform=".".join(case["wheel_platforms"]))
    (selected.parent / "simple/continuous-assurance/index.html").write_text("")
    artifact = {"filename": selected.name, "sha256": hashlib.sha256(selected.read_bytes()).hexdigest()}
    request = {**plan["request"], "expected_artifacts": [artifact]}
    delays = []

    def wait(seconds):
        delays.append(seconds)
        if appears:
            publish(selected.parent, selected)

    monkeypatch.setattr(verify_python_release, "sleep", wait)
    output = tmp_path / "verification"
    if appears:
        assert verify_python_release.check_installation(request, case, output, retries=1) == selected.name
    else:
        with pytest.raises(ValueError, match="command-failed: download"):
            verify_python_release.check_installation(request, case, output, retries=1)
    assert delays == [15]
    run, = output.iterdir()
    stages = [command["stage"] for command in json.loads((run / "commands.json").read_text())]
    assert stages.count("download") == 2
    assert stages.count("install") == int(appears)
