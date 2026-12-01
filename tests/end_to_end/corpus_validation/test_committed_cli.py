"""End-to-end tests of validation commands from committed Git inputs to reports and exit statuses.

Real compilation and policies drive the journeys, including invalid inputs and tooling failures.
"""

import json

import pytest

from continuous_assurance.cli import main
from continuous_assurance.contract_validation.schemas import validate_payload
from continuous_assurance.diagnostics import canonical_json
from continuous_assurance.repository_files import software_release
from tests.integration.corpus_cli.validation_support import committed_arguments


@pytest.mark.parametrize("command", ["check", "validate", "validate-model"])
def test_unsupported_layout_is_one_located_failure_in_every_cli(validation_inputs, capsys, command):
    inputs = validation_inputs
    inputs.edit("corpus-context.yaml", "layout_version: 0.8.0", "layout_version: 9.0.0")
    args = [command, *committed_arguments(inputs, "--format", "json")[1:]]
    if command == "validate-model":
        args.extend(["--system", "corpus-context.yaml"])
    assert main(args, tooling_root=inputs.tooling) == 1
    output = capsys.readouterr()
    assert output.err == ""
    report = json.loads(output.out)
    assert report["outcome"] == "fail" and report["coverage"] == "partial"
    assert [d["code"] for d in report["diagnostics"]] == ["corpus.context-invalid"]
    assert report["scope"]["files"] == []  # Invalid metadata stops layout member discovery.
    assert validate_payload(inputs.tooling, "validation-result", report) == []
    if command == "check":
        assert report["scope"]["perspectives"] == []
    else:
        assert report["scope"]["perspectives"] == ["queue-system:architecture", "queue-system:domain"]
        for perspective in report["perspectives"]:
            assert not perspective["available"]
            assert report["diagnostics"][0] in perspective["diagnostics"]
        assert not report["execution"]["projection"]["complete"]
        assert report["execution"]["graph"]["blocked"]


def test_cli_json_and_text_pass_and_actionable_failure(validation_inputs, capsys):
    inputs = validation_inputs
    assert main(committed_arguments(inputs, "--format", "json"), tooling_root=inputs.tooling) == 0
    output = capsys.readouterr()
    report = json.loads(output.out)
    assert output.err == "" and output.out == canonical_json(report)
    assert main(committed_arguments(inputs), tooling_root=inputs.tooling) == 0
    text = capsys.readouterr().out
    assert f"Software release: {software_release()}" in text
    assert "Corpus validation: pass; coverage: complete" in text
    assert inputs.git("rev-parse", "HEAD") in text
    assert "area:architecture 0.2.1" in text

    inputs.edit("architecture/decision/queue-capacity.md", "\nadopted\n", "\ninvalid\n")
    assert main(committed_arguments(inputs), tooling_root=inputs.tooling) == 1
    text = capsys.readouterr().out
    assert "coverage: partial" in text
    assert "[corpus.field-value-invalid]" in text
    assert "repo:corpus:architecture/decision/queue-capacity.md:" in text
    assert "source-declarations" in text


@pytest.mark.parametrize("command", ["check", "validate"])
def test_heading_controls_are_visible_without_changing_diagnostics_or_exit_status(validation_inputs, capsys, command):
    inputs = validation_inputs
    attack = '\x1b]0;owned\x07\x1b[2K\x9b1G'
    inputs.edit('architecture/decision/queue-capacity.md', '\n## ', '\n## ' + attack)
    args = [command, *committed_arguments(inputs)[1:]]
    assert main([*args, '--format', 'json'], tooling_root=inputs.tooling) == 1
    report = json.loads(capsys.readouterr().out)
    diagnostic = next(d for d in report['diagnostics'] if d['code'] == 'corpus.kind-unregistered')
    assert '\x1b' in diagnostic['message'] and '\x07' in diagnostic['message']
    assert report['outcome'] == 'fail'
    assert main(args, tooling_root=inputs.tooling) == 1
    output = capsys.readouterr()
    assert output.err == ''
    assert '\x1b' not in output.out and '\x07' not in output.out and '\x9b' not in output.out
    assert r'\x1b]0;owned\x07' in output.out
    assert '[corpus.kind-unregistered]' in output.out


@pytest.mark.parametrize("failure", ["schema", "layout", "opa", "git", "module"])
def test_tooling_failure_uses_stderr_and_exit_two(validation_inputs, capsys, monkeypatch, failure):
    inputs = validation_inputs
    if failure == "schema":
        (inputs.tooling / "contracts/continuous-assurance/schemas/source-facts.schema.yaml").write_text("invalid")
    elif failure == "layout":
        (inputs.tooling / "contracts/continuous-assurance/corpus-layout-release-resources.yaml").write_text("invalid")
    elif failure == "opa":
        monkeypatch.setenv("OPA", str(inputs.tooling / "missing-opa"))
    elif failure == "git":
        monkeypatch.setenv("PATH", "")
    else:
        (inputs.tooling / "contracts/continuous-assurance/validation-policy/integrity/structure.rego").unlink()
    assert main(committed_arguments(inputs, "--format", "json"), tooling_root=inputs.tooling) == 2
    output = capsys.readouterr()
    assert output.out == ""
    assert "Cannot run corpus validation:" in output.err
    assert "corpus.area-selection-invalid" not in output.err
    if failure == "module":
        assert "repo:tooling:" in output.err


@pytest.mark.parametrize("failure", ["repository", "revision", "area-definition", "policy"])
def test_input_and_policy_failures_retain_reports(validation_inputs, capsys, tmp_path, failure):
    inputs = validation_inputs
    extra = []
    if failure == "repository":
        extra = ["--corpus-root", str(tmp_path)]
        expected = "corpus.repository-unavailable"
    elif failure == "revision":
        extra = ["--revision", "missing-revision"]
        expected = "corpus.revision-unavailable"
    elif failure == "area-definition":
        (inputs.tooling / "modelers/compact/semantic-areas/architecture/manifest.yaml").write_text("broken: [")
        expected = "corpus.manifest-unreadable"
    else:
        policy = inputs.tooling / "modelers/compact/semantic-areas/architecture/validation-policy/graph.rego"
        policy.write_text(policy.read_text() + "\nbroken Rego\n")
        expected = "corpus.policy-evaluation-failed"
    assert main(committed_arguments(inputs, "--format", "json", *extra), tooling_root=inputs.tooling) == 1
    output = capsys.readouterr()
    report = json.loads(output.out)
    assert output.err == "" and report["outcome"] == "fail"
    assert expected in {d["code"] for d in report["diagnostics"]}
    assert validate_payload(inputs.tooling, "validation-result", report) == []
