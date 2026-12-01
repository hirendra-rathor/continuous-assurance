"""Exercise integrated validation and its CLI over fresh Git corpus fixtures.

These tests use the real compiler, installed layouts, and captured Rego policies.
Phase-boundary cases omit one declaration to verify scope enforcement. Adapter
cases supply a report without execution evidence, a build that fails qualification,
or operational exceptions to verify terminal-safe stderr.
Lower-layer rule suites own exhaustive rejection cases; this suite checks composition,
schema-valid selection diagnostics, and reports.
"""

from copy import deepcopy
from dataclasses import replace
import json

import pytest
import yaml

from continuous_assurance.cli import main
from continuous_assurance.cli.validate import render_text
from continuous_assurance.cli.check import render_text as render_check
from continuous_assurance.contract_validation.corpus.authoring import check_corpus
from continuous_assurance.contract_validation.schemas import validate_payload
from continuous_assurance.contract_validation.policy_runtime import PolicyEvaluatorError
from continuous_assurance.corpus_snapshots import CorpusBuildResult, SnapshotQualificationError, build_corpus
from continuous_assurance.corpus_sources import FilesystemRepositorySelection, RepositorySelection
from continuous_assurance.corpus_sources.git import SourceChangedError
from continuous_assurance.corpus_validation import validate_corpus
from continuous_assurance.diagnostics import canonical_json
from continuous_assurance.repository_files import InputError, ToolingConfigurationError, software_release
from continuous_assurance.source_models import FileSelection

from tests.integration.corpus_cli.validation_support import committed_arguments, filesystem_arguments


def test_cli_preserves_report_diagnostic_order():
    from continuous_assurance.diagnostics import diagnostic

    ordinary = diagnostic("corpus.context-invalid", "An independent context failure.")
    secondary = diagnostic("corpus.schema-invalid", "An independent schema failure.")
    report = {
        "outcome": "fail", "coverage": "partial",
        "inputs": {"repositories": [], "areas": []},
        "scope": {"files": [], "perspectives": []},
        "diagnostics": [ordinary, secondary],
    }
    before = deepcopy(report)
    for render in (render_text, render_check):
        output = render(report)
        assert output.index("[corpus.context-invalid]") < output.index("[corpus.schema-invalid]")
    assert report == before


@pytest.mark.parametrize("renderer,line_count", [(render_text, 20), (render_check, 8)])
def test_text_report_escapes_controls_in_all_presented_values(renderer, line_count):
    controls = ''.join(chr(n) for n in (*range(32), *range(127, 160)))
    controls += '\u061c\u200e\u200f\u2028\u2029\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069'
    value = 'Résumé 日本語 👩\u200d💻 ' + controls
    report = {
        'outcome': 'fail', 'coverage': 'partial',
        'inputs': {'repositories': [{'id': value, 'revision': value},
                                    {'id': value, 'source': 'local-files'}],
                   'areas': [{'id': value, 'version': value}]},
        'scope': {'files': [], 'perspectives': [value]},
        'execution': {'software_release': value, 'compiler': value, 'projection': None,
                      'source': {'completed': [value], 'blocked': [value]},
                      'graph': {'completed': [], 'blocked': []}},
        'diagnostics': [{'message': value, 'severity': 'error', 'code': value,
                         'subject': value, 'pointer': value,
                         'location': {'repository': value, 'path': value,
                                      'span': {'start': {'line': 2, 'column': 1}}}}],
    }
    before = deepcopy(report)
    output = renderer(report)
    assert output.count('\n') == line_count
    assert not any(c in output.replace('\n', '') for c in controls)
    assert 'Résumé 日本語 👩\u200d💻' in output
    assert r'\x1b' in output and r'\r\x0e' in output and r'\u202e' in output
    assert report == before
    assert json.loads(canonical_json(report)) == before


@pytest.mark.parametrize("command,target,error_type,prefix", [
    ("check", "check.check_corpus", SourceChangedError, "Cannot accept authoring checks [corpus.source-changed]: "),
    ("check", "check.check_corpus", ToolingConfigurationError, "Cannot run authoring checks: "),
    ("validate", "validate.validate_corpus", SourceChangedError, "Cannot accept corpus validation [corpus.source-changed]: "),
    ("validate", "validate.validate_corpus", ToolingConfigurationError, "Cannot run corpus validation: "),
    ("validate", "validate.validate_corpus", PolicyEvaluatorError, "Cannot run corpus validation: "),
    ("validate-model", "validate_files.validation_binding", InputError, "corpus.binding-invalid: "),
    ("validate-model", "validate_files.validation_binding", ValueError, "Cannot select model: "),
])
def test_operational_errors_use_one_escaped_stderr_line(command, target, error_type, prefix, monkeypatch, capsys, tmp_path):
    message = "First 日本語\nSecond\r\x1b[2K\x07\u202e"
    error = error_type("corpus.binding-invalid", message) if error_type is InputError else error_type(message)

    def fail(*args, **kwargs):
        raise error

    monkeypatch.setattr(f"continuous_assurance.cli.{target}", fail)
    root_option = "--source-root" if command == "validate-model" else "--corpus-root"
    assert main([command, root_option, str(tmp_path)], tooling_root=tmp_path) == 2
    output = capsys.readouterr()
    suffix = " For explicit selection use --corpus-root and --corpus-id." if error_type is ValueError else ""
    assert output.out == ""
    assert output.err == prefix + r"First 日本語\nSecond\r\x1b[2K\x07\u202e" + suffix + "\n"


