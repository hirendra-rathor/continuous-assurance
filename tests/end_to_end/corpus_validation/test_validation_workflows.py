"""Qualify the public validation command across corpus maintenance workflows.

Temporary Git corpora, captured area resources, and real OPA exercise the complete
path. Capture-mismatch cases inject corruption only at an existing package seam;
the production compiler and policies still own its rejection.
"""

import json
import os
import subprocess
import sys
from dataclasses import replace

import pytest
import yaml

from continuous_assurance import corpus_validation
from continuous_assurance.corpus_snapshots import preparation as snapshot_preparation
from continuous_assurance.contract_validation.schemas import validate_payload
from continuous_assurance.corpus_sources import RepositorySelection, SourceChangedError
from continuous_assurance.source_models import FileSelection
from tests.toolchain_test_support import copy_toolchain
from tests.contract_test_support import corpus_state, initialize_git_repository


@pytest.fixture
def command(validation_inputs, repository, tmp_path):
    inputs = validation_inputs
    copy_toolchain(repository, inputs.tooling)

    def invoke(*extra):
        completed = subprocess.run(
            [sys.executable, "-m", "continuous_assurance", "validate",
             "--corpus-root", str(inputs.corpus),
             "--area-root", str(inputs.tooling / "modelers/compact/semantic-areas"),
             "--format", "json", *extra],
            cwd=tmp_path,
            env={**os.environ, "PYTHONPATH": os.pathsep.join(map(str, (
                inputs.tooling / "src", inputs.tooling,
            )))},
            capture_output=True, text=True, timeout=60,
        )
        assert completed.stderr == "", completed.stderr
        report = json.loads(completed.stdout)
        assert validate_payload(inputs.tooling, "validation-result", report) == []
        assert completed.returncode == (0 if report["outcome"] == "pass" else 1)
        return report

    return invoke


def test_command_imports_copied_runtime(validation_inputs, command, tmp_path):
    inputs = validation_inputs
    # Exercise the copied runtime with editable hooks and repository schema commands unavailable.
    completed = subprocess.run(
        [sys.executable, "-c", """
import json, sys
sys.meta_path[:] = [finder for finder in sys.meta_path
                   if not finder.__module__.startswith('__editable__')]
sys.modules.update(dict.fromkeys(('tools.validate_schemas', 'tools.schema_uris', 'tools.yaml_loader')))
import continuous_assurance.contract_validation.schemas
import continuous_assurance.integrity_engine.policies as policies
import continuous_assurance.yaml_loader as yaml_loader
print(json.dumps([policies.__file__, yaml_loader.__file__]))
"""],
        cwd=tmp_path,
        env={**os.environ, "PYTHONPATH": os.pathsep.join(map(str, (
            inputs.tooling / "src", inputs.tooling,
        )))},
        capture_output=True, text=True, timeout=30,
    )
    assert completed.returncode == 0, completed.stderr
    assert json.loads(completed.stdout) == [
        str(inputs.tooling / "src/continuous_assurance/integrity_engine/policies.py"),
        str(inputs.tooling / "src/continuous_assurance/yaml_loader.py"),
    ]


@pytest.mark.parametrize("invalid", [False, True])
def test_cli_is_repeatable_and_preserves_the_clean_checkout(validation_inputs, command, invalid):
    inputs = validation_inputs
    if invalid:
        inputs.edit("domain/lifecycle/work-retry.md", "\nfalse\n", "\ntrue\n")
    revision = inputs.git("rev-parse", "HEAD")
    before = corpus_state(inputs)
    first = command("--revision", revision)
    assert first == command("--revision", revision)
    assert first["outcome"] == ("fail" if invalid else "pass")
    assert first["inputs"]["repositories"][0]["revision"] == revision
    assert first["coverage"] == "complete"
    assert corpus_state(inputs) == before


