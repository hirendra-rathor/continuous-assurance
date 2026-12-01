"""Exercise binary smoke checks through real installed selection and subprocesses.

One case executes the checksum-pinned native OPA. Small executable substitutes
cover rejection, wrong output, and timeout without downloading a public package.
The fixture application is not a release candidate and cannot qualify one.
"""

import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import sys

import pytest

from tools.release_qualification.contracts import ROOT
from tools.release_qualification.package_smoke import PACKAGE_CHECKS, SmokeChecks, package_checks, smoke_environment
from tools.release_qualification.binary_smoke import OPA_CHECKS, binary_checks
from tests.integration.release_qualification.smoke_support import VERSION, installed_sandbox


def target():
    system, machine = platform.system(), platform.machine().lower()
    return system + "-" + {"amd64": "x86_64", "arm64": "aarch64" if system == "Linux" else "arm64"}.get(machine, machine)


def binary_files(*, real=False, behavior="valid"):
    manifest = json.loads((ROOT / "distribution/opa/release.json").read_text())
    if real:
        path = shutil.which(os.environ.get("OPA") or "opa")
        assert path, "Prepare the repository's pinned native OPA before validation."
        executable = Path(path).read_bytes()
        assert hashlib.sha256(executable).hexdigest() == manifest["targets"][target()]["sha256"]
    else:
        executable = (f"#!{sys.executable}\n" + f'''
import json, os, sys, time
behavior = {behavior!r}
if behavior == "timeout":
    time.sleep(60)
if behavior == "crash":
    sys.exit(3)
assert "OPA" not in os.environ and not any(k.startswith("OPA_") for k in os.environ)
if sys.argv[1] == "version":
    print("Version: " + ({manifest['version']!r} if behavior != "version" else "0.0.1"))
    print("Rego Version: v1")
else:
    if behavior == "malformed":
        print("not JSON")
    elif behavior == "array":
        print("[]")
    elif behavior == "undefined":
        print(json.dumps({{"result": []}}))
    else:
        print(json.dumps({{"result": [{{"expressions": [{{"value": 43 if behavior == "value" else 42}}]}}]}}))
''').encode()
        manifest["targets"][target()]["sha256"] = hashlib.sha256(executable).hexdigest()
    return {
        "continuous_assurance/process_executable.py": (ROOT / "src/continuous_assurance/process_executable.py").read_bytes(),
        "continuous_assurance/protected_state.py": (ROOT / "src/continuous_assurance/protected_state.py").read_bytes(),
        "continuous_assurance/contract_validation/__init__.py": b"",
        "continuous_assurance/contract_validation/policy_executable.py": (
            ROOT / "src/continuous_assurance/contract_validation/policy_executable.py").read_bytes(),
        "continuous_assurance/_bin/opa": executable,
        "continuous_assurance_resources/distribution/opa/release.json": json.dumps(manifest).encode(),
    }


def run(sandbox):
    checker = SmokeChecks(sandbox, {**PACKAGE_CHECKS, **OPA_CHECKS})
    with smoke_environment(sandbox):
        package_checks(checker, {"version": VERSION})
        binary_checks(checker, {"target": target()})
    return {item["id"]: item for item in checker.checks}


def test_real_native_opa_runs_from_the_wheel_without_host_opa(tmp_path):
    sandbox, _ = installed_sandbox(tmp_path, extra=binary_files(real=True))
    sandbox.env.update(OPA="/host/opa", OPA_EVAL_FORMAT="pretty")
    result = run(sandbox)
    assert all(item["outcome"] == "passed" for item in result.values()), result
    assert result["opa-evaluation"]["observed"]["value"] == 42
    binary = result["opa-identity"]["observed"]
    assert Path(binary["path"]).is_relative_to(sandbox.venv)
    assert binary["sha256"] == binary["expected_sha256"]