def test_integrated_report_records_inputs_policies_checks_and_counts(validation_inputs):
    inputs = validation_inputs
    report = validate_corpus(inputs.selection, tooling_root=inputs.tooling)
    assert report["outcome"] == "pass", report
    assert report["coverage"] == "complete"
    assert report["phases"] == ["source", "compilation", "graph"]
    assert report["inputs"]["repositories"] == [
        {"id": "repo:corpus", "revision": inputs.git("rev-parse", "HEAD")},
        {"id": "repo:modeler", "source": "local-files"},
        {"id": "repo:semantic-areas", "source": "local-files"},
        {"id": "repo:tooling", "source": "local-files"},
    ]
    assert report["scope"]["perspectives"] == [
        "queue-system:architecture", "queue-system:domain",
    ]
    assert len(report["scope"]["files"]) == 3
    execution = report["execution"]
    assert execution["software_release"] == software_release()
    assert execution["compiler"] == "continuous_assurance.corpus_compiler"
    assert execution["projection"]["complete"]
    assert execution["projection"]["nodes"] > 10
    assert execution["projection"]["claims"] == 1
    assert execution["source"]["blocked"] == execution["graph"]["blocked"] == []
    assert "source-structure" in execution["source"]["completed"]
    assert "data.corpus.integrity.dependencies.diagnostics" in execution["graph"]["completed"]
    assert {p["owner"] for p in execution["policies"]} == {
        "corpus", "architecture", "domain",
    }
    for policy in execution["policies"]:
        assert policy["version"] == (
            software_release() if policy["owner"] == "corpus" else "0.2.1"
        )
        assert policy["source"] in policy["modules"]
        assert all(module in report["inputs"]["files"] for module in policy["modules"])
        assert policy["entrypoint"] in execution[policy["phase"]]["completed"]
    assert validate_payload(inputs.tooling, "validation-result", report) == []
    assert canonical_json(validate_corpus(inputs.selection, tooling_root=inputs.tooling)) == canonical_json(report)


@pytest.mark.parametrize("selection_type", [RepositorySelection, FilesystemRepositorySelection])
@pytest.mark.parametrize("path,include_valid", [
    ("./corpus-context.yaml", True), ("../context.yaml", True), ("", False),
])
def test_invalid_system_path_preserves_valid_reports(validation_inputs, selection_type, path, include_valid):
    inputs = validation_inputs
    valid_systems = inputs.selection.systems if include_valid else ()
    selection = replace(
        inputs.selection,
        repositories=(selection_type("repo:corpus", inputs.corpus),),
        systems=(*valid_systems, FileSelection("repo:corpus", path)),
    )
    for report in (
        check_corpus(selection, tooling_root=inputs.tooling).validation_result,
        validate_corpus(selection, tooling_root=inputs.tooling),
    ):
        assert validate_payload(inputs.tooling, "validation-result", report) == []
        assert report["outcome"] == "fail" and report["coverage"] == "partial"
        error, = (item for item in report["diagnostics"] if item["code"] == "corpus.input-path-invalid")
        assert error["code"] == "corpus.input-path-invalid"
        assert repr(path) in error["message"]
        assert "location" not in error
        assert report["inputs"]["systems"] == [source.binding() for source in valid_systems]
        assert len(report["scope"]["files"]) == (3 if include_valid else 0)
        assert report["scope"]["perspectives"] == (
            ["queue-system:architecture", "queue-system:domain"] if include_valid else []
        )


