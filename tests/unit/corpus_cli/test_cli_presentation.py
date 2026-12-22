"""Unit coverage for CLI assistant selection, displayed commands, help and health summaries.

Setup and Doctor results are substituted; installed profiles and structured result contracts
are exercised by the modeling-skills integration and runtime installation suites.
"""

from io import StringIO
import json
import re
from types import SimpleNamespace

import pytest

from continuous_assurance.cli import main, doctor, setup
from continuous_assurance import shell_commands


@pytest.fixture
def assistant_profile(tmp_path, monkeypatch):
    root = tmp_path / "codex"
    monkeypatch.setenv("CODEX_HOME", str(root))
    return root


def test_bare_command_orients_without_installing(capsys):
    assert main([]) == 0
    output = capsys.readouterr()
    assert "Design Graph" in output.out
    assert "ca setup --assistant codex" in output.out
    assert "ca browse" in output.out
    assert "# Codex" in output.out and "# Claude Code" in output.out
    assert not output.err
    assert len(output.out.splitlines()) < 18


@pytest.mark.parametrize("arguments", [["--help"], ["help"], ["help", "setup"]])
def test_help_alias_and_top_level_layout(arguments, capsys):
    with pytest.raises(SystemExit) as result:
        main(arguments)
    assert result.value.code == 0
    output = capsys.readouterr()
    assert "--assistant" in output.out
    assert not output.err
    if len(arguments) == 1:
        assert max(map(len, output.out.splitlines())) <= 60


@pytest.mark.parametrize("arguments,suggestion", [(["upgarde"], "upgrade"),
    (["setpu"], "setup"), (["setup", "--assistant", "CoDx"], "codex"),
    (["modeler", "doctor", "--assistant", "CLAUD"], "claude"),
    (["modeler", "docter"], "doctor"), (["unrelated-command"], None)])
def test_invalid_choices_suggest_but_never_execute(arguments, suggestion, capsys):
    with pytest.raises(SystemExit) as result:
        main(arguments)
    assert result.value.code == 2
    output = capsys.readouterr()
    assert not output.out
    assert "For help:" in output.err
    assert ("Did you mean" in output.err) == (suggestion is not None)
    if suggestion:
        assert f"Did you mean {suggestion}?" in output.err


@pytest.mark.parametrize("value,expected", [("Codex", "codex"), ("CODEX", "codex"),
    ("Claude", "claude"), ("cLaUdE", "claude")])
def test_setup_normalizes_assistant_before_selecting_and_installing(monkeypatch, capsys, value, expected):
    selected = []
    monkeypatch.setattr(setup, "profile", lambda assistant, root, **options: selected.append(assistant))
    def install(assistant, *, selection, progress):
        assert progress is None
        selected.append(assistant)
        return {"outcome": "ready", "assistant": assistant}
    monkeypatch.setattr(setup, "install", install)
    assert main(["setup", "--assistant", value, "--format", "json"]) == 0
    assert selected == [expected, expected]
    output = capsys.readouterr()
    assert json.loads(output.out)["assistant"] == expected
    assert not output.err


def test_setup_reports_elapsed_time_until_completion(monkeypatch, capsys):
    waits = iter([False, False, True])
    times = iter([40, 70])
    monkeypatch.setattr(setup, "monotonic", lambda: next(times))

    def wait(seconds):
        assert seconds == 30
        return next(waits)

    setup.report_wait(SimpleNamespace(wait=wait), start=10)
    output = capsys.readouterr()
    assert not output.out
    assert output.err.splitlines() == ["Setup is still running (30 seconds elapsed).",
                                      "Setup is still running (60 seconds elapsed)."]


def test_setup_elapsed_time_tolerates_a_closed_progress_stream(monkeypatch, capsys):
    waits = iter([False, True])
    closed = StringIO()
    closed.close()
    with monkeypatch.context() as patch:
        patch.setattr(setup.sys, "stderr", closed)
        setup.report_wait(SimpleNamespace(wait=lambda seconds: next(waits)), start=0)
    assert not capsys.readouterr().out


def test_command_prompt_quotes_operators_spaces_and_trailing_backslashes(monkeypatch):
    monkeypatch.setattr(shell_commands, "os", SimpleNamespace(name="nt"))
    command = [r"C:\Program Files (x86)\v\python.exe", "-I", r"C:\Users\a&b\x", "two words", "a^b\\"]
    assert shell_commands.shell_command(command) == r'"C:\Program Files (x86)\v\python.exe" -I "C:\Users\a&b\x" "two words" "a^b\\"'


@pytest.mark.parametrize("args,diagnostic", [
    (["--refresh", "--default-profile"], "--default-profile requires --assistant"),
    (["--refresh", "--profile-root", "profile"], "--profile-root requires --assistant"),
    (["--assistant", "codex", "--skills-root", "skills"], "unrecognized arguments: --skills-root"),
    (["--assistant", "claude", "--profile-root", "profile", "--skills-root", "skills"],
     "unrecognized arguments: --skills-root"),
    (["--assistant", "codex", "--profile-root", "profile", "--default-profile"], "not allowed with argument"),
])
def test_setup_rejects_conflicting_or_incomplete_profile_selections(args, diagnostic, capsys):
    with pytest.raises(SystemExit) as result:
        main(["setup", *args])
    assert result.value.code == 2 and diagnostic in capsys.readouterr().err


