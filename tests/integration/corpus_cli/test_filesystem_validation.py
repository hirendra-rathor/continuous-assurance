"""Qualify filesystem corpus validation through the real compiler and Rego policies.

These tests verify captured-input consistency, complete conformance, parity with
committed validation, and public command reports and exit statuses. Source-layer
suites own exhaustive path rejection.
"""

from copy import deepcopy
from pathlib import Path
import json

import pytest
import yaml

from continuous_assurance.corpus_snapshots import build_corpus, validate_snapshot
from continuous_assurance.corpus_sources.git import GitCheckout
from continuous_assurance.corpus_validation import validate_corpus
from continuous_assurance.cli import main

from tests.lifecycle_test_support import register_fixture
from tests.integration.corpus_cli.validation_support import filesystem_arguments, filesystem_inputs, local_model


@pytest.mark.parametrize("identity", ["compact", "detailed"])
def test_selected_model_captures_local_evidence_without_reading_cited_files(filesystem_inputs, identity):
    inputs, context = local_model(filesystem_inputs, identity)
    result = build_corpus(inputs.selection, tooling_root=inputs.tooling)
    assert result.validation_result["outcome"] == "pass", result.validation_result
    assert result.validation_result["coverage"] == "complete"
    assert validate_snapshot(result.snapshot.to_payload(), tooling_root=inputs.tooling) == []
    references = [n for n in result.graph_facts["nodes"] if n["node_kind"] == "source-reference"]
    assert [n["content"] for n in references] == [
        {k: v for k, v in r.items() if k != "id"} for r in context["source_reference"]]
    assert all(f["path"] != "src/Current ü.py" for f in result.snapshot.inputs["files"])
    assert not (inputs.corpus / "src/Current ü.py").exists()


@pytest.mark.parametrize("change,code", [
    ({"repository": "repo:missing"}, "corpus.context-invalid"),
    ({"lines": {"start": 4, "end": 2}}, "corpus.context-invalid"),
    ({"path": "../escape.py"}, "corpus.schema-invalid"),
    ({"revision": "a" * 40}, "corpus.schema-invalid"),
])
def test_local_reference_faults_retain_located_diagnostics(filesystem_inputs, change, code):
    inputs, context = local_model(filesystem_inputs)
    context["source_reference"][0].update(change)
    (inputs.corpus / "model/source-references.yaml").write_text(yaml.safe_dump({"schema": "https://hirendra-rathor.github.io/continuous-assurance/schema/source-references", "source_reference": context["source_reference"]}))
    report = validate_corpus(inputs.selection, tooling_root=inputs.tooling)
    faults = [d for d in report["diagnostics"] if d["code"] == code]
    assert report["outcome"] == "fail" and faults, report
    assert all(d["location"]["path"] == "model/source-references.yaml" for d in faults)


def test_full_validation_needs_no_git_and_matches_committed_findings(validation_inputs, filesystem_inputs, monkeypatch):
    committed = validate_corpus(validation_inputs.selection, tooling_root=validation_inputs.tooling)

    def no_git(*args, **kwargs):
        pytest.fail("Filesystem validation must not acquire Git")

    monkeypatch.setattr(GitCheckout, "__init__", no_git)
    inputs = filesystem_inputs
    result = build_corpus(inputs.selection, tooling_root=inputs.tooling)
    assert result.validation_result["outcome"] == "pass", result.validation_result
    assert result.validation_result["coverage"] == "complete"
    expected = deepcopy(committed)
    expected["inputs"]["repositories"][0] = {"id": "repo:corpus", "source": "local-files"}
    assert result.validation_result == expected
    assert validate_snapshot(result.snapshot.to_payload(), tooling_root=inputs.tooling) == []
    assert not (inputs.corpus / ".git").exists()


@pytest.mark.parametrize("change", ["edit", "addition", "deletion", "metadata"])
def test_rerun_observes_authored_changes_and_reports_violations(filesystem_inputs, change):
    inputs = filesystem_inputs
    target = inputs.corpus / "architecture/decision/queue-capacity.md"
    if change == "edit":
        target.write_text(target.read_text().replace("\nadopted\n", "\ninvalid\n"))
    elif change == "addition":
        target.with_name("new.md").write_text("# New invalid facet\n")
    elif change == "deletion":
        (inputs.corpus / "architecture/subsystem/queue.md").unlink()
    else:
        (inputs.corpus / "corpus-context.yaml").write_text("invalid: [")
    before = {p.relative_to(inputs.corpus): p.read_bytes() for p in inputs.corpus.rglob("*") if p.is_file()}
    result = build_corpus(inputs.selection, tooling_root=inputs.tooling)
    assert result.validation_result["outcome"] == "fail"
    assert result.validation_result["diagnostics"]
    assert {p.relative_to(inputs.corpus): p.read_bytes() for p in inputs.corpus.rglob("*") if p.is_file()} == before
    if change == "edit":
        assert "corpus.field-value-invalid" in {d["code"] for d in result.validation_result["diagnostics"]}


