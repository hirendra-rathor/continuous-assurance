"""Compile independent nested profiles through real capture and shared policies.

These integration cases retain typed H6 content, table references and locations,
capture reuse, and independent-area recovery. Modeler-specific semantics belong
to their package suites; MCP and Design Explorer tests own retrieval and rendering.
"""

from continuous_assurance.corpus_compiler import compile_sources
from continuous_assurance.corpus_compiler.compiler import compilation_selection
from continuous_assurance.corpus_markdown import parse_sources
from continuous_assurance.corpus_sources import load_sources
from continuous_assurance.corpus_validation import validate_corpus
from continuous_assurance.diagnostics import canonical_json
from tests.integration.corpus_cli.profile_support import profile_inputs


def test_profile_sections_survive_compilation_and_full_validation(profile_inputs):
    scenario = profile_inputs
    result = scenario.run()
    assert result.diagnostics == (), result.diagnostics
    assert result.graph_facts["complete"]
    aspect = next(
        n
        for n in result.graph_facts["nodes"]
        if n.get("aspect_kind")
        == "architecture:subsystem:boundary"
    )
    assert aspect["heading"]["text"] == "Boundary"
    boundary = aspect["content"]["details"]
    failure = boundary["_sections"]["failure-and-recovery"]
    assert failure["_heading"] == "Failure And Recovery"
    enabled = failure["_sections"]["retry-policy"]["_sections"]["enabled"]
    assert (enabled["_level"], enabled["_type"], enabled["_value"]) == (
        6,
        "boolean",
        False,
    )
    assert enabled["_location"]["path"] == "architecture/subsystem/queue.md"
    checks = boundary["_sections"]["check-results"]
    assert "checks.\n\nThe second" in checks["_text"]
    assert checks["_rows"] == [
        {"label": "Boundary", "enabled": False, "target": {"$ref": aspect["id"]}}
    ]
    reference = next(r for r in result.graph_facts["content_references"]
                     if r["source"] == aspect["id"] and r["pointer"].endswith("/_rows/0/target"))
    assert reference["pointer"] == "/content/details/_sections/check-results/_rows/0/target"
    assert reference["target"] == aspect["id"]
    document = next(d for d in result.source_facts["documents"]
                    if d["source"]["path"] == reference["location"]["path"])
    line = document["text"].splitlines()[reference["location"]["span"]["start"]["line"] - 1]
    start = reference["location"]["span"]["start"]["column"] - 1
    end = reference["location"]["span"]["end"]["column"] - 1
    assert "corpus:" in line[start:end] or "#boundary" in line[start:end]
    assert "Boundary | false" not in line[start:end]
    report = validate_corpus(scenario.selection, tooling_root=scenario.tooling)
    assert report["outcome"] == "pass", report
    assert report["coverage"] == "complete"


def test_compiler_uses_captured_profile_members_after_local_edits(profile_inputs):
    scenario = profile_inputs
    loaded = load_sources(
        compilation_selection(scenario.selection), tooling_root=scenario.tooling
    )
    facts, errors = parse_sources(loaded)
    assert errors == []
    first = compile_sources(loaded, facts, tooling_root=scenario.tooling)
    assert first.diagnostics == ()
    package = scenario.tooling / "modelers/compact/semantic-areas/architecture"
    for path in (
        package / "semantic-model.md",
        *package.glob("representation-profile/*.md"),
    ):
        path.write_text("# Replaced after capture\n")
    second = compile_sources(loaded, facts, tooling_root=scenario.tooling)
    assert canonical_json(second.graph_facts) == canonical_json(first.graph_facts)
    assert second.diagnostics == ()


def test_invalid_nested_table_cell_reports_its_authored_location(profile_inputs):
    scenario = profile_inputs
    path = scenario.corpus / "architecture/subsystem/queue.md"
    text = path.read_text().replace("| Boundary | false |", "| Boundary | False |")
    path.write_text(text)
    scenario.commit()
    result = scenario.run()
    fault = next(
        d for d in result.diagnostics if d["code"] == "corpus.field-value-invalid"
    )
    assert (
        fault["pointer"] == "/content/details/_sections/check-results/_rows/0/enabled"
    )
    assert fault["location"]["path"] == "architecture/subsystem/queue.md"
    line = text.splitlines()[fault["location"]["span"]["start"]["line"] - 1]
    assert "| Boundary | False |" in line
    assert result.graph_facts is not None and not result.graph_facts["complete"]
    assert any(
        n.get("aspect_kind", "").startswith("domain:")
        for n in result.graph_facts["nodes"]
    )


def test_profile_binding_failure_keeps_other_areas_and_reports_no_false_kinds(
    profile_inputs,
):
    scenario = profile_inputs
    template = (
        scenario.tooling
        / "modelers/compact/semantic-areas/architecture/representation-profile/subsystem-record.template.md"
    )
    text = template.read_text()
    assert "Type: object" in text
    template.write_text(text.replace("Type: object", "Type: unsupported", 1))
    result = scenario.run()
    faults = [
        d
        for d in result.diagnostics
        if d["code"] == "corpus.profile-definition-invalid"
    ]
    assert faults and all(d["location"]["path"].endswith(template.name) for d in faults)
    assert not result.graph_facts["complete"]
    assert not any(
        r["id"].startswith("architecture:") for r in result.graph_facts["registries"]
    )
    assert any(
        n.get("aspect_kind", "").startswith("domain:")
        for n in result.graph_facts["nodes"]
    )
    report = validate_corpus(scenario.selection, tooling_root=scenario.tooling)
    assert report["outcome"] == "fail" and report["coverage"] == "partial"
    assert any(
        d["code"] == "corpus.profile-definition-invalid" for d in report["diagnostics"]
    )
    assert not any(
        d["code"].endswith("kind-unregistered") for d in report["diagnostics"]
    )
