"""End-to-end tests of filesystem validation from local model selection to JSON and text output.

Real model files and policies supply the reports. A simulated directory entry exercises invalid filename output.
"""

from pathlib import Path
import io
import json
import shutil

import pytest

from continuous_assurance.cli import main
from continuous_assurance.diagnostics import canonical_json
from tests.integration.corpus_cli.validation_support import filesystem_arguments, filesystem_inputs, local_model


@pytest.mark.parametrize("identity", ["compact", "detailed"])
def test_cli_defaults_to_the_selected_model_without_a_catalog(filesystem_inputs, capsys, identity):
    inputs, _ = local_model(filesystem_inputs, identity)
    assert main(["validate-model", "--corpus-root", str(inputs.corpus), "--format", "json"],
                tooling_root=inputs.tooling) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["outcome"] == "pass"
    assert result["inputs"]["systems"] == [{"repository": "repo:corpus", "path": "model/corpus-context.yaml"}]


def test_cli_reports_json_text_and_located_authored_failure(filesystem_inputs, capsys):
    inputs = filesystem_inputs
    assert main(filesystem_arguments(inputs, "--format", "json"), tooling_root=inputs.tooling) == 0
    output = capsys.readouterr()
    report = json.loads(output.out)
    assert output.err == "" and output.out == canonical_json(report)
    assert report["phases"] == ["source", "compilation", "graph"]
    assert report["inputs"]["repositories"][0] == {"id": "repo:corpus", "source": "local-files"}
    assert main(filesystem_arguments(inputs), tooling_root=inputs.tooling) == 0
    output = capsys.readouterr()
    assert "Selected corpus filesystem inputs (captured local files; no immutable revision):" in output.out
    assert "Selected corpus commits" not in output.out
    target = inputs.corpus / "architecture/decision/queue-capacity.md"
    target.write_text(target.read_text().replace("\nadopted\n", "\ninvalid\n"))
    assert main(filesystem_arguments(inputs), tooling_root=inputs.tooling) == 1
    output = capsys.readouterr()
    assert "[corpus.field-value-invalid]" in output.out
    assert "repo:corpus:architecture/decision/queue-capacity.md:" in output.out
    assert output.err == ""


def test_cli_bad_root_retains_report_and_setup_failure_uses_stderr(filesystem_inputs, capsys, tmp_path):
    inputs = filesystem_inputs
    assert main(filesystem_arguments(inputs, "--corpus-root", str(inputs.corpus / "missing")), tooling_root=inputs.tooling) == 1
    output = capsys.readouterr()
    assert "No corpus directory could be selected." in output.out
    assert "corpus.repository-unavailable" in output.out
    assert output.err == ""
    broken = tmp_path / "broken-tooling"
    shutil.copytree(inputs.tooling, broken)
    (broken / "contracts/continuous-assurance/schemas/source-facts.schema.yaml").write_text("invalid")
    assert main(filesystem_arguments(inputs), tooling_root=broken) == 2
    output = capsys.readouterr()
    assert output.out == "" and "Cannot run corpus validation" in output.err


@pytest.mark.parametrize("output_format", ["json", "text"])
def test_cli_reports_invalid_filename_with_strict_utf8_stdout(filesystem_inputs, monkeypatch, output_format):
    from continuous_assurance.repository_files import LocalFiles

    inputs = filesystem_inputs
    original = LocalFiles.directory_entries

    def scan(reader, path):
        members = original(reader, path)
        if reader.root / path == inputs.corpus:
            # Linux exposes undecodable filename bytes as lone surrogates. Use
            # a listing substitute so macOS also exercises this output boundary.
            members.append("bad\udcff.md")
        return members

    monkeypatch.setattr(LocalFiles, "directory_entries", scan)
    encoded = io.BytesIO()
    output = io.TextIOWrapper(encoded, encoding="utf-8", errors="strict")
    monkeypatch.setattr("sys.stdout", output)
    assert main(filesystem_arguments(inputs, "--format", output_format), tooling_root=inputs.tooling) == 1
    output.flush()
    rendered = encoded.getvalue().decode("utf-8")
    if output_format == "json":
        report = json.loads(rendered)
        errors = [d for d in report["diagnostics"] if d["code"] == "corpus.input-path-invalid"]
        assert len(errors) == 1 and "location" not in errors[0]
        assert "bad\\udcff.md" in errors[0]["message"]
    else:
        assert "corpus.input-path-invalid" in rendered and "bad\\udcff.md" in rendered