@pytest.mark.parametrize("arguments", [committed_arguments, filesystem_arguments])
@pytest.mark.parametrize("format", ["json", "text"])
def test_unqualified_build_is_a_failed_operation_without_a_report(
    validation_inputs, capsys, monkeypatch, arguments, format,
):
    from continuous_assurance.cli import validate

    inputs = validation_inputs
    payload = build_corpus(inputs.selection, tooling_root=inputs.tooling).to_payload()
    payload["snapshot"]["build_id"] = "00000000-0000-0000-0000-000000000000"
    message = "Snapshot and evidence must identify the same build."
    with pytest.raises(SnapshotQualificationError, match=message):
        CorpusBuildResult.from_payload(payload, tooling_root=inputs.tooling)

    def unqualified(*args, tooling_root):
        return CorpusBuildResult.from_payload(payload, tooling_root=tooling_root).validation_result

    monkeypatch.setattr(validate, "validate_corpus", unqualified)
    assert main(arguments(inputs, "--format", format), tooling_root=inputs.tooling) == 2
    output = capsys.readouterr()
    assert output.out == ""
    assert "Cannot run corpus validation:" in output.err
    assert message in output.err
    assert "Traceback" not in output.err


@pytest.mark.parametrize("format", ["json", "text"])
def test_incomplete_without_execution_evidence_is_nonzero(validation_inputs, capsys, monkeypatch, format):
    from continuous_assurance.cli import validate

    inputs = validation_inputs
    report = check_corpus(inputs.selection, tooling_root=inputs.tooling).validation_result
    assert report["outcome"] == "incomplete" and report["diagnostics"] == []
    assert "execution" not in report
    assert validate_payload(inputs.tooling, "validation-result", report) == []
    monkeypatch.setattr(validate, "validate_corpus", lambda *args, **kwargs: report)
    assert main(committed_arguments(inputs, "--format", format)) == 1
    output = capsys.readouterr()
    assert output.err == ""
    if format == "json":
        assert json.loads(output.out) == report
    else:
        assert "Corpus validation: incomplete; coverage: partial." in output.out
        assert "Execution evidence unavailable." in output.out


def test_dirty_checkout_is_a_failed_operation_without_an_accepted_report(validation_inputs, capsys):
    inputs = validation_inputs
    (inputs.corpus / "untracked.md").write_text("# Draft\n")
    assert main(committed_arguments(inputs, "--format", "json"), tooling_root=inputs.tooling) == 2
    output = capsys.readouterr()
    assert output.out == ""
    assert "corpus.source-changed" in output.err
    assert (inputs.corpus / "untracked.md").read_text() == "# Draft\n"


@pytest.mark.parametrize("command,message", [
    ("check", "Cannot run authoring checks:"),
    ("validate", "Cannot run corpus validation:"),
])
def test_incompatible_decoder_layout_uses_tooling_exit_status(validation_inputs, capsys, command, message):
    from continuous_assurance.source_layouts import load_layout
    from continuous_assurance.source_layouts.selection import layout_path

    inputs = validation_inputs
    path = layout_path(inputs.tooling, "semantic-area-layout")
    layout = yaml.safe_load(path.read_text())
    evidence = next(rule for rule in layout["markdown"]["facet"]["rules"] if rule["id"] == "evidence")
    evidence["id"] = "aspect-evidence"
    path.write_text(yaml.safe_dump(layout, sort_keys=False))
    assert load_layout(inputs.tooling, path) == layout  # Valid generic grammar, incompatible decoder output.

    args = [command, *committed_arguments(inputs, "--format", "json")[1:]]
    assert main(args, tooling_root=inputs.tooling) == 2
    output = capsys.readouterr()
    assert output.out == ""
    assert message in output.err
    assert "Semantic Area decoder requires facet.evidence" in output.err
    assert "Traceback" not in output.err


@pytest.mark.parametrize("command", ["check", "validate"])
def test_completion_source_failure_uses_no_report_exit_status(validation_inputs, capsys, monkeypatch, command):
    from continuous_assurance.corpus_sources.git import CheckoutGuard, SourceChangedError

    boundaries = []

    def changed(guard):
        boundaries.append(guard.revision)
        raise SourceChangedError("Checkout changed before accepting the result.")

    monkeypatch.setattr(CheckoutGuard, "verify_unchanged", changed)
    inputs = validation_inputs
    args = [command, *committed_arguments(inputs, "--format", "json")[1:]]
    assert main(args, tooling_root=inputs.tooling) == 2
    assert len(boundaries) == 1
    output = capsys.readouterr()
    assert output.out == ""
    assert "corpus.source-changed" in output.err


def test_text_explains_empty_selections_and_unexecuted_checks(validation_inputs, tmp_path):
    from dataclasses import replace
    from continuous_assurance.corpus_sources import RepositorySelection

    inputs = validation_inputs
    selection = replace(inputs.selection, repositories=(RepositorySelection("repo:corpus", tmp_path),), area_root=None)
    report = validate_corpus(selection, tooling_root=inputs.tooling)
    text = render_text(report)
    assert report["outcome"] == "fail"
    assert "Selected corpus commits (clean checkout required):\n  No repository revision could be selected." in text
    assert "Selected Semantic Area releases:\n  No Semantic Area release could be selected." in text
    # A fatal graph prerequisite has explicit text even with no completed checks.
    report["execution"]["graph"] = {"completed": [], "blocked": ["graph-facts"]}
    report["execution"]["projection"] = None
    assert validate_payload(inputs.tooling, "validation-result", report) == []
    text = render_text(report)
    assert "Projection: unavailable." in text
    assert "Graph checks completed:\n  No checks completed." in text
    assert "Graph checks or prerequisites blocked:\n  graph-facts" in text


