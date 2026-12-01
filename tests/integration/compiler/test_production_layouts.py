"""Production capture and compiler integration with declarative source layouts.

Real Git corpora and area definitions exercise metadata selection, grammar
evolution and new named kinds. Layout component tests own individual parser rules;
these tests establish that production consumers use their selected definitions.
"""

import re

import pytest
import yaml

from continuous_assurance.corpus_markdown.section_content import without_declarations


def edit_yaml(path, change):
    payload = yaml.safe_load(path.read_text())
    change(payload)
    path.write_text(yaml.safe_dump(payload, sort_keys=False))


@pytest.mark.parametrize("member", ["context", "manifest"])
@pytest.mark.parametrize("version", [None, "9.0.0"])
def test_selection_rejects_missing_or_unsupported_versions_before_members(compilation_inputs, member, version):
    inputs = compilation_inputs
    path = inputs.corpus / "corpus-context.yaml" if member == "context" else inputs.tooling / "modelers/compact/semantic-areas/architecture/manifest.yaml"
    def change(payload):
        payload.pop("layout_version") if version is None else payload.update(layout_version=version)
    edit_yaml(path, change)
    if member == "context":
        inputs.commit()
    result = inputs.run()
    assert not result.graph_facts["complete"]
    marker = "layout.version-missing" if version is None else "layout.version-unsupported"
    errors = [d for d in result.diagnostics if marker in d["message"]]
    assert errors and all(d["location"]["path"].endswith(path.name) for d in errors)
    captured = result.source_facts["inputs"]["files"]
    if member == "context":
        assert [f["path"] for f in captured if f["repository"] == "repo:corpus"] == ["corpus-context.yaml"]
    else:
        assert [f["path"] for f in captured if f["repository"] == "repo:semantic-areas" and f["path"].startswith("architecture/")] == [
            "architecture/manifest.yaml"]
    if version is not None:
        line = errors[0]["location"]["span"]["start"]["line"]
        assert path.read_text().splitlines()[line - 1] == f"layout_version: {version}"


def test_changed_directory_rule_reaches_compilation_without_reader_changes(compilation_inputs):
    inputs = compilation_inputs
    assert inputs.run().graph_facts["complete"]
    path = inputs.tooling / "contracts/continuous-assurance/corpus-layout-release-resources.yaml"
    # Keep this synthetic layout separate from released context metadata rules.
    version = "9.0.0"
    def change(layout):
        layout["version"] = version
        layout["roles"]["subject-group"] = "A directory grouping subject files."
        kind = next(child for child in layout["tree"]["children"] if child["role"] == "perspective")["children"][0]
        kind["children"][0]["name"] = "{subject}.mdx"
        kind["children"] = [{"name": "records", "kind": "directory", "role": "subject-group",
                             "count": {"min": 1, "max": 1}, "unmatched": "reject", "children": kind["children"]}]
    edit_yaml(path, change)
    edit_yaml(inputs.corpus / "corpus-context.yaml", lambda p: p.update(layout_version=version))
    inputs.commit()
    assert not inputs.run().graph_facts["complete"]  # Sources still use the previous shape.
    moves = {}
    for member in inputs.corpus.glob("*/*/*.md"):
        target = member.parent / "records" / member.with_suffix(".mdx").name
        target.parent.mkdir()
        moves[member.relative_to(inputs.corpus).as_posix()] = target.relative_to(inputs.corpus).as_posix()
        member.rename(target)
    for member in inputs.corpus.rglob("*.mdx"):
        text = member.read_text()
        for old, new in moves.items():
            text = text.replace("corpus:/" + old, "corpus:/" + new)
        member.write_text(text)
    inputs.commit()
    result = inputs.run()
    assert result.graph_facts and result.graph_facts["complete"], result.diagnostics
    assert any("/records/" in n["location"]["path"] for n in result.graph_facts["nodes"] if n["node_kind"] == "facet")


