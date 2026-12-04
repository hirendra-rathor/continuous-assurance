"""Verify Perspective availability with the real compiler and shared policy suite.

The tests distinguish capture, declaration, policy, and dependency failures;
independent complete Perspectives must remain available in partial builds.
"""

import yaml
import pytest
import shutil
from dataclasses import replace
from copy import deepcopy

from tests.contract_test_support import initialize_git_repository, run_git

from continuous_assurance.corpus_snapshots import build_corpus, validate_snapshot
from continuous_assurance.contract_validation.schemas import validate_payload
from continuous_assurance.corpus_snapshots import build
from continuous_assurance.corpus_snapshots import availability as scope_module
from continuous_assurance.corpus_preparation import contexts as context_inventory
from continuous_assurance.corpus_sources import RepositorySelection
from continuous_assurance.source_models import FileSelection


ARCHITECTURE = "perspective:architecture"
DOMAIN = "perspective:domain"


def availability(inputs):
    result = build_corpus(inputs.selection, tooling_root=inputs.tooling)
    assert validate_payload(inputs.tooling, "corpus-build-result", result.to_payload()) == []
    if result.snapshot is not None:
        assert validate_snapshot(result.snapshot.to_payload(), tooling_root=inputs.tooling) == []
    return result, {item["perspective"]: item for item in result.validation_result["perspectives"]}


def test_complete_scopes_retain_executed_checks_and_declared_dependencies(validation_inputs):
    result, scopes = availability(validation_inputs)
    assert result.validation_result["outcome"] == "pass"
    assert scopes[ARCHITECTURE]["dependencies"] == [DOMAIN]
    assert scopes[DOMAIN]["dependencies"] == []
    for item in scopes.values():
        assert item["available"]
        assert item["coverage"] == item["compilation"] == "complete"
        assert item["source"]["completed"]
        assert item["graph"]["completed"]
        assert item["blocked_dependencies"] == []


@pytest.mark.parametrize("separator", ["\u0085", "\u2028", "\u2029"])
def test_unicode_context_values_preserve_locations_and_availability(validation_inputs, separator):
    inputs = validation_inputs
    path = inputs.corpus / "corpus-context.yaml"
    text = path.read_text().replace("title: Queue system", f'title: "before{separator}after"')
    text = text.replace("title: domain", f'title: "domain{separator}title{separator}end"')
    path.write_text(text)
    inputs.commit()
    result, scopes = availability(inputs)
    assert result.validation_result["outcome"] == "pass", result.validation_result["diagnostics"]
    assert all(scope["available"] for scope in scopes.values())
    for identity in ("model:system", DOMAIN):
        node = next(node for node in result.graph_facts["nodes"] if node["id"] == identity)
        expected_line = next(index for index, line in enumerate(text.split("\n"), 1)
                             if (line.startswith("title:") if identity == "model:system" else line == "- id: " + identity))
        assert node["location"]["span"]["start"] == {"line": expected_line, "column": 8 if identity == "model:system" else 3}


def test_partial_compilation_does_not_hide_independent_perspective(validation_inputs):
    inputs = validation_inputs
    inputs.edit("architecture/decision/queue-capacity.md", "\nadopted\n", "\ninvalid\n")
    result, scopes = availability(inputs)
    assert not result.graph_facts["complete"]
    assert scopes[ARCHITECTURE]["compilation"] == "partial"
    assert not scopes[ARCHITECTURE]["available"]
    assert scopes[ARCHITECTURE]["diagnostics"]
    assert scopes[DOMAIN]["available"]
    assert scopes[DOMAIN]["validation"] == "pass"
    assert scopes[DOMAIN]["scope"]["perspectives"] == [DOMAIN]


def test_upstream_failure_reports_dependency_blocker(validation_inputs):
    inputs = validation_inputs
    inputs.edit("domain/lifecycle/work-retry.md", "\nfalse\n", "\ninvalid\n")
    _, scopes = availability(inputs)
    assert scopes[DOMAIN]["compilation"] == "partial"
    assert not scopes[DOMAIN]["available"]
    assert not scopes[ARCHITECTURE]["available"]
    assert scopes[ARCHITECTURE]["blocked_dependencies"] == [DOMAIN]


def test_unreadable_markdown_preserves_independent_coverage(validation_inputs):
    inputs = validation_inputs
    (inputs.corpus / "architecture/decision/queue-capacity.md").write_bytes(b"\xff")
    inputs.commit()
    _, scopes = availability(inputs)
    assert not scopes[ARCHITECTURE]["available"]
    assert any(d["code"] == "corpus.markdown-unusable" for d in scopes[ARCHITECTURE]["diagnostics"])
    assert scopes[DOMAIN]["available"]


def test_shared_context_failure_cannot_claim_scope_coverage(validation_inputs):
    inputs = validation_inputs
    path = inputs.corpus / "source.yaml"
    source = yaml.safe_load(path.read_text())
    source["binding"]["repository"] = "repo:undeclared"
    path.write_text(yaml.safe_dump(source))
    inputs.commit()
    _, scopes = availability(inputs)
    assert set(scopes) == {ARCHITECTURE, DOMAIN}
    assert all(not item["available"] and item["coverage"] == "partial" for item in scopes.values())


def test_missing_selected_file_preserves_independent_capture(validation_inputs):
    inputs = validation_inputs
    inputs.selection = replace(inputs.selection, repositories=(replace(
        inputs.selection.repositories[0], files=(
            "architecture/decision/missing.md", "domain/lifecycle/work-retry.md",
        ),
    ),))
    result, scopes = availability(inputs)
    assert result.loading == "partial"
    assert not scopes[ARCHITECTURE]["available"]
    assert scopes[DOMAIN]["available"]


