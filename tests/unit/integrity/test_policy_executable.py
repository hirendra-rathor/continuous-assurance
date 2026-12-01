"""Check the OPA executable selector with substituted wheel metadata and local files.

These unit tests cover ownership and damage before the evaluator launches OPA.
"""

import os
import sys
from types import SimpleNamespace

import pytest

from continuous_assurance.contract_validation import policy_executable
from continuous_assurance.contract_validation.repository.policy_bindings import PolicyEvaluatorError


@pytest.mark.parametrize("filename", ["opa", "opa.exe"])
@pytest.mark.parametrize("fault", [None, "missing-binary", "not-executable", "missing-record", "other-code", "source-metadata"])
def test_wheel_opa_selection_uses_owning_record(tmp_path, monkeypatch, filename, fault):
    package = tmp_path / "continuous_assurance"
    binary = package / "_bin" / filename
    binary.parent.mkdir(parents=True)
    if fault != "missing-binary":
        binary.write_bytes(b"bundled executable")
        binary.chmod(0o644 if fault == "not-executable" else 0o755)
    record = None if fault in {"missing-record", "source-metadata"} else f"continuous_assurance/_bin/{filename},,\n"
    wheel = None if fault == "source-metadata" else "Wheel-Version: 1.0\n"
    distribution = SimpleNamespace(locate_file=lambda path: tmp_path / path,
                                   read_text=lambda name: record if name == "RECORD" else wheel)
    monkeypatch.setattr(policy_executable.metadata, "distribution", lambda name: distribution)
    source = tmp_path / "copied-source" if fault == "other-code" else package
    monkeypatch.setattr(policy_executable, "__file__", str(source / "contract_validation/policy_executable.py"))
    monkeypatch.setenv("OPA", sys.executable)
    if fault in {"missing-binary", "not-executable", "missing-record"}:
        with pytest.raises(PolicyEvaluatorError, match="Reinstall the platform wheel"):
            policy_executable.opa_executable()
    else:
        assert policy_executable.opa_executable() == (sys.executable if fault in {"other-code", "source-metadata"} else str(binary))
    # The profiling API can explicitly select a different executable per run.
    assert policy_executable.opa_executable(sys.executable) == sys.executable


@pytest.mark.skipif(os.name != "nt", reason="Windows executable lookup")
def test_source_opa_requires_native_executable_on_absolute_path(tmp_path, monkeypatch):
    monkeypatch.setattr(policy_executable, "_wheel_opa", lambda: None)
    monkeypatch.delenv("OPA", raising=False)
    monkeypatch.chdir(tmp_path)
    (tmp_path / "opa.exe").touch()
    directory = tmp_path / "Program Files" / "OPA"
    directory.mkdir(parents=True)
    shim = directory / "opa.cmd"
    shim.touch()
    monkeypatch.setenv("PATH", f'.;"{directory}"')
    for command in (None, str(shim), r".\opa.exe"):
        with pytest.raises(PolicyEvaluatorError, match="required for source development"):
            policy_executable.opa_executable(command)
    native = directory / "opa.exe"
    native.touch()
    assert policy_executable.opa_executable() == str(native)
    assert policy_executable.opa_executable(str(native)) == str(native)
