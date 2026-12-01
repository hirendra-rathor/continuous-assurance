"""Integration checks of compiler failure boundaries and usable siblings.

Captured sources and real schemas drive these cases. The capacity case injects
JSON preflight exhaustion; the shared schema suite exercises real deep payloads.
"""

from dataclasses import replace

import pytest

from continuous_assurance.corpus_compiler import compilation_selection, compile_sources
from continuous_assurance.corpus_markdown import parse_sources
from continuous_assurance.source_models import FileSelection
from continuous_assurance.corpus_sources import load_sources
from continuous_assurance.contract_validation import schemas
from continuous_assurance.contract_validation.schemas import (
    SchemaConfigurationError,
    validate_payload,
)
from continuous_assurance.diagnostics import canonical_json, diagnostic


def assert_partial(result, *codes):
    assert result.graph_facts is not None and not result.graph_facts["complete"]
    assert set(codes) <= {d["code"] for d in result.diagnostics}
    assert any(n["id"] == "repo:corpus" for n in result.graph_facts["nodes"])


@pytest.mark.parametrize("supplied_facts", [False, True])
def test_compilation_retains_caller_and_parser_diagnostics(compilation_inputs, supplied_facts):
    inputs = compilation_inputs
    loaded = load_sources(compilation_selection(inputs.selection), tooling_root=inputs.tooling)
    unusable = loaded.documents[0].source
    loaded = replace(loaded, files=tuple(
        replace(item, content=b"\xff") if item.source == unusable else item
        for item in loaded.files
    ))
    upstream = diagnostic("corpus.source-unavailable", "A caller-selected source could not be loaded.")
    facts, errors = parse_sources(loaded) if supplied_facts else (None, [])
    result = compile_sources(loaded, facts, tooling_root=inputs.tooling,
                             diagnostics=[upstream, *errors])
    assert upstream in result.diagnostics
    assert any(d["code"] == "corpus.markdown-unusable" for d in result.diagnostics)


@pytest.mark.parametrize(
    "mutation", ["shape", "extra-field", "span", "capture", "text", "encoding"]
)
def test_fatal_source_boundary_stops_compilation(compilation_inputs, mutation):
    scenario = compilation_inputs
    loaded = load_sources(
        compilation_selection(scenario.selection), tooling_root=scenario.tooling
    )
    facts, _ = parse_sources(loaded)
    if mutation == "shape":
        facts["documents"] = "not documents"
    elif mutation == "extra-field":
        facts["extra"] = []
    elif mutation == "span":
        facts["documents"][0]["facts"][0]["span"]["end"]["line"] = 99999
    elif mutation == "capture":
        facts["inputs"]["repositories"][0]["revision"] = "b" * 40
    elif mutation == "encoding":
        facts["documents"][0]["text"] += "\ud800"
    else:
        facts["documents"][0]["text"] += "\nChanged after capture.\n"
    result = compile_sources(loaded, facts, tooling_root=scenario.tooling)
    assert result.graph_facts is None
    code = (
        "corpus.compilation-input-invalid"
        if mutation in ("capture", "text", "encoding")
        else (
            "corpus.source-facts-invalid"
            if mutation == "span"
            else "corpus.schema-invalid"
        )
    )
    assert code in {d["code"] for d in result.diagnostics}


def test_missing_document_cannot_claim_completeness(compilation_inputs):
    scenario = compilation_inputs
    loaded = load_sources(
        compilation_selection(scenario.selection), tooling_root=scenario.tooling
    )
    facts, _ = parse_sources(loaded)
    del facts["documents"][0]
    assert_partial(
        compile_sources(loaded, facts, tooling_root=scenario.tooling),
        "corpus.compilation-input-invalid",
    )


@pytest.mark.parametrize("capacity", ["depth", "size"])
def test_source_validation_capacity_failure_stops_compilation(
    compilation_inputs, monkeypatch, capacity
):
    from continuous_assurance.json_values import JsonCapacityError
    scenario = compilation_inputs
    loaded = load_sources(
        compilation_selection(scenario.selection), tooling_root=scenario.tooling
    )
    facts, _ = parse_sources(loaded)
    check_json = schemas._check_json_value

    def exhausted_source_capacity(value):
        # A fixed nesting depth need not exhaust every Python JSON encoder.
        # Fail only this source payload; context validation still runs normally.
        if value is facts:
            error = RecursionError if capacity == "depth" else JsonCapacityError
            raise error("Source JSON serialization exceeded capacity")
        return check_json(value)

    monkeypatch.setattr(schemas, "_check_json_value", exhausted_source_capacity)
    result = compile_sources(loaded, facts, tooling_root=scenario.tooling)
    assert result.graph_facts is None
    assert [d["code"] for d in result.diagnostics] == [
        f"corpus.validation-{capacity}-exceeded"
    ]