def test_policy_failure_is_distinct_from_complete_compilation(validation_inputs):
    inputs = validation_inputs
    # A terminal state with an outgoing transition is structurally well formed;
    # the area's graph policy rejects its lifecycle semantics.
    inputs.edit("domain/lifecycle/work-retry.md", "\nfalse\n", "\ntrue\n")
    result, scopes = availability(inputs)
    assert result.compilation == "complete"
    assert scopes[DOMAIN]["compilation"] == "complete"
    assert scopes[DOMAIN]["validation"] == "fail"
    assert not scopes[DOMAIN]["available"]
    assert scopes[ARCHITECTURE]["blocked_dependencies"] == [DOMAIN]


def test_successful_scope_diagnostics_include_only_their_dependency_closure(validation_inputs):
    inputs = validation_inputs
    policy = inputs.tooling / "modelers/compact/semantic-areas/architecture/validation-policy/graph.rego"
    policy.write_text(policy.read_text() + '''
diagnostics contains object.union(
    issue(node, "architecture.review-warning", "Review the architecture decision."),
    {"severity": "warning"},
) if {
    some node in input.nodes
    node.node_kind == "facet"
    node.facet_kind == "architecture:decision"
}
''')
    result, scopes = availability(inputs)
    assert result.validation_result["outcome"] == "pass"
    assert {d["severity"] for d in result.validation_result["diagnostics"]} == {"warning"}
    assert scopes[ARCHITECTURE]["diagnostics"]
    assert scopes[DOMAIN]["diagnostics"] == []
    assert all(item["available"] for item in scopes.values())


@pytest.mark.parametrize(("condition", "graph_calls"), [("pass", 1), ("partial", 2), ("policy-failure", 2)])
def test_build_reuses_scope_discovery_and_only_applicable_graph_evidence(validation_inputs, monkeypatch, condition, graph_calls):
    inputs = validation_inputs
    if condition == "partial":
        inputs.edit("architecture/decision/queue-capacity.md", "\nadopted\n", "\ninvalid\n")
    elif condition == "policy-failure":
        inputs.edit("domain/lifecycle/work-retry.md", "\nfalse\n", "\ntrue\n")
    decode = context_inventory.read_context
    evaluate = build.evaluate_graph
    contexts, evaluations = [], []

    def decode_once(*args):
        contexts.append(args[1].source)
        return decode(*args)

    def evaluate_once(*args, **kwargs):
        evaluations.append(kwargs["scope"])
        return evaluate(*args, **kwargs)

    monkeypatch.setattr(context_inventory, "read_context", decode_once)
    monkeypatch.setattr(build, "evaluate_graph", evaluate_once)
    monkeypatch.setattr(scope_module, "evaluate_graph", evaluate_once)
    result, scopes = availability(inputs)
    assert len(contexts) == len(result.validation_result["inputs"]["systems"]) == 1
    assert len(evaluations) == graph_calls
    assert scopes[DOMAIN]["available"] == (condition != "policy-failure")
    assert scopes[ARCHITECTURE]["available"] == (condition == "pass")


@pytest.mark.parametrize("member", ["manifest.yaml", "semantic-model.md", "validation-policy/graph.rego"])
def test_missing_area_member_preserves_independent_perspective(validation_inputs, member):
    inputs = validation_inputs
    (inputs.selection.area_root / "architecture" / member).unlink()
    result, scopes = availability(inputs)
    assert result.validation_result["outcome"] == "fail"
    assert not scopes[ARCHITECTURE]["available"]
    assert scopes[DOMAIN]["available"], scopes[DOMAIN]
    assert any(d.get("location", {}).get("repository") == "repo:semantic-areas"
               for d in result.loading_diagnostics)


@pytest.mark.parametrize("fault", ["unreadable", "missing-dependency"])
def test_invalid_unrelated_package_does_not_hide_corpus_perspectives(validation_inputs, fault):
    extra = validation_inputs.selection.area_root / "unrelated"
    if fault == "unreadable":
        extra.mkdir()
        (extra / "manifest.yaml").write_text("broken: [")
    else:
        import shutil
        shutil.copytree(validation_inputs.selection.area_root / "domain", extra)
        for path in extra.rglob("*"):
            if path.is_file():
                path.write_text(path.read_text().replace("domain", "unrelated")
                                .replace("domain", "unrelated"))
        path = extra / "manifest.yaml"
        value = yaml.safe_load(path.read_text())
        value["dependencies"] = [{"target": "area:missing", "accepts": "0.2.0"}]
        path.write_text(yaml.safe_dump(value))
    result, scopes = availability(validation_inputs)
    assert not result.validation_result["outcome"] == "pass"
    assert scopes[ARCHITECTURE]["available"] and scopes[DOMAIN]["available"]


@pytest.mark.parametrize("path", ["architecture/notes.md", "architecture/decision/Unexpected-Facet.md"])
def test_malformed_perspective_member_keeps_independent_scope_available(validation_inputs, path):
    inputs = validation_inputs
    (inputs.corpus / path).write_text("# Unexpected member\n")
    inputs.commit()
    result, scopes = availability(inputs)
    assert result.validation_result["outcome"] == "fail"
    assert not scopes[ARCHITECTURE]["available"]
    assert any(d["code"] == "corpus.input-selection-invalid" and d["location"]["path"] == path
               for d in scopes[ARCHITECTURE]["diagnostics"])
    assert scopes[DOMAIN]["available"], scopes[DOMAIN]
    assert not any(d.get("location", {}).get("path") == path for d in scopes[DOMAIN]["diagnostics"])
    assert result.snapshot is not None
