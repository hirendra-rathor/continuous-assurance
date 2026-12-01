"""C1 and C6–C8: preserve content, locations, and declared scope through compilation.

Real compiler integration covers cross-repository assembly, including member
revision ownership when Facets live outside their declaring context. These
captures do not establish publication acceptance or exercise history checks.
"""

from dataclasses import replace
from copy import deepcopy
import shutil
import yaml
import pytest
from tests.contract_test_support import initialize_git_repository

from continuous_assurance.source_models import FileSelection
from continuous_assurance.corpus_sources import RepositorySelection
from continuous_assurance.diagnostics import canonical_json
from tools.yaml_loader import load_yaml


def test_cross_repository_forward_references_and_selection_order(
    compilation_inputs, tmp_path
):
    scenario = compilation_inputs
    second = tmp_path / "upstream"
    second.mkdir()
    shutil.move(
        scenario.corpus / "domain", second / "domain"
    )
    path = scenario.corpus / "corpus-context.yaml"
    context = load_yaml(path)
    source_path = scenario.corpus / "source.yaml"
    source = yaml.safe_load(source_path.read_text())
    source["repository"].append(
        {
            "id": "repo:upstream", "name": "upstream",
            "title": "Upstream",
            "url": "https://example.invalid/upstream",
        }
    )
    source_path.write_text(yaml.safe_dump({**source, "repository": source["repository"][:1]}, sort_keys=False))
    context["modeled_system"][0]["repositories"].append("repo:upstream")
    path.write_text(yaml.safe_dump(context, sort_keys=False))
    upstream_context = {key: context[key] for key in (
        "schema", "layout_version", "namespace", "system", "documents", "modeler", "modeled_system",
    )}
    upstream_context.update(corpus="corpus:upstream", modeled_system=[])
    (second / "corpus-context.yaml").write_text(
        yaml.safe_dump(upstream_context, sort_keys=False)
    )
    upstream_source = {**source, "repository": [source["repository"][-1]], "binding": {**source["binding"], "repository": "repo:upstream"}}
    (second / "source.yaml").write_text(yaml.safe_dump(upstream_source))
    template = (
        scenario.tooling
        / "modelers/compact/semantic-areas/architecture/representation-profile/decision-record.template.md"
    )
    marker = "<!--\nRecord directed Relationship Claims"
    original = template.read_text()
    assert marker in original
    template.write_text(
        original.replace(
            marker,
            "<!--\nConsumed state.\n\nType: reference\nRequired: false\nTarget: domain:lifecycle:state\n-->\n### Related\n\n"
            + marker,
        )
    )
    scenario.edit(
        "architecture/decision/queue-capacity.md",
        "## Relationships",
        "### Related\n\n[State](corpus:queue-system:domain:lifecycle/work-retry:state)\n\n## Relationships",
    )
    initialize_git_repository(second)
    scenario.selection = replace(
        scenario.selection,
        repositories=(
            *scenario.selection.repositories,
            RepositorySelection("repo:upstream", second),
        ),
        systems=(
            *scenario.selection.systems,
            FileSelection("repo:upstream", "corpus-context.yaml"),
        ),
    )
    result = scenario.run()
    assert (
        result.graph_facts["complete"] and result.diagnostics == ()
    ), result.diagnostics
    choice = next(n for n in result.graph_facts["nodes"] if n["id"].endswith(":choice"))
    assert choice["content"]["related"]["_value"] == {
        "$ref": "queue-system:domain:lifecycle/work-retry:state"
    }
    assert len(result.graph_facts["claims"]) == 1
    # Member metadata stays with its declaration, not the repository storing
    # its Facets. The second root contributes candidate inputs without members.
    contexts = {item["corpus"]: item for item in result.graph_facts["inputs"]["contexts"]}
    owner = contexts[context["corpus"]]
    assert owner["source"] == {"repository": "repo:corpus", "path": "corpus-context.yaml"}
    assert [member["id"] for member in owner["perspectives"]] == [
        "queue-system:architecture", "queue-system:domain",
    ]
    assert contexts["corpus:upstream"]["source"] == {
        "repository": "repo:upstream", "path": "corpus-context.yaml",
    }
    assert contexts["corpus:upstream"]["perspectives"] == []
    compiled_domain = next(scope for scope in result.scopes if scope.perspective == "queue-system:domain")
    assert compiled_domain.files == (FileSelection("repo:upstream", "domain/lifecycle/work-retry.md"),)
    assert compiled_domain.complete
    domain = next(n for n in result.graph_facts["nodes"] if n["id"] == "queue-system:domain")
    assert domain["location"]["repository"] == "repo:corpus"
    assert choice["content"]["related"]["_value"]["$ref"] in {
        node["id"] for node in result.graph_facts["nodes"]
        if node["location"]["repository"] == "repo:upstream"
    }
    scenario.selection = replace(
        scenario.selection,
        repositories=tuple(reversed(scenario.selection.repositories)),
    )
    assert canonical_json(scenario.run().graph_facts) == canonical_json(
        result.graph_facts
    )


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
    context["modeled_system"][0]["owner"] = "repo:corpus"
    path.write_text(yaml.safe_dump(context, sort_keys=False))
    scenario.commit()
    result = scenario.run()
    assert not result.graph_facts["complete"]
    assert any(d["code"] == "corpus.schema-invalid" for d in result.diagnostics)
    assert not any(
        e["predicate"] == "contains" and e["target"] == "demo:queue-system"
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
    perspective["id"] = "queue-system:lifecycle-review"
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