@pytest.mark.parametrize("binding", ["universal", "model", "extra"])
def test_missing_or_unknown_registry_is_not_ignored(compilation_inputs, binding):
    scenario = compilation_inputs
    if binding == "universal":
        (
            scenario.tooling
            / "product/design/architecture-specification.md"
        ).unlink()
    elif binding == "model":
        (scenario.tooling / "modelers/compact/semantic-areas/architecture/semantic-model.md").unlink()
    else:
        (scenario.tooling / "extra.md").write_text("# Explanation is not a registry\n")
        scenario.selection = replace(
            scenario.selection, registries=(FileSelection("repo:tooling", "extra.md"),)
        )
    assert_partial(scenario.run(), "corpus.modeler-selection-invalid" if binding == "extra" else "corpus.registry-input-invalid")


def test_manifest_object_must_match_its_release(compilation_inputs):
    scenario = compilation_inputs
    loaded = load_sources(
        compilation_selection(scenario.selection), tooling_root=scenario.tooling
    )
    facts, _ = parse_sources(loaded)
    first = loaded.areas[0]
    loaded = replace(
        loaded,
        areas=(
            replace(first, definition={**first.definition, "version": "99.0.0"}),
            *loaded.areas[1:],
        ),
    )
    assert_partial(
        compile_sources(loaded, facts, tooling_root=scenario.tooling),
        "corpus.compilation-input-invalid",
    )


@pytest.mark.parametrize(
    "old,new,code",
    [
        ("#choice)", "#missing)", "corpus.reference-unresolved"),
        (
            "architecture:governs",
            "architecture:unknown",
            "corpus.predicate-unregistered",
        ),
        ("#responsibility-allocation)", "#boundary)", "corpus.reference-kind-invalid"),
        ("## Choice", "## Unknown", "corpus.kind-unregistered"),
    ],
)
def test_claims_and_kinds_require_usable_targets(compilation_inputs, old, new, code):
    compilation_inputs.edit("architecture/decision/queue-capacity.md", old, new)
    result = compilation_inputs.run()
    assert_partial(result, code)
    assert all("location" in d for d in result.diagnostics if d["code"] == code)


def test_colliding_context_identity_does_not_hide_independent_aspects(
    compilation_inputs,
):
    from tools.yaml_loader import load_yaml
    import yaml

    scenario = compilation_inputs
    path = scenario.corpus / "source-references.yaml"
    value = load_yaml(path)
    value["source_reference"].append(
        {
            "id": "queue-system:architecture:subsystem/queue:boundary",
            "title": "Collision",
            "uri": "https://example.invalid/collision",
            "revision": "1",
        }
    )
    path.write_text(yaml.safe_dump(value, sort_keys=False))
    scenario.commit()
    result = scenario.run()
    assert_partial(result, "corpus.declaration-duplicate")
    ids = {n["id"] for n in result.graph_facts["nodes"]}
    assert "queue-system:architecture:subsystem/queue:boundary" not in ids
    assert "queue-system:architecture:subsystem/queue:responsibility-allocation" in ids
    repeated = scenario.run()
    assert canonical_json(result.graph_facts) == canonical_json(repeated.graph_facts)
    assert result.diagnostics == repeated.diagnostics


def test_independent_faults_and_usable_aspects_survive(compilation_inputs):
    scenario = compilation_inputs
    scenario.edit(
        "domain/lifecycle/work-retry.md", "\nfalse\n", "\nnot-a-boolean\n"
    )
    scenario.edit(
        "architecture/decision/queue-capacity.md",
        "architecture:governs",
        "architecture:unknown",
    )
    result = scenario.run()
    assert_partial(
        result, "corpus.field-value-invalid", "corpus.predicate-unregistered"
    )
    ids = {n["id"] for n in result.graph_facts["nodes"]}
    assert "queue-system:architecture:decision/queue-capacity:choice" in ids
    assert "queue-system:domain:lifecycle/work-retry:state" not in ids