def test_build_uses_one_capture_and_does_not_recheck_later_edits(filesystem_inputs, monkeypatch):
    inputs = filesystem_inputs
    from continuous_assurance.repository_files import LocalFiles
    original = LocalFiles.read
    reads = []

    def read(reader, path, **kwargs):
        if reader.root == inputs.corpus:
            reads.append(path)
        return original(reader, path, **kwargs)

    def edit_after_capture(stage):
        if stage == "validating":
            (inputs.corpus / "corpus-context.yaml").write_text("invalid: [")
            (inputs.corpus / "new.md").write_text("# New invalid facet\n")

    monkeypatch.setattr(LocalFiles, "read", read)
    captured = build_corpus(inputs.selection, tooling_root=inputs.tooling, on_stage=edit_after_capture)
    assert captured.validation_result["outcome"] == "pass"
    assert len(reads) == len(set(reads)) == 6  # Three Facets, context, source binding, and evidence catalogue.
    assert validate_snapshot(captured.snapshot.to_payload(), tooling_root=inputs.tooling) == []
    rerun = validate_corpus(inputs.selection, tooling_root=inputs.tooling)
    assert rerun["outcome"] == "fail"
    assert captured.validation_result["outcome"] == "pass"


@pytest.mark.parametrize("extra", [["--revision", "HEAD"], ["--file", "one.md"]])
def test_cli_rejects_revision_and_partial_file_options(filesystem_inputs, capsys, extra):
    with pytest.raises(SystemExit) as error:
        main(filesystem_arguments(filesystem_inputs, *extra), tooling_root=filesystem_inputs.tooling)
    assert error.value.code == 2
    output = capsys.readouterr()
    assert output.out == "" and "unrecognized arguments" in output.err


@pytest.fixture
def lifecycle_inputs(filesystem_inputs):
    """Supply current source and evidence members for their focused checks."""
    inputs, _ = local_model(filesystem_inputs)
    source = yaml.safe_load((inputs.corpus / "model/source.yaml").read_text())
    catalogue = yaml.safe_load((inputs.corpus / "model/source-references.yaml").read_text())
    return inputs, source, catalogue


def test_separate_metadata_is_captured_and_citations_keep_real_provenance(lifecycle_inputs):
    inputs, source, catalogue = lifecycle_inputs
    result = build_corpus(inputs.selection, tooling_root=inputs.tooling)
    assert result.validation_result["outcome"] == "pass", result.validation_result["diagnostics"]
    paths = {item["path"] for item in result.validation_result["inputs"]["files"] if item["repository"] == "repo:corpus" and item["path"].endswith(".yaml")}
    assert paths == {"model/corpus-context.yaml", "model/source.yaml", "model/source-references.yaml"}
    nodes = {node["id"]: node for node in result.graph_facts["nodes"]}
    assert nodes[source["repository"][0]["id"]]["content"]["name"] == source["repository"][0]["name"]
    references = {item["id"] for item in catalogue["source_reference"]}
    assert references <= nodes.keys()
    assert all(nodes[identity]["location"]["path"] == "model/source-references.yaml" for identity in references)
    assert nodes[source["repository"][0]["id"]]["location"]["path"] == "model/source.yaml"
    assert validate_snapshot(result.snapshot.to_payload(), tooling_root=inputs.tooling) == []
    before = result.snapshot.to_payload()
    source["binding"]["branch"] = "feature"
    (inputs.corpus / "model/source.yaml").write_text(yaml.safe_dump(source))
    changed = build_corpus(inputs.selection, tooling_root=inputs.tooling)
    assert changed.snapshot.to_payload() != before


@pytest.mark.parametrize("fault,expected_path", [
    ("duplicate-repository", "model/source.yaml"),
    ("unbound-repository", "model/source.yaml"),
    ("invalid-range", "model/source-references.yaml"),
    ("duplicate-reference", "model/source-references.yaml"),
    ("missing-source", "model/source.yaml"),
])
def test_split_metadata_faults_are_not_hidden(lifecycle_inputs, fault, expected_path):
    inputs, source, catalogue = lifecycle_inputs
    if fault == "duplicate-repository":
        source["repository"].append(dict(source["repository"][0]))
    elif fault == "unbound-repository":
        source["binding"]["repository"] = "repo:unknown"
    elif fault == "invalid-range":
        catalogue["source_reference"][0]["lines"] = {"start": 8, "end": 1}
    elif fault == "duplicate-reference":
        catalogue["source_reference"].append(dict(catalogue["source_reference"][0]))
    for name, value in (("source", source), ("source-references", catalogue)):
        (inputs.corpus / "model" / (name + ".yaml")).write_text(yaml.safe_dump(value))
    if fault == "missing-source":
        (inputs.corpus / "model/source.yaml").unlink()
    report = validate_corpus(inputs.selection, tooling_root=inputs.tooling)
    assert report["outcome"] == "fail", report
    assert any(d.get("location", {}).get("path") == expected_path for d in report["diagnostics"]), report["diagnostics"]


