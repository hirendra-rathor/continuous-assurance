"""Verify shared graph preparation and authoring validation with real compiler inputs.

These integration cases preserve complete and partial reports while checking
that fact shapes, declarations, and governing definitions are prepared once.
Preparation runs without OPA; full builds use real OPA policies. Boundary tests
inject mismatched facts and prohibit acquisition to exercise captured-input reuse.
The standalone decoder comparison covers conventional model-path selection.
The shared schema suite owns mutation, resource, and scope-isolation cases.
"""

from collections import Counter
from dataclasses import replace
import json
import shutil
from types import SimpleNamespace

import pytest

from continuous_assurance.contract_validation import schemas
from continuous_assurance.corpus_compiler import compilation_selection, compile_corpus
from continuous_assurance.corpus_snapshots import (
    build_corpus, build_loaded_sources, prepare_graph, prepare_loaded_graph,
)
from continuous_assurance.corpus_snapshots import build, preparation
from continuous_assurance.corpus_sources import FilesystemRepositorySelection, load_sources
from continuous_assurance.corpus_sources.git import SourceChangedError
from continuous_assurance.integrity_engine import integrity_selection
from continuous_assurance.repository_files import ToolingConfigurationError


def test_graph_preparation_needs_neither_opa_nor_shared_policy_assets(compilation_inputs, monkeypatch):
    from continuous_assurance.integrity_engine import engine

    inputs = compilation_inputs  # This fixture omits the shared policy suite.
    monkeypatch.setenv("OPA", str(inputs.tooling / "missing-opa"))

    def forbidden(*args, **kwargs):
        raise AssertionError("Graph preparation must not prepare or evaluate integrity policies")

    for name in ("prepare_policies", "evaluate_source", "evaluate_graph"):
        monkeypatch.setattr(build, name, forbidden)
    monkeypatch.setattr(engine, "evaluate_bundle", forbidden)
    stages = []
    result = prepare_graph(inputs.selection, tooling_root=inputs.tooling, on_stage=stages.append)
    assert stages == ["loading", "compiling"]
    assert result.prepared.loaded.policy_suite is None
    assert result.compiled.graph_facts["complete"] and not result.compiled.diagnostics
    state = next(n for n in result.compiled.graph_facts["nodes"]
                 if n["id"] == "queue-system:domain:lifecycle/work-retry:state")
    assert state["content"]["terminal"]["_value"] is False
    assert {s.perspective for s in result.compiled.scopes} == {
        "queue-system:architecture", "queue-system:domain",
    }


@pytest.mark.parametrize("fault", [None, "source", "graph"])
def test_preparation_and_full_build_share_graphs_but_only_build_validates(validation_inputs, fault):
    inputs = validation_inputs
    if fault == "source":
        inputs.edit("architecture/decision/queue-capacity.md", "\nadopted\n", "\ninvalid\n")
    elif fault == "graph":
        inputs.edit("domain/lifecycle/work-retry.md", "\nfalse\n", "\ntrue\n")
    loaded = load_sources(compilation_selection(integrity_selection(inputs.selection)), tooling_root=inputs.tooling)
    graph = prepare_loaded_graph(loaded, tooling_root=inputs.tooling)
    result = build_loaded_sources(loaded, tooling_root=inputs.tooling)
    assert result.graph_facts == graph.compiled.graph_facts
    assert result.compilation == ("partial" if fault == "source" else "complete")
    report = result.validation_result
    assert report["outcome"] == ("fail" if fault else "pass")
    assert report["coverage"] == ("partial" if fault == "source" else "complete")
    assert "source-structure" in report["execution"]["source"]["completed"]
    assert "data.corpus.integrity.dependencies.diagnostics" in report["execution"]["graph"]["completed"]
    codes = {d["code"] for d in report["diagnostics"]}
    if fault == "source":
        assert "corpus.field-value-invalid" in codes
        assert "source-declarations" in report["execution"]["source"]["blocked"]
        assert any(n["id"] == "queue-system:domain:lifecycle/work-retry:state"
                   for n in graph.compiled.graph_facts["nodes"])
    elif fault == "graph":
        assert not graph.compiled.diagnostics
        assert "domain.transition-invalid" in codes