def test_complete_shape_is_not_a_validation_pass(compilation_inputs, repository):
    result = compilation_inputs.run()
    graph = result.graph_facts
    assert graph["complete"]
    report = {
        "schema": "https://hirendra-rathor.github.io/continuous-assurance/schema/validation-result",
        "inputs": graph["inputs"],
        "scope": {"perspectives": [], "files": []},
        "coverage": "partial",
        "phases": ["compilation"],
        "outcome": "pass",
        "diagnostics": [],
    }
    assert validate_payload(repository, "validation-result", report)
    report["outcome"] = "incomplete"
    assert validate_payload(repository, "validation-result", report) == []


def test_broken_governing_schema_is_a_tooling_failure(compilation_inputs):
    scenario = compilation_inputs
    path = (
        scenario.tooling
        / "contracts/continuous-assurance/schemas/graph-facts.schema.yaml"
    )
    path.write_text("not: [a schema]\n")
    with pytest.raises(SchemaConfigurationError):
        scenario.run()


def test_input_failures_name_each_file_and_envelope_field(compilation_inputs):
    scenario = compilation_inputs
    loaded = load_sources(
        compilation_selection(scenario.selection), tooling_root=scenario.tooling
    )
    facts, _ = parse_sources(loaded)
    first, second = facts["documents"][:2]
    first["text"] += "\nChanged bytes.\n"
    second["text"] += "\ud800"
    facts["inputs"]["repositories"][0]["revision"] = "b" * 40
    loaded = replace(
        loaded, files=(*loaded.files, loaded.documents[0])
    )
    result = compile_sources(loaded, facts, tooling_root=scenario.tooling)
    assert result.graph_facts is None
    faults = [
        d for d in result.diagnostics if d["code"] == "corpus.compilation-input-invalid"
    ]
    assert len(faults) == 4
    assert {d["pointer"] for d in faults if "location" not in d} == {
        "/inputs",
    }
    documents = {d["location"]["path"]: d for d in faults if d["pointer"] == "/text"}
    assert "differs from the captured" in documents[first["source"]["path"]]["message"]
    assert (
        "cannot be encoded as UTF-8" in documents[second["source"]["path"]]["message"]
    )
    assert any(
        "2 captured entries" in d["message"]
        and d["location"]["path"] == first["source"]["path"]
        for d in faults
    )


def test_source_without_matching_capture_names_the_document(compilation_inputs):
    scenario = compilation_inputs
    loaded = load_sources(
        compilation_selection(scenario.selection), tooling_root=scenario.tooling
    )
    facts, _ = parse_sources(loaded)
    removed = loaded.documents[0]
    loaded = replace(
        loaded, files=tuple(item for item in loaded.files if item != removed)
    )
    result = compile_sources(loaded, facts, tooling_root=scenario.tooling)
    assert result.graph_facts is None
    assert any(
        d["pointer"] == "/text"
        and d["location"]["path"] == removed.source.path
        and "has no captured Markdown bytes" in d["message"]
        for d in result.diagnostics
    )


def test_claim_identity_is_not_a_node_reference(compilation_inputs):
    scenario = compilation_inputs
    scenario.edit(
        "architecture/decision/queue-capacity.md",
        "corpus:demo:evidence/design",
        "corpus:queue-system:architecture:decision/queue-capacity:relationships/governs-admission",
    )
    result = scenario.run()
    assert_partial(result, "corpus.reference-unresolved")


@pytest.mark.parametrize("mutation", ["changed", "missing", "encoding"])
def test_context_capture_must_match_metadata(compilation_inputs, mutation):
    scenario = compilation_inputs
    loaded = load_sources(
        compilation_selection(scenario.selection), tooling_root=scenario.tooling
    )
    facts, _ = parse_sources(loaded)
    if mutation == "missing":
        loaded = replace(
            loaded,
            files=tuple(
                f for f in loaded.files if f.source.path != "corpus-context.yaml"
            ),
        )
    else:
        facts["metadata"][0]["text"] += (
            "\ud800" if mutation == "encoding" else "\n# Changed after capture\n"
        )
    result = compile_sources(loaded, facts, tooling_root=scenario.tooling)
    assert result.graph_facts is None
    assert any(
        d["code"] == "corpus.compilation-input-invalid"
        and d.get("location", {}).get("path") == "corpus-context.yaml"
        for d in result.diagnostics
    )