def test_absent_catalogue_cannot_satisfy_citations(lifecycle_inputs):
    inputs, _, _ = lifecycle_inputs
    (inputs.corpus / "model/source-references.yaml").unlink()
    report = validate_corpus(inputs.selection, tooling_root=inputs.tooling)
    assert report["outcome"] == "fail"
    assert any(d["code"] == "corpus.reference-unresolved" for d in report["diagnostics"]), report["diagnostics"]


def test_additional_repository_does_not_change_local_capture_binding(lifecycle_inputs):
    inputs, source, _ = lifecycle_inputs
    source["repository"].append({"id": "repo:external", "name": "external", "title": "External evidence"})
    (inputs.corpus / "model/source.yaml").write_text(yaml.safe_dump(source))
    path = inputs.corpus / "model/corpus-context.yaml"
    context = yaml.safe_load(path.read_text())
    context["modeled_system"][0]["repositories"].append("repo:external")
    path.write_text(yaml.safe_dump(context))
    report = validate_corpus(inputs.selection, tooling_root=inputs.tooling)
    assert report["outcome"] == "pass", report["diagnostics"]


@pytest.mark.parametrize("broken", [None, "markdown", "references", "modeler"])
def test_validate_model_uses_workspace_binding_and_preserves_report(lifecycle_inputs, tmp_path, monkeypatch, capsys, broken):
    inputs, _, _ = lifecycle_inputs
    source = tmp_path / "modeled source"
    source.mkdir()
    register_fixture(source, inputs.corpus)
    monkeypatch.chdir(source)
    if broken == "markdown":
        (inputs.corpus / "model/extra.md").write_text("# Undeclared file")
    elif broken == "references":
        (inputs.corpus / "model/source-references.yaml").write_text("source_reference: [")
    elif broken == "modeler":
        model = inputs.corpus / "model/corpus-context.yaml"
        context = yaml.safe_load(model.read_text())
        context["modeler"]["revision"] += 1
        model.write_text(yaml.safe_dump(context))
    prior = {p: p.read_bytes() for p in inputs.corpus.rglob("*") if p.is_file()}
    expected_status = main(["validate-model", "--corpus-root", str(inputs.corpus), "--format", "json"],
                           tooling_root=inputs.tooling)
    expected = capsys.readouterr()
    assert expected_status == int(broken is not None)
    assert main(["validate-model", "--format", "json"], tooling_root=inputs.tooling) == expected_status
    assert capsys.readouterr() == expected
    assert {p: p.read_bytes() for p in inputs.corpus.rglob("*") if p.is_file()} == prior


def test_validate_model_rejects_a_context_override_for_a_bound_workspace(filesystem_inputs, tmp_path, capsys):
    inputs, context = local_model(filesystem_inputs)
    source = tmp_path / "source"
    source.mkdir()
    register_fixture(source, inputs.corpus)
    assert main(["validate-model", "--source-root", str(source), "--system", "other.yaml"],
                tooling_root=inputs.tooling) == 2
    assert "explicit --system" in capsys.readouterr().err


def test_validate_model_diagnoses_missing_repository_binding(lifecycle_inputs, tmp_path, capsys):
    inputs, source, _ = lifecycle_inputs
    checkout = tmp_path / "source"
    register_fixture(checkout, inputs.corpus)
    del source["binding"]["repository"]
    (inputs.corpus / "model/source.yaml").write_text(yaml.safe_dump(source))
    assert main(["validate-model", "--source-root", str(checkout)], tooling_root=inputs.tooling) == 2
    assert "model/source.yaml must identify the bound source repository" in capsys.readouterr().err


def test_validate_model_diagnoses_a_binding_to_the_parent_of_a_model(tmp_path, capsys):
    checkout, parent = tmp_path / 'source', tmp_path / 'models'
    checkout.mkdir()
    nested = parent / 'compact/model/corpus-context.yaml'
    nested.parent.mkdir(parents=True)
    nested.write_text('preserved model context')
    assert main(['validate-model', '--source-root', str(checkout), '--model-directory', str(parent)]) == 2
    output = capsys.readouterr()
    assert output.out == ''
    assert 'corpus.workspace-shape-invalid:' in output.err
    assert 'contains a nested compact payload' in output.err
    assert 'Select one model directory' in output.err
    assert nested.read_text() == 'preserved model context'
