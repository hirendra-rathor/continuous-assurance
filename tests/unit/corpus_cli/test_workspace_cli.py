"""Unit tests for workspace argument parsing and structured error translation.

Preparation outcomes are substituted here; filesystem behavior belongs to the
preparation component suite and the public command's subprocess qualification.
"""

import json
from pathlib import Path

import pytest

from continuous_assurance.cli import main, workspace
from continuous_assurance.contract_validation.schemas import SchemaConfigurationError, validate_payload
from continuous_assurance.repository_files import InputError, ToolingConfigurationError


TOOLING = Path(__file__).resolve().parents[3]
ARGUMENTS = ["modeler", "workspace", "prepare", "--source-directory", "/source", "--source-scope", ".",
             "--modeler", "compact", "--corpus-id", "corpus:example", "--namespace", "example",
             "--system-id", "example:system", "--repository-id", "repo:example"]


@pytest.mark.parametrize("flag", ["--source-directory", "--source-scope", "--modeler", "--corpus-id",
                                 "--namespace", "--system-id", "--repository-id"])
def test_selection_arguments_are_explicit(flag, capsys):
    arguments = ARGUMENTS.copy()
    index = arguments.index(flag)
    del arguments[index:index + 2]
    with pytest.raises(SystemExit) as failure:
        main(arguments)
    assert failure.value.code == 2
    assert flag in capsys.readouterr().err


@pytest.mark.parametrize("flag", ["--corpus-root", "--model-root", "--source-dir"])
def test_operator_storage_and_abbreviated_options_are_not_accepted(flag, capsys):
    with pytest.raises(SystemExit) as failure:
        main([*ARGUMENTS, flag, "/operator/storage"])
    assert failure.value.code == 2
    assert "unrecognized arguments" in capsys.readouterr().err


@pytest.mark.parametrize("error,status,code", [
    (InputError("corpus.workspace-context-invalid", "Correct the existing context"), 1, "corpus.workspace-context-invalid"),
    (SchemaConfigurationError("missing schema"), 2, "corpus.workspace-tooling-invalid"),
    (ToolingConfigurationError("missing resource"), 2, "corpus.workspace-tooling-invalid"),
])
def test_failures_are_structured_with_stable_codes(monkeypatch, capsys, error, status, code):
    def fail(*args, **kwargs):
        raise error
    monkeypatch.setattr(workspace, "prepare_workspace", fail)
    assert main(ARGUMENTS) == status
    output = capsys.readouterr()
    assert output.err == ""
    result = json.loads(output.out)
    assert validate_payload(TOOLING, "workspace-preparation", result) == []
    assert result["outcome"] == "error"
    assert result["diagnostics"][0]["code"] == code
    assert str(error) in result["diagnostics"][0]["message"]


def test_help_describes_operator_preparation_and_readiness(capsys):
    with pytest.raises(SystemExit) as result:
        main(["modeler", "workspace", "prepare", "--help"])
    assert result.value.code == 0
    output = " ".join(capsys.readouterr().out.split())
    assert "allocate a personal model" in output
    assert "explicit destination" in output
    assert "--corpus-root" not in output and "--model-root" not in output


def test_lookup_uses_working_directory_only_for_implicit_selection(tmp_path, monkeypatch, capsys):
    def unavailable(cls):
        raise FileNotFoundError("The calling directory was removed")

    monkeypatch.setattr(Path, "cwd", classmethod(unavailable))
    args = ["modeler", "workspace", "locate"]
    assert main([*args, "--source-directory", str(tmp_path)], tooling_root=TOOLING) == 1
    assert json.loads(capsys.readouterr().out)["diagnostics"][0]["code"] == "corpus.workspace-unassociated"
    assert main(args, tooling_root=TOOLING) == 1
    assert json.loads(capsys.readouterr().out)["diagnostics"][0]["code"] == "corpus.workspace-root-unavailable"
