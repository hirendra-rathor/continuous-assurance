"""C1 and C6–C8: preserve content, locations, and declared scope through compilation.

Real compiler integration covers model-local references, source locations, and
rejection of selections spanning multiple repositories.
"""

from dataclasses import replace
from copy import deepcopy
import shutil
import yaml

from continuous_assurance.corpus_compiler import compile_corpus
from continuous_assurance.source_models import FileSelection
from tools.yaml_loader import load_yaml


def test_combining_repository_models_stops_before_capture(compilation_inputs, tmp_path):
    scenario = compilation_inputs
    first, = scenario.selection.repositories
    second = replace(first, id="repo:other", root=tmp_path / "unread")
    for inputs in ((first, second), (second, first)):
        result = compile_corpus(replace(scenario.selection, repositories=inputs), tooling_root=scenario.tooling)
        assert any(d["code"] == "corpus.input-selection-invalid" for d in result.diagnostics)
        assert not (result.graph_facts or {}).get("nodes")


def test_nested_record_reference_diagnostic_identifies_its_cell(compilation_inputs):
    scenario = compilation_inputs
    scenario.edit(
        "architecture/subsystem/queue.md",
        "corpus:/architecture/decision/queue-capacity.md#choice",
        "corpus:/architecture/decision/missing.md#choice",
    )
    result = scenario.run()
    assert not result.graph_facts["complete"]
    faults = [
        d
        for d in result.diagnostics
        if d["code"] == "corpus.reference-unresolved"
        and d.get("location", {}).get("path") == "architecture/subsystem/queue.md"
    ]
    assert faults
    assert faults[0]["pointer"].startswith(
        "/content/responsibilities/_rows/0/selected-or-required-by"
    )
    assert faults[0]["location"]["span"]["start"]["column"] > 1


def test_examples_and_navigation_do_not_declare_entities(compilation_inputs):
    scenario = compilation_inputs
    scenario.nest_model()
    before = scenario.run().graph_facts
    path = scenario.corpus / "navigation.md"
    path.write_text(
        "# Navigation\n\n## Choice\n\n```corpus\nform: node\nid: demo:invented\n```\n\n| Key | Source | Predicate | Target | Conditions | Evidence |\n|---|---|---|---|---|---|\n| invented | a | b | c | None. | None. |\n"
    )
    scenario.selection = replace(scenario.selection, supporting=(FileSelection("repo:corpus", "navigation.md"),))
    scenario.commit()
    result = scenario.run()
    assert (
        result.graph_facts["complete"] and result.diagnostics == ()
    ), result.diagnostics
    assert result.graph_facts["nodes"] == before["nodes"]
    assert result.graph_facts["claims"] == before["claims"]


def test_unicode_and_markdown_content_survive(compilation_inputs):
    scenario = compilation_inputs
    path = scenario.corpus / "architecture/decision/queue-capacity.md"
    text = path.read_text().replace(
        "The capacity limit", "Δ café 🐈 — The capacity limit"
    )
    path.write_bytes(text.replace("\n", "\r\n").encode())
    scenario.commit()
    result = scenario.run()
    assert (
        result.graph_facts["complete"] and result.diagnostics == ()
    ), result.diagnostics
    choice = next(n for n in result.graph_facts["nodes"] if n["id"].endswith(":choice"))
    assert "Δ café 🐈" in choice["content"]["rationale"]["_text"]
    assert (
        choice["content"]["rationale"]["_rows"][0]["operational-consideration"]
        == "Overload"
    )
    assert result.graph_facts["claims"][0]["location"]["span"]["start"]["line"] == next(
        i
        for i, line in enumerate(text.splitlines(), 1)
        if line.startswith("| governs-admission |")
    )
    source = next(
        d
        for d in result.source_facts["documents"]
        if d["source"]["path"] == "architecture/decision/queue-capacity.md"
    )
    assert source["text"].encode() == path.read_bytes()


def test_nonempty_conditions_have_no_implicit_encoding(compilation_inputs):
    compilation_inputs.edit(
        "architecture/decision/queue-capacity.md", "| None. |", "| when ready |"
    )
    result = compilation_inputs.run()
    assert not result.graph_facts["complete"] and result.graph_facts["claims"] == []
    assert any(d["code"] == "corpus.conditions-unsupported" for d in result.diagnostics)


def test_unknown_context_fields_cannot_invent_structural_edges(compilation_inputs):
    scenario = compilation_inputs
    path = scenario.corpus / "corpus-context.yaml"
    context = load_yaml(path)
    context["owner"] = "repo:corpus"
    path.write_text(yaml.safe_dump(context, sort_keys=False))
    scenario.commit()
    result = scenario.run()
    assert not result.graph_facts["complete"]
    assert any(d["code"] == "corpus.schema-invalid" for d in result.diagnostics)
    assert not any(
        e["predicate"] == "contains" and e["target"] == "model:system"
        for e in result.graph_facts["structural_edges"]
    )


def test_another_area_needs_definitions_and_instances_without_compiler_changes(
    compilation_inputs,
):
    scenario = compilation_inputs
    additional = scenario.tooling / "modelers/compact/semantic-areas/lifecycle-review"
    shutil.copytree(
        scenario.tooling / "modelers/compact/semantic-areas/domain", additional
    )
    for path in additional.rglob("*"):
        if path.is_file():
            path.write_text(
                path.read_text()
                .replace("corpus_examples.domain", "corpus_examples.lifecycle_review")
                .replace("domain", "lifecycle-review")
            )
    target = scenario.corpus / "lifecycle-review"
    shutil.copytree(scenario.corpus / "domain", target)
    path = scenario.corpus / "corpus-context.yaml"
    context = load_yaml(path)
    perspective = deepcopy(context["perspective"][1])
    perspective["id"] = "perspective:lifecycle-review"
    perspective["semantic_area"] = "area:lifecycle-review"
    context["perspective"].append(perspective)
    path.write_text(yaml.safe_dump(context, sort_keys=False))
    scenario.commit()
    result = scenario.run()
    assert (
        result.graph_facts["complete"] and result.diagnostics == ()
    ), result.diagnostics
    assert any(
        n.get("aspect_kind") == "lifecycle-review:lifecycle:state"
        for n in result.graph_facts["nodes"]
    )
    assert any(
        r["id"] == "lifecycle-review:lifecycle:transition"
        for r in result.graph_facts["registries"]
    )