@pytest.mark.parametrize("fault, code", [
    ("direction", "corpus.dependency-direction-invalid"),
    ("version", "corpus.context-invalid"),
    ("endpoint", "corpus.reference-kind-invalid"),
])
def test_cross_perspective_failures_have_source_locations(validation_inputs, command, fault, code):
    inputs = validation_inputs
    context_path = inputs.corpus / "corpus-context.yaml"
    context = yaml.safe_load(context_path.read_text())
    if fault == "direction":
        context["perspective"][0]["depends_on"] = []
        context["perspective"][1]["depends_on"] = [
            {"target": "queue-system:architecture"},
        ]
    elif fault == "version":
        context["perspective"][0]["version"] = "0.9.0"
    else:
        path = inputs.corpus / "architecture/decision/queue-capacity.md"
        path.write_text(path.read_text().replace(
            "corpus:/architecture/subsystem/queue.md#responsibility-allocation",
            "corpus:/domain/lifecycle/work-retry.md#state",
        ))
    context_path.write_text(yaml.safe_dump(context, sort_keys=False))
    inputs.commit()
    report = command()
    findings = [d for d in report["diagnostics"] if d["code"] == code]
    assert findings, report
    assert report["outcome"] == "fail"
    assert all(d.get("location") for d in findings)
    assert all(d["location"]["repository"] == "repo:corpus" for d in findings)


def test_independent_failures_aggregate_and_missing_inputs_remain_partial(validation_inputs, command):
    inputs = validation_inputs
    (inputs.corpus / "architecture/subsystem/queue.md").unlink()
    path = inputs.corpus / "domain/lifecycle/work-retry.md"
    path.write_text(path.read_text().replace("\nfalse\n", "\nmaybe\n"))
    inputs.commit()
    report = command()
    assert {"corpus.reference-unresolved", "corpus.field-value-invalid"} <= {
        d["code"] for d in report["diagnostics"]
    }
    assert report["coverage"] == "partial" and report["outcome"] == "fail"
    assert not report["execution"]["projection"]["complete"]
    assert report["execution"]["graph"]["blocked"]


@pytest.mark.parametrize("fault", ["source-text", "context-text", "revision"])
def test_mixed_inputs_cannot_pass_integrated_validation(validation_inputs, monkeypatch, fault):
    inputs = validation_inputs
    parse = snapshot_preparation.parse_sources

    def corrupt(loaded):
        facts, errors = parse(loaded)
        if fault == "revision":
            facts["inputs"]["repositories"][0]["revision"] = "a" * 40
        elif fault == "context-text":
            facts["metadata"][0]["text"] += "\n"
        else:
            facts["documents"][0]["text"] += "\n"
        return facts, errors

    monkeypatch.setattr(snapshot_preparation, "parse_sources", corrupt)
    report = corpus_validation.validate_corpus(inputs.selection, tooling_root=inputs.tooling)
    assert report["outcome"] == "fail" and report["coverage"] == "partial"
    assert report["execution"]["projection"] is None
    assert report["scope"]["perspectives"] == [
        "queue-system:architecture", "queue-system:domain",
    ]
    assert "corpus.compilation-input-invalid" in {d["code"] for d in report["diagnostics"]}
    assert report["execution"]["graph"]["completed"] == []


@pytest.mark.parametrize("advance_commit", [False, True])
def test_policy_capture_is_stable_but_corpus_changes_reject_the_run(
    validation_inputs, monkeypatch, advance_commit,
):
    inputs = validation_inputs
    original = corpus_validation.validate_corpus(inputs.selection, tooling_root=inputs.tooling)
    parse = snapshot_preparation.parse_sources

    def advance(loaded):
        if advance_commit:
            inputs.edit("architecture/decision/queue-capacity.md", "\nadopted\n", "\ninvalid\n")
        policy = inputs.tooling / "modelers/compact/semantic-areas/architecture/validation-policy/graph.rego"
        policy.write_text(policy.read_text() + "\nbroken Rego\n")
        return parse(loaded)

    monkeypatch.setattr(snapshot_preparation, "parse_sources", advance)
    if advance_commit:
        with pytest.raises(SourceChangedError) as failure:
            corpus_validation.validate_corpus(inputs.selection, tooling_root=inputs.tooling)
        assert failure.value.code == "corpus.source-changed"
    else:
        assert corpus_validation.validate_corpus(inputs.selection, tooling_root=inputs.tooling) == original
    monkeypatch.setattr(snapshot_preparation, "parse_sources", parse)
    new = corpus_validation.validate_corpus(inputs.selection, tooling_root=inputs.tooling)
    assert new["outcome"] == "fail" and new["coverage"] == "partial"
    if advance_commit:
        assert new["inputs"]["repositories"] != original["inputs"]["repositories"]
        assert "corpus.field-value-invalid" in {d["code"] for d in new["diagnostics"]}
    else:
        assert new["inputs"]["repositories"] == original["inputs"]["repositories"]
        assert "corpus.policy-evaluation-failed" in {d["code"] for d in new["diagnostics"]}