def test_preparation_uses_captured_local_files_without_reacquisition(compilation_inputs, monkeypatch):
    inputs = compilation_inputs
    selection = replace(inputs.selection, repositories=(FilesystemRepositorySelection("repo:corpus", inputs.corpus),))
    loaded = load_sources(compilation_selection(selection), tooling_root=inputs.tooling)
    baseline = prepare_loaded_graph(loaded, tooling_root=inputs.tooling)
    shutil.rmtree(inputs.corpus)
    shutil.rmtree(inputs.tooling / "modelers/compact/semantic-areas")

    def forbidden(*args, **kwargs):
        raise AssertionError("Preparing captured inputs must not acquire them again")

    monkeypatch.setattr(preparation, "load_sources", forbidden)
    retained = prepare_loaded_graph(loaded, tooling_root=inputs.tooling)
    assert retained.compiled.graph_facts == baseline.compiled.graph_facts
    assert retained.prepared.source_facts == baseline.prepared.source_facts
    assert retained.prepared.declarations == baseline.prepared.declarations
    assert {"id": "repo:corpus", "source": "local-files"} in retained.compiled.graph_facts["inputs"]["repositories"]


def test_preparation_rejects_mixed_capture_and_retains_diagnostics(compilation_inputs, monkeypatch):
    parse = preparation.parse_sources

    def corrupt(loaded):
        facts, diagnostics = parse(loaded)
        facts["documents"][0]["text"] += "\nNot captured.\n"
        return facts, diagnostics

    monkeypatch.setattr(preparation, "parse_sources", corrupt)
    result = prepare_graph(compilation_inputs.selection, tooling_root=compilation_inputs.tooling)
    assert not result.prepared.usable and result.compiled.graph_facts is None
    assert "corpus.compilation-input-invalid" in {d["code"] for d in result.compiled.diagnostics}


@pytest.mark.parametrize("fault", ["tooling", "schema"])
def test_preparation_preserves_configuration_failure_boundary(compilation_inputs, fault):
    inputs = compilation_inputs
    if fault == "tooling":
        (inputs.tooling / "product/design/architecture-specification.md").unlink()
        error = ToolingConfigurationError
    else:
        (inputs.tooling / "contracts/continuous-assurance/schemas/source-facts.schema.yaml").write_text("invalid")
        error = schemas.SchemaConfigurationError
    with pytest.raises(error):
        prepare_graph(inputs.selection, tooling_root=inputs.tooling)


def test_preparation_checks_committed_capture_after_compilation(compilation_inputs, monkeypatch):
    inputs = compilation_inputs
    compile_sources = preparation.compile_sources

    def changed_after_compile(*args, **kwargs):
        result = compile_sources(*args, **kwargs)
        inputs.edit("architecture/decision/queue-capacity.md", "\nadopted\n", "\ninvalid\n")
        return result

    monkeypatch.setattr(preparation, "compile_sources", changed_after_compile)
    with pytest.raises(SourceChangedError, match="changed commit"):
        prepare_graph(inputs.selection, tooling_root=inputs.tooling)


def count_successful_shapes(monkeypatch, accepts):
    """Observe actual evaluations on the prepared validator classes, including refs."""
    successes = Counter()
    factory = schemas.dispatch_validator
    schemas._prepare_validator.cache_clear()

    def instrumented():
        cls = factory()
        evaluate = cls.iter_errors

        def counted(self, value, *args, **kwargs):
            errors = list(evaluate(self, value, *args, **kwargs))
            identity = self.schema.get("$id", "")
            reference = self.schema.get("$ref", "")
            if not errors and accepts(identity, reference):
                successes[(identity or reference, json.dumps(value))] += 1
            yield from errors

        monkeypatch.setattr(cls, "iter_errors", counted)
        return cls

    monkeypatch.setattr(schemas, "dispatch_validator", instrumented)
    return successes