@pytest.mark.parametrize("value,expected,label", [("Codex", "codex", "Codex"),
    ("CODEX", "codex", "Codex"), ("Claude", "claude", "Claude Code"),
    ("cLaUdE", "claude", "Claude Code")])
def test_doctor_normalizes_assistant_before_diagnosis(monkeypatch, capsys, value, expected, label):
    def diagnose(options):
        assert options.assistant == expected
        return {"outcome": "pass", "checks": []}
    monkeypatch.setattr(doctor, "diagnose", diagnose)
    assert main(["modeler", "doctor", "--assistant", value]) == 0
    assert f"Configuration checks passed for {label}." in capsys.readouterr().out


def test_doctor_rejects_removed_host_selector(capsys):
    with pytest.raises(SystemExit) as result:
        main(["modeler", "doctor", "--host", "codex"])
    assert result.value.code == 2
    assert "unrecognized arguments: --host codex" in capsys.readouterr().err


@pytest.mark.parametrize("failed", [False, True])
def test_doctor_summary_aligns_status_and_preserves_json(monkeypatch, capsys, failed, assistant_profile):
    report = {"outcome": "blocked" if failed else "pass", "operation": "modeler.doctor",
              "software_release": "0.10.0", "python": "/runtime/bin/python",
              "checks": [{"name": name, "outcome": "pass"} for name in
                         ("dependencies", "opa", "wheel", "modeler", "skill", "mcp")]}
    if failed:
        report["checks"][-1].update(outcome="fail", detail="setup.stale: Changed launcher in /profile/config.toml")
    monkeypatch.setattr(doctor, "diagnose", lambda _: report)
    monkeypatch.setattr("continuous_assurance.assistant_setup.repair_command", lambda _: "env CODEX_HOME=/profile /runtime/bin/python -I -m continuous_assurance setup --assistant codex")
    assert main(["modeler", "doctor", "--assistant", "codex"]) == (2 if failed else 0)
    text = capsys.readouterr().out
    assert "Package version" in text
    rows = [line for line in text.splitlines() if re.search(r" \.{2,} ", line)]
    assert len(set(map(len, rows))) == 1
    assert "Python:" not in text
    if failed:
        assert "NEEDS ATTENTION" in text and "/profile/config.toml" in text
    else:
        assert "Configuration checks passed for Codex." in text
    assert main(["modeler", "doctor", "--assistant", "codex", "--format", "json"]) == (2 if failed else 0)
    assert json.loads(capsys.readouterr().out) == report


@pytest.mark.parametrize("command", [["setup"], ["modeler", "doctor"], ["upgrade"], ["modeler"]])
def test_help_prose_and_options_fit_a_narrow_terminal(monkeypatch, capsys, command):
    monkeypatch.setenv("COLUMNS", "60")
    with pytest.raises(SystemExit) as result:
        main([*command, "--help"])
    assert result.value.code == 0
    assert max(map(len, capsys.readouterr().out.splitlines())) <= 60


def test_modeler_help_explains_primary_caller(capsys):
    with pytest.raises(SystemExit):
        main(["modeler", "--help"])
    text = " ".join(capsys.readouterr().out.split())
    assert "Continuous Assurance Modeler uses these commands" in text
    assert "You can also run them directly" in text


def test_lifecycle_begin_help_explains_optional_llm_identity(capsys):
    with pytest.raises(SystemExit) as result:
        main(["modeler", "lifecycle", "begin", "--help"])
    assert result.value.code == 0
    assert "Supply both --provider and --llm, or neither." in " ".join(capsys.readouterr().out.split())


@pytest.mark.parametrize("failed_checks", [("skill", "mcp"), ("dependencies",)])
@pytest.mark.parametrize("output_format", ["text", "json"])
def test_doctor_gives_one_setup_remedy_only_for_assistant_failures(monkeypatch, capsys, failed_checks, output_format, assistant_profile):
    report = {"outcome": "blocked", "checks": [
        {"name": name, "outcome": "fail", "detail": "Missing configuration."} for name in failed_checks]}
    monkeypatch.setattr(doctor, "diagnose", lambda _: report)
    monkeypatch.setattr("continuous_assurance.assistant_setup.repair_command", lambda _: "ca setup --assistant codex")
    assert main(["modeler", "doctor", "--assistant", "codex", "--format", output_format]) == 2
    text = capsys.readouterr().out
    assert text.count("ca setup --assistant codex") == (1 if "skill" in failed_checks else 0)
    if output_format == "json":
        assert ("repair" in json.loads(text)) == ("skill" in failed_checks)
    elif "skill" in failed_checks:
        assert text.endswith("run:\n  ca setup --assistant codex\n")
    assert "After resolving" not in text