def test_same_release_partial_maintenance_checks_retained_content(validation_inputs, command):
    inputs = validation_inputs
    before = command()
    retained = (inputs.corpus / "architecture/subsystem/queue.md").read_bytes()
    inputs.edit("architecture/decision/queue-capacity.md", "Use a bounded queue", "Use a bounded, measured queue")
    after = command()
    assert before["outcome"] == after["outcome"] == "pass"
    assert before["inputs"]["areas"] == after["inputs"]["areas"]
    assert before["scope"] == after["scope"]
    assert (inputs.corpus / "architecture/subsystem/queue.md").read_bytes() == retained
    # An unchanged consumer still references the renamed Aspect.
    inputs.edit("architecture/decision/queue-capacity.md", "## Choice", "## Renamed Choice")
    report = command()
    assert report["outcome"] == "fail"
    assert any(d["location"]["path"] == "architecture/subsystem/queue.md"
               for d in report["diagnostics"] if d.get("location"))


@pytest.fixture
def two_systems(validation_inputs):
    inputs = validation_inputs
    originals = {p.relative_to(inputs.corpus): p.read_text()
                 for p in inputs.corpus.rglob("*") if p.is_file() and ".git" not in p.parts}
    for relative, text in originals.items():
        for system in ("queue", "batch"):
            target = inputs.corpus / system / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            if system == "batch":
                text = text.replace("queue-system", "batch-system").replace("demo:evidence/design", "demo:evidence/batch")
                # Distinct bound sources share a capture repository; source.yaml
                # owns modeled Repository identity, independently of capture provenance.
                text = text.replace("repo:corpus", "repo:batch")
            target.write_text(text)
        (inputs.corpus / relative).unlink()
    inputs.commit()
    return inputs


def test_missing_context_does_not_expand_cli_scope(two_systems, command):
    inputs = two_systems
    (inputs.corpus / "stray").mkdir()
    (inputs.corpus / "stray/unrelated.md").write_text("Unselected Markdown")
    (inputs.corpus / "queue/corpus-context.yaml").unlink()
    inputs.commit()
    failed = command("--system", "queue/corpus-context.yaml")
    assert failed["outcome"] == "fail" and failed["coverage"] == "partial"
    assert failed["scope"] == {"files": [], "perspectives": []}
    mixed = command("--system", "queue/corpus-context.yaml", "--system", "batch/corpus-context.yaml")
    assert mixed["outcome"] == "fail" and mixed["coverage"] == "partial"
    assert len(mixed["scope"]["files"]) == 3
    assert all(f["path"].startswith("batch/") for f in mixed["scope"]["files"])
    assert mixed["scope"]["perspectives"] == ["batch-system:architecture", "batch-system:domain"]
    assert "source-structure" in mixed["execution"]["source"]["completed"]
    assert "source-declarations" not in mixed["execution"]["source"]["blocked"]
    assert not any(d.get("location", {}).get("path") == "stray/unrelated.md"
                   for d in mixed["diagnostics"])


@pytest.mark.parametrize("independent_fault", [False, True])
def test_unsupported_layout_preserves_independent_system_validation(two_systems, command, independent_fault):
    inputs = two_systems
    inputs.edit("batch/corpus-context.yaml", "layout_version: 0.8.0", "layout_version: 9.0.0")
    if independent_fault:
        inputs.edit("queue/architecture/decision/queue-capacity.md", "\nadopted\n", "\ninvalid\n")
    report = command("--system", "queue/corpus-context.yaml", "--system", "batch/corpus-context.yaml")
    assert report["outcome"] == "fail" and report["coverage"] == "partial"
    expected = {"corpus.context-invalid"}
    if independent_fault:
        expected.add("corpus.field-value-invalid")
    codes = {d["code"] for d in report["diagnostics"]}
    if independent_fault:
        # Invalid content also invalidates its real references in the same system.
        assert expected <= codes
    else:
        assert codes == expected
    mismatch = next(d for d in report["diagnostics"] if d["code"] == "corpus.context-invalid")
    assert mismatch["location"]["path"] == "batch/corpus-context.yaml"
    assert [d for d in report["diagnostics"]
            if d.get("location", {}).get("path", "").startswith("batch/")] == [mismatch]
    scopes = {p["perspective"]: p for p in report["perspectives"]}
    assert set(scopes) == {f"{system}-system:{perspective}"
                           for system in ("queue", "batch") for perspective in ("domain", "architecture")}
    assert scopes["queue-system:domain"]["available"]
    assert scopes["queue-system:architecture"]["available"] is not independent_fault
    for identity, perspective in scopes.items():
        if identity.startswith("batch-system:"):
            assert not perspective["available"]
            assert mismatch in perspective["diagnostics"]
        else:
            assert mismatch not in perspective["diagnostics"]