@pytest.mark.parametrize("fault,code", [
    ("hash", "smoke-opa-hash"),
    ("unrecorded", "smoke-probe"),
    ("missing", "smoke-probe"),
    ("permission", "smoke-probe"),
    ("escape", "smoke-file-ownership"),
    ("unowned-target", "smoke-file-ownership"),
    ("selection", "smoke-opa-path"),
    ("manifest", "smoke-opa-manifest"),
])
def test_invalid_binary_identity_blocks_execution_without_host_fallback(tmp_path, fault, code):
    sandbox, site = installed_sandbox(tmp_path, extra=binary_files())
    binary = site / "continuous_assurance/_bin/opa"
    if fault == "hash":
        binary.write_bytes(binary.read_bytes() + b"\n# changed bytes\n")
    elif fault == "unrecorded":
        record = site / f"continuous_assurance-{VERSION}.dist-info/RECORD"
        record.write_text("\n".join(line for line in record.read_text().splitlines()
                                    if not line.startswith("continuous_assurance/_bin/opa,")))
    elif fault == "missing":
        binary.unlink()
    elif fault == "permission":
        binary.chmod(0o644)
    elif fault in {"escape", "unowned-target"}:
        outside = (tmp_path if fault == "escape" else site) / "host-opa"
        shutil.copy2(binary, outside)
        binary.unlink()
        binary.symlink_to(outside)
    elif fault == "selection":
        # A broken installed selector must not make another wheel-owned file executable.
        (site / "continuous_assurance/contract_validation/policy_executable.py").write_text(
            "def opa_executable(): return __file__\n")
    else:
        manifest = site / "continuous_assurance_resources/distribution/opa/release.json"
        manifest.write_text('{"version":"1.20.2","targets":{}}')
    result = run(sandbox)
    assert result["opa-identity"]["diagnostic"]["code"] == "release-qualification." + code, result
    assert result["opa-version"]["outcome"] == result["opa-evaluation"]["outcome"] == "blocked"
    assert result["dependencies"]["outcome"] == "passed"
    if fault == "hash":
        observed = result["opa-identity"]["observed"]
        assert observed["sha256"] != observed["expected_sha256"]
        assert observed["path"] == str(binary)
    elif fault == "selection":
        message = result["opa-identity"]["diagnostic"]["message"]
        assert str(site / "continuous_assurance/contract_validation/policy_executable.py") in message
        assert str(binary.parent) in message
    assert not any(c["stage"] in {"smoke-opa-version", "smoke-opa-evaluation"} for c in sandbox.commands)


@pytest.mark.parametrize("behavior,check,code", [
    ("version", "opa-version", "smoke-opa-version"),
    ("crash", "opa-version", "command-failed"),
    ("value", "opa-evaluation", "smoke-opa-result"),
    ("undefined", "opa-evaluation", "smoke-opa-result"),
    ("array", "opa-evaluation", "smoke-opa-result"),
    ("malformed", "opa-evaluation", "smoke-observation"),
])
def test_binary_execution_failures_are_not_successful_smoke_results(tmp_path, behavior, check, code):
    sandbox, _ = installed_sandbox(tmp_path, extra=binary_files(behavior=behavior))
    result = run(sandbox)
    assert result[check]["diagnostic"]["code"] == "release-qualification." + code
    if check == "opa-version":
        assert result["opa-evaluation"]["outcome"] == "blocked"
    if behavior == "version":
        assert result[check]["observed"]["version"] == "0.0.1"
        assert result[check]["observed"]["expected_version"] == result["opa-identity"]["observed"]["version"]
    elif behavior == "value":
        assert result[check]["observed"]["expected_value"] == 42
        assert result[check]["observed"]["value"] == 43
    elif behavior == "malformed":
        assert result[check]["observed"]["output"].strip() == "not JSON"
    elif behavior in {"undefined", "array"}:
        assert "result" in result[check]["observed"]


@pytest.mark.serial
def test_binary_timeout_retains_logs_and_blocks_evaluation(tmp_path):
    sandbox, _ = installed_sandbox(tmp_path, extra=binary_files(behavior="timeout"))
    sandbox.timeout = 5
    result = run(sandbox)
    assert result["opa-version"]["diagnostic"]["code"] == "release-qualification.command-timeout"
    assert result["opa-evaluation"]["outcome"] == "blocked"
    command = sandbox.commands[result["opa-version"]["commands"][0]]
    assert command["timed_out"] and (sandbox.root / command["stderr"]).is_file()