@pytest.mark.parametrize("invalid", [None, "semantic", "shape", "surrogate-path"])
def test_reuse_preserves_build_reports_and_checks_each_successful_shape_once(
    validation_inputs, monkeypatch, invalid,
):
    inputs = validation_inputs
    if invalid == "semantic":
        inputs.edit("domain/lifecycle/work-retry.md", "\nfalse\n", "\nmaybe\n")
    elif invalid == "shape":
        inputs.edit("corpus-context.yaml", "  title: Queue system", "  unexpected: true\n  title: Queue system")
    elif invalid == "surrogate-path":
        inputs.edit(
            "corpus-context.yaml", "documents: []",
            'documents:\n- path: "docs/\\uD83D\\uDE00.md"\n  role: supporting',
        )
    with monkeypatch.context() as uncached:
        # Decorators still enter scopes, but validation always sees no cache.
        uncached.setattr(schemas, "_validation_cache", SimpleNamespace(
            get=lambda: None, set=lambda value: None, reset=lambda token: None,
        ))
        baseline = build_corpus(inputs.selection, tooling_root=inputs.tooling)
    if invalid in {"shape", "surrogate-path"}:
        assert any(d["code"] == "corpus.schema-invalid" for d in baseline.validation_result["diagnostics"])

    successes = count_successful_shapes(monkeypatch, lambda identity, reference:
        identity.rsplit("/", 1)[-1] in {"source-facts", "graph-facts"})
    result = build_corpus(inputs.selection, tooling_root=inputs.tooling)
    assert result.validation_result == baseline.validation_result
    assert (result.snapshot is None) == (baseline.snapshot is None)
    if result.snapshot is not None:
        assert result.snapshot.graph == baseline.snapshot.graph
    assert result.validation_result["outcome"] == ("fail" if invalid else "pass")
    if invalid not in {"shape", "surrogate-path"}:
        assert successes and set(successes.values()) == {1}


@pytest.mark.parametrize("operation", [build_corpus, compile_corpus])
def test_convenience_operations_reuse_shapes_from_source_loading(
    validation_inputs, monkeypatch, operation,
):
    successes = count_successful_shapes(monkeypatch, lambda identity, reference:
        identity.rsplit("/", 1)[-1] in {"semantic-area", "policy-suite"}
        or reference.endswith("#/$defs/semanticAreaId"))
    result = operation(validation_inputs.selection, tooling_root=validation_inputs.tooling)
    if operation is compile_corpus:
        assert result.graph_facts
    else:
        assert result.snapshot
        assert any(identity.endswith("/policy-suite") for identity, _ in successes)
    assert successes and set(successes.values()) == {1}


def test_build_shares_declarations_and_definition_resolution(validation_inputs, monkeypatch):
    from continuous_assurance import corpus_preparation
    from continuous_assurance.semantic_areas import resolution

    counts = Counter()
    from continuous_assurance.contract_validation.corpus import source_facts
    check = source_facts.validate_source_facts
    def check_facts(*args, **kwargs):
        counts["source-fact checks"] += 1
        return check(*args, **kwargs)

    monkeypatch.setattr(source_facts, "validate_source_facts", check_facts)
    prepare = corpus_preparation.prepare_checked_sources
    resolve = resolution.resolve_model_definition

    def declarations(*args, **kwargs):
        counts["declarations"] += 1
        return prepare(*args, **kwargs)

    def definitions(*args, **kwargs):
        counts[kwargs["area_id"]] += 1
        return resolve(*args, **kwargs)

    monkeypatch.setattr(corpus_preparation, "prepare_checked_sources", declarations)
    monkeypatch.setattr(resolution, "resolve_model_definition", definitions)
    result = build_corpus(validation_inputs.selection, tooling_root=validation_inputs.tooling)
    assert result.validation_result["outcome"] == "pass"
    assert counts == Counter({"source-fact checks": 1, "declarations": 1, **{
        a["id"]: 1 for a in result.validation_result["inputs"]["areas"]
    }})


def test_prepared_definitions_use_the_decoders_fallback_document(compilation_inputs):
    from continuous_assurance.contract_validation.corpus.source_checks import prepare_sources
    from continuous_assurance.corpus_compiler import compilation_selection
    from continuous_assurance.corpus_markdown import parse_sources
    from continuous_assurance.corpus_preparation import prepare_corpus
    from continuous_assurance.corpus_sources import load_sources

    inputs = compilation_inputs
    loaded = load_sources(compilation_selection(inputs.selection), tooling_root=inputs.tooling)
    # A captured conventional model remains usable to the declaration decoder
    # when the resolved area has no explicit model-role binding.
    loaded = replace(loaded, areas=tuple(replace(a, model=None) for a in loaded.areas))
    facts, errors = parse_sources(loaded)
    standalone = prepare_sources(inputs.tooling, facts, corpus_files=loaded.corpus_files,
                                 area_bindings={a.id: a for a in loaded.areas})
    prepared = prepare_corpus(loaded, facts, tooling_root=inputs.tooling, diagnostics=errors)
    assert standalone.declarations and not standalone.diagnostics
    assert prepared.declarations == standalone