@pytest.mark.parametrize("fault", ["unexpected-file", "relationship-table"])
def test_malformed_members_keep_locations_and_independent_declarations(compilation_inputs, fault):
    inputs = compilation_inputs
    if fault == "unexpected-file":
        path = inputs.corpus / "notes.md"
        path.write_text("# Not a member of the model\n")
        marker = "layout.unexpected-entry"
    else:
        path = inputs.corpus / "architecture/decision/queue-capacity.md"
        path.write_text(path.read_text().replace("| Key |", "| Identifier |"))
        marker = "layout.table-invalid"
    inputs.commit()
    result = inputs.run()
    assert not result.graph_facts["complete"]
    errors = [d for d in result.diagnostics if marker in d["message"]]
    assert errors and all(d["location"]["path"] == path.relative_to(inputs.corpus).as_posix() for d in errors)
    assert any(n.get("aspect_kind") == "domain:lifecycle:state" for n in result.graph_facts["nodes"])


def test_changed_headings_columns_and_attributes_reach_compilation(compilation_inputs):
    inputs = compilation_inputs
    def change(layout):
        layout["version"] = "0.9.0"  # Synthetic grammar supplied by this test.
        layout["markdown"]["model"]["rules"][0]["read"]["columns"][0]["heading"] = "Category"
        for grammar in ("template", "facet"):
            for rule in layout["markdown"][grammar]["rules"]:
                if rule["id"] != "facet" and rule["id"] != "facet-template":
                    rule["select"]["levels"] = [level + 1 for level in rule["select"]["levels"] if level < 6]
        fields = next(r for r in layout["markdown"]["template"]["rules"] if r["id"] == "fields")
        fields["read"]["attributes"]["ValueType"] = fields["read"]["attributes"].pop("Type")
    edit_yaml(inputs.tooling / "contracts/continuous-assurance/semantic-area-layout-labels.yaml", change)
    for manifest in inputs.tooling.glob("modelers/compact/semantic-areas/*/manifest.yaml"):
        edit_yaml(manifest, lambda p: p.update(layout_version="0.9.0"))
    assert not inputs.run().graph_facts["complete"]
    for model in inputs.tooling.glob("modelers/compact/semantic-areas/*/semantic-model.md"):
        model.write_text(model.read_text().replace("| Facet kind |", "| Category |"))
    members = [*inputs.corpus.glob("*/*/*.md"), *inputs.tooling.glob("modelers/compact/semantic-areas/*/representation-profile/*.template.md")]
    for member in members:
        text = re.sub(r"^(#{2,5}) ", r"#\1 ", member.read_text(), flags=re.M)
        text = re.sub(r"^Type:", "ValueType:", text, flags=re.M)
        member.write_text(text)
    inputs.commit()
    result = inputs.run()
    assert result.graph_facts and result.graph_facts["complete"], result.diagnostics
    aspects = [n for n in result.graph_facts["nodes"] if n["node_kind"] == "aspect"]
    assert aspects and all(n["heading"]["level"] == 3 for n in aspects)


def test_new_facet_and_aspect_kinds_need_only_area_declarations(compilation_inputs):
    inputs = compilation_inputs
    area = inputs.tooling / "modelers/compact/semantic-areas/architecture"
    model = area / "semantic-model.md"
    text = model.read_text().replace("\n\n## Subsystems", "\n| `architecture:capability` | Capabilities | A capability. | One capability. |\n\n## Subsystems", 1)
    text = text.replace("\n## Value Definitions", "\n## Capabilities\n\n| Aspect kind | Meaning | Multiplicity |\n| --- | --- | --- |\n| `architecture:capability:intent` | Intended result. | Exactly one. |\n\n## Value Definitions")
    model.write_text(text)
    template = area / "representation-profile/capability.template.md"
    template.write_text("""<!-- One capability. -->
# Admission

<!-- Intended result.

Required: true
-->
## Intent

<!-- Describe the intended result.

Type: string
Required: true
-->
### Summary

Accept work within capacity.

""")
    profile = area / "representation-profile/main.md"
    profile.write_text(profile.read_text().replace("\n\nThe populated templates", "\n| `architecture:capability` | [Capability](capability.template.md) | One Intent. |\n\nThe populated templates"))
    edit_yaml(area / "manifest.yaml", lambda p: p["templates"].append({"path": "representation-profile/capability.template.md"}))
    facet = inputs.corpus / "architecture/capability/admission.md"
    facet.parent.mkdir()
    facet.write_text(without_declarations(template.read_text()) + "\n### Evidence\n\n- [Source](corpus:demo:evidence/design)\n")
    inputs.commit()
    result = inputs.run()
    assert result.graph_facts and result.graph_facts["complete"], result.diagnostics
    assert any(n.get("aspect_kind") == "architecture:capability:intent" for n in result.graph_facts["nodes"])