@pytest.mark.parametrize("failure", ["schema", "yaml"])
def test_untrusted_context_blocks_possible_same_repository_contributors(two_systems, command, failure):
    inputs = two_systems
    path = inputs.corpus / "batch/corpus-context.yaml"
    if failure == "schema":
        value = yaml.safe_load(path.read_text())
        value["unexpected"] = "Invalid context metadata"
        path.write_text(yaml.safe_dump(value, sort_keys=False))
    else:
        path.write_text("invalid: [\n")
    inputs.commit()
    report = command("--system", "queue/corpus-context.yaml", "--system", "batch/corpus-context.yaml")
    assert report["outcome"] == "fail" and report["coverage"] == "partial"
    code = "corpus.schema-invalid" if failure == "schema" else "corpus.context-invalid"
    fault, = [d for d in report["diagnostics"] if d["code"] == code]
    assert fault["location"]["path"] == "batch/corpus-context.yaml"
    scopes = {p["perspective"]: p for p in report["perspectives"]}
    assert set(scopes) == {"queue-system:architecture", "queue-system:domain"}
    for perspective in scopes.values():
        assert not perspective["available"]
        assert perspective["compilation"] == "partial"
        assert fault in perspective["diagnostics"]


@pytest.mark.parametrize("release", ["0.2.2", "0.3.0"])
def test_area_upgrade_checks_all_applicable_perspectives_and_retained_content(two_systems, command, release):
    inputs = two_systems
    flags = ["--system", "queue/corpus-context.yaml", "--system", "batch/corpus-context.yaml"]
    initial = command(*flags)
    assert initial["outcome"] == "pass", initial
    assert len(initial["scope"]["perspectives"]) == 4
    assert len(initial["scope"]["files"]) == 6
    manifest = inputs.tooling / "modelers/compact/semantic-areas/architecture/manifest.yaml"
    value = yaml.safe_load(manifest.read_text())
    value["version"] = release
    manifest.write_text(yaml.safe_dump(value, sort_keys=False))
    policy = inputs.tooling / "modelers/compact/semantic-areas/architecture/validation-policy/graph.rego"
    policy.write_text(policy.read_text() + '''
diagnostics contains issue(node, "architecture.boundary-scope-too-short", "The upgraded contract requires at least 100 characters of scope explanation.") if {
    some node in input.nodes
    node.aspect_kind == "architecture:subsystem:boundary"
    count(node.content.scope._text) < 100
}
''')

    def adopt(system):
        context_path = inputs.corpus / system / "corpus-context.yaml"
        context = yaml.safe_load(context_path.read_text())
        context["perspective"][0]["version"] = release
        context_path.write_text(yaml.safe_dump(context, sort_keys=False))

    adopt("queue")
    inputs.commit()
    mixed = command(*flags)
    assert mixed["outcome"] == "fail"
    assert any(
        d["code"] == "corpus.context-invalid"
        and d["location"]["path"] == "batch/corpus-context.yaml"
        for d in mixed["diagnostics"]
    )
    adopt("batch")
    inputs.commit()
    relabelled = command(*flags)
    findings = [d for d in relabelled["diagnostics"] if d["code"] == "architecture.boundary-scope-too-short"]
    assert {d["subject"] for d in findings} == {
        "queue-system:architecture:subsystem/queue:boundary",
        "batch-system:architecture:subsystem/queue:boundary",
    }
    assert relabelled["coverage"] == "complete" and relabelled["outcome"] == "fail"
    for system in ("queue", "batch"):
        inputs.edit(f"{system}/architecture/subsystem/queue.md",
                    "Admit work into the queue and make admitted work available to workers.",
                    "Admit work into the queue and make admitted work available to workers. The boundary includes admission and overload handling only.")
    conforming = command(*flags)
    assert conforming["outcome"] == "pass", conforming
    assert conforming["scope"] == initial["scope"]
    assert next(a["version"] for a in conforming["inputs"]["areas"] if a["id"] == "area:architecture") == release