def test_validate_does_not_accept_file_narrowing(validation_inputs):
    with pytest.raises(SystemExit) as error:
        main(committed_arguments(validation_inputs, "--file", "one.md"))
    assert error.value.code == 2


def test_execution_schema_rejects_invalid_evidence(validation_inputs):
    inputs = validation_inputs
    # Use real report evidence to keep its schema exercise aligned with the consumer.
    original = validate_corpus(inputs.selection, tooling_root=inputs.tooling)
    for fault in (
        "count", "version", "missing-evidence", "duplicate-check",
        "blocked-source", "blocked-graph", "partial-projection", "no-projection",
    ):
        report = deepcopy(original)
        evidence = report["execution"]
        if fault == "count":
            evidence["projection"]["nodes"] = -1
        elif fault == "version":
            evidence["policies"][0]["version"] = "latest"
        elif fault == "missing-evidence":
            del evidence["source"]["blocked"]
        elif fault == "duplicate-check":
            evidence["source"]["completed"] *= 2
        elif fault.startswith("blocked-"):
            evidence[fault.removeprefix("blocked-")]["blocked"] = ["unavailable-input"]
        elif fault == "partial-projection":
            evidence["projection"]["complete"] = False
        else:
            evidence["projection"] = None
        assert validate_payload(inputs.tooling, "validation-result", report), fault


def test_policy_binding_order_ignores_manifest_declaration_order(validation_inputs):
    inputs = validation_inputs
    before = validate_corpus(inputs.selection, tooling_root=inputs.tooling)
    manifest = inputs.tooling / "modelers/compact/semantic-areas/architecture/manifest.yaml"
    value = yaml.safe_load(manifest.read_text())
    value["policies"].reverse()
    manifest.write_text(yaml.safe_dump(value, sort_keys=False))
    after = validate_corpus(inputs.selection, tooling_root=inputs.tooling)
    policies = before["execution"]["policies"]
    assert len(policies) > len({(p["phase"], p["owner"], p["entrypoint"]) for p in policies})
    assert canonical_json(after) == canonical_json(before)


@pytest.mark.parametrize("phase", ["source", "graph"])
def test_integrated_phases_enforce_requested_perspectives(validation_inputs, monkeypatch, phase):
    from dataclasses import replace
    from continuous_assurance.corpus_snapshots import build as corpus_validation, preparation

    inputs = validation_inputs
    missing = "queue-system:architecture"
    if phase == "source":
        evaluate = corpus_validation.evaluate_source

        def omit(prepared, *args, **kwargs):
            declarations = replace(prepared.declarations, declarations=tuple(
                d for d in prepared.declarations.declarations if d.value.get("id") != missing
            ))
            return evaluate(replace(prepared, declarations=declarations), *args, **kwargs)

        monkeypatch.setattr(corpus_validation, "evaluate_source", omit)
    else:
        compile = preparation.compile_sources

        def omit(*args, **kwargs):
            compiled = compile(*args, **kwargs)
            compiled.graph_facts["nodes"] = [
                n for n in compiled.graph_facts["nodes"] if n["id"] != missing
            ]
            return compiled

        monkeypatch.setattr(preparation, "compile_sources", omit)
    report = validate_corpus(inputs.selection, tooling_root=inputs.tooling)
    assert missing in report["scope"]["perspectives"]
    assert report["outcome"] == "fail" and report["coverage"] == "partial"
    assert f"{phase}-scope" in report["execution"][phase]["blocked"]
    assert any(d["code"] == "corpus.integrity-input-invalid"
               and d["pointer"] == "/scope/perspectives" for d in report["diagnostics"])


@pytest.mark.parametrize("content", [b"broken: [", b"[]", b"\xff"])
def test_unusable_context_cannot_supply_perspective_scope(validation_inputs, content):
    inputs = validation_inputs
    (inputs.corpus / "corpus-context.yaml").write_bytes(content)
    inputs.commit()
    report = validate_corpus(inputs.selection, tooling_root=inputs.tooling)
    assert report["scope"]["perspectives"] == []
    assert report["scope"]["files"] == []  # Invalid metadata stops layout member discovery.
    assert report["outcome"] == "fail" and report["coverage"] == "partial"
