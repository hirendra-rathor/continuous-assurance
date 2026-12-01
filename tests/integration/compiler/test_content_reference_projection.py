"""Compiler integration exposes typed reference provenance from real example areas.

Disposable Git corpora exercise the shared front end and compiler; semantic
policy qualification belongs to the snapshot and integrity integration suites.
"""

from continuous_assurance.diagnostics import canonical_json
from continuous_assurance.source_markdown.positions import SourceText


def test_reference_projection_preserves_direction_fields_and_captured_locations(compilation_inputs):
    result = compilation_inputs.run()
    assert result.diagnostics == ()
    graph = result.graph_facts
    references = graph["content_references"]
    assert references
    documents = {(d["source"]["repository"], d["source"]["path"]): d for d in result.source_facts["documents"]}
    nodes = {n["id"]: n for n in graph["nodes"]}
    for reference in references:
        value = nodes[reference["source"]]
        for token in reference["pointer"].split("/")[1:]:
            key = token.replace("~1", "/").replace("~0", "~")
            value = value[int(key)] if isinstance(value, list) else value[key]
        assert value == {"$ref": reference["target"]}
        location = reference["location"]
        document = documents[location["repository"], location["path"]]
        line = document["text"].splitlines()[location["span"]["start"]["line"] - 1]
        if reference["pointer"].endswith("/_value"):
            assert SourceText(document["text"]).slice(location["span"]) == "[Waiting](#state)"
        assert reference["target"] in nodes
    assert canonical_json(references) == canonical_json(compilation_inputs.run().graph_facts["content_references"])


def test_compiler_projects_real_list_item_locations(compilation_inputs):
    inputs = compilation_inputs
    profile = inputs.tooling / "modelers/compact/semantic-areas/domain/representation-profile/lifecycle.template.md"
    profile.write_text(profile.read_text().replace("Type: reference\n", "Type: references\n", 1))
    inputs.edit("domain/lifecycle/work-retry.md", "### From\n\n[Waiting](#state)",
                "### From\n\n- [Waiting](#state)")
    result = inputs.run()
    assert result.diagnostics == ()
    references = [r for r in result.graph_facts["content_references"] if "/_items/" in r["pointer"]]
    assert len(references) == 1
    reference = references[0]
    assert reference["pointer"] == "/content/from/_items/0"
    document = next(d for d in result.source_facts["documents"] if d["source"]["path"] == reference["location"]["path"])
    assert SourceText(document["text"]).slice(reference["location"]["span"]).strip() == "- [Waiting](#state)"
