"""Compiler integration checks governing definitions and registry projection.

Real captured models and profiles establish C4; nested examples supply no titles
or registry sections, and unusable definitions cannot publish partial registries.
"""

import re
import pytest


@pytest.mark.parametrize("target", ["model", "registry"])
@pytest.mark.parametrize("prefix", ["> ", "- "])
def test_nested_headings_preserve_governing_titles_and_registries(compilation_inputs, target, prefix):
    path = compilation_inputs.tooling / (
        "modelers/compact/semantic-areas/architecture/semantic-model.md" if target == "model"
        else "product/design/architecture-specification.md"
    )
    heading = "# Example title" if target == "model" else "## Node Kinds"
    title, rest = path.read_text().split("\n", 1)
    path.write_text(title + "\n\n" + prefix + heading + "\n\n" + rest)
    result = compilation_inputs.run()
    assert result.graph_facts["complete"] and result.diagnostics == ()
    assert any(node["id"] == "area:architecture" for node in result.graph_facts["nodes"])


def test_empty_model_purpose_blocks_registry_projection(compilation_inputs):
    model = compilation_inputs.tooling / "modelers/compact/semantic-areas/architecture/semantic-model.md"
    original = model.read_text()
    changed = re.sub(r"(?ms)(^## Purpose and Scope\n).*?(?=^## Competency Questions)", r"\1\n", original)
    assert original != changed
    model.write_text(changed)
    result = compilation_inputs.run()
    assert not result.graph_facts["complete"]
    assert any(d["code"] == "corpus.model-definition-invalid" and "purpose and scope" in d["message"] for d in result.diagnostics)
    assert not any(r.get("area") == "area:architecture" for r in result.graph_facts["registries"])


@pytest.mark.parametrize("with_predicates", [False, True])
def test_relationship_section_allows_both_tables_or_neither(
    compilation_inputs, with_predicates
):
    scenario = compilation_inputs
    if with_predicates:
        path = scenario.tooling / "modelers/compact/semantic-areas/architecture/semantic-model.md"
        path.write_text(
            path.read_text().replace(
                "## Dependencies and Unresolved Knowledge",
                """| Content reference | Source | Target | Meaning and constraint |
| --- | --- | --- | --- |
| `related` | Choice | State | An explanatory field reference. |

## Dependencies and Unresolved Knowledge""",
            )
        )
    else:
        path = (
            scenario.tooling / "modelers/compact/semantic-areas/domain/semantic-model.md"
        )
        text = path.read_text()
        start, end = (
            text.index("## Relationships"),
            text.index("## Dependencies and Unresolved Knowledge"),
        )
        path.write_text(
            text[:start]
            + "## Relationships\n\nNo relationship declarations.\n\n"
            + text[end:]
        )
    result = scenario.run()
    assert result.graph_facts["complete"] and result.diagnostics == ()
    assert len(result.graph_facts["claims"]) == 1


@pytest.mark.parametrize(
    "old,new",
    [
        ("## Facet Kinds", "## Missing kind declarations"),
        ("| Facet kind | Section |", "| Wrong | Section |"),
        (
            "`architecture:subsystem` | Subsystems",
            "other:subsystem | Subsystems",
        ),
        (
            "| `architecture:subsystem:boundary` |",
            "| `architecture:subsystem:bad_name` |",
        ),
        (
            "| `architecture:decision` | Decisions",
            "| `architecture:decision` | Subsystems",
        ),
        ("| same-perspective | forbidden |", "| maybe | forbidden |"),
        ("| same-perspective | forbidden |", "| same-perspective | maybe |"),
        ("## Value Definitions", "## Missing value declarations"),
        ('| `"candidate"` | Proposed but not adopted. |', '| `"candidate"` | |'),
    ],
)
def test_malformed_model_is_unusable_without_hiding_other_models(
    compilation_inputs, old, new
):
    scenario = compilation_inputs
    model = scenario.tooling / "modelers/compact/semantic-areas/architecture/semantic-model.md"
    text = model.read_text()
    assert old in text
    model.write_text(text.replace(old, new))
    result = scenario.run()
    assert not result.graph_facts["complete"]
    faults = [
        d
        for d in result.diagnostics
        if d["code"]
        in {
            "corpus.registry-definition-invalid",
            "corpus.model-definition-invalid",
            "corpus.value-set-input-invalid",
            "corpus.value-set-definition-invalid",
        }
    ]
    assert faults and all("location" in d for d in faults)
    registry_ids = {r["id"] for r in result.graph_facts["registries"]}
    assert "architecture:decision" not in registry_ids
    assert "domain:lifecycle:state" in registry_ids


@pytest.mark.parametrize(
    "target", ["node", "facet", "aspect", "predicate", "universal_pair"]
)
def test_registry_duplicates_are_errors_even_when_identical(compilation_inputs, target):
    scenario = compilation_inputs
    if target in ("node", "universal_pair"):
        path = (
            scenario.tooling
            / "product/design/architecture-specification.md"
        )
        prefix = "| `repository` |" if target == "node" else "| `facet` | `contains` |"
    else:
        path = scenario.tooling / "modelers/compact/semantic-areas/architecture/semantic-model.md"
        prefix = {
            "facet": "| `architecture:subsystem` |",
            "aspect": "| `architecture:subsystem:boundary` |",
            "predicate": "| `architecture:governs` |",
        }[target]
    lines = path.read_text().splitlines(keepends=True)
    index = next(i for i, line in enumerate(lines) if line.startswith(prefix))
    lines[index:index] = [lines[index], lines[index]]
    path.write_text("".join(lines))
    result = scenario.run()
    assert not result.graph_facts["complete"]
    faults = [
        d
        for d in result.diagnostics
        if d["code"]
        in {"corpus.registry-definition-invalid", "corpus.model-definition-invalid"}
    ]
    assert faults and all("location" in d for d in faults)
    categories = {r["category"] for r in result.graph_facts["registries"]}
    assert "aspect-kind" in categories


def test_predicate_endpoint_classifications_must_be_registered(compilation_inputs):
    scenario = compilation_inputs
    path = scenario.tooling / "modelers/compact/semantic-areas/architecture/semantic-model.md"
    path.write_text(
        path.read_text().replace(
            "| `architecture:governs` | Governs | `architecture:decision:choice` |",
            "| `architecture:governs` | Governs | `architecture:decision:unknown` |",
        )
    )
    result = scenario.run()
    assert not result.graph_facts["complete"]
    fault = next(
        d for d in result.diagnostics
        if d["code"] == "corpus.model-definition-invalid"
    )
    assert fault["message"].startswith("Source kind")
    assert "architecture:decision:unknown" in fault["message"]
    start = fault["location"]["span"]["start"]
    row = path.read_text().splitlines()[start["line"] - 1]
    assert row[start["column"] - 1:].startswith("`architecture:decision:unknown`")


def test_failed_model_stops_dependent_registration_checks(compilation_inputs):
    scenario = compilation_inputs
    model = scenario.tooling / "modelers/compact/semantic-areas/architecture/semantic-model.md"
    model.write_text(
        model.read_text().replace("## Facet Kinds", "## Unusable kind section")
    )
    scenario.edit(
        "domain/lifecycle/work-retry.md",
        "## State",
        "## Unknown",
    )
    result = scenario.run()
    assert not result.graph_facts["complete"]
    unknowns = [
        d for d in result.diagnostics if d["code"] == "corpus.kind-unregistered"
    ]
    assert unknowns and all(
        d["location"]["path"].startswith("domain/") for d in unknowns
    )


def test_registry_and_model_symlinks_keep_resolved_bindings(compilation_inputs):
    scenario = compilation_inputs
    for relative in (
        "product/design/architecture-specification.md",
        "modelers/compact/semantic-areas/architecture/semantic-model.md",
    ):
        path = scenario.tooling / relative
        renamed = path.parent / "explanations" / ("resolved-" + path.name)
        renamed.parent.mkdir(exist_ok=True)
        path.rename(renamed)
        path.symlink_to("explanations/" + renamed.name)
    result = scenario.run()
    assert result.diagnostics == () and result.graph_facts["complete"]
    assert any(
        r["location"]["path"].endswith("resolved-semantic-model.md")
        for r in result.graph_facts["registries"]
    )
    assert any(
        r["location"]["path"].endswith("resolved-architecture-specification.md")
        for r in result.graph_facts["registries"]
    )


def test_failed_area_does_not_hide_invalid_universal_node_kind(compilation_inputs):
    scenario = compilation_inputs
    model = scenario.tooling / "modelers/compact/semantic-areas/architecture/semantic-model.md"
    model.write_text(model.read_text().replace('`"candidate"`', '"candidate"'))
    scenario.edit(
        "corpus-context.yaml", "namespace: queue-system", "namespace: Bad Namespace"
    )
    result = scenario.run()
    assert not result.graph_facts["complete"]
    assert {"corpus.value-set-definition-invalid", "corpus.schema-invalid"} <= {
        d["code"] for d in result.diagnostics
    }


def test_failed_universal_registry_does_not_hide_area_predicate_error(
    compilation_inputs,
):
    scenario = compilation_inputs
    path = (
        scenario.tooling
        / "product/design/architecture-specification.md"
    )
    path.write_text(
        path.read_text().replace("## Corpus Node Registry", "## Missing registry")
    )
    scenario.edit(
        "architecture/decision/queue-capacity.md",
        "| architecture:governs |",
        "| architecture:unknown |",
    )
    result = scenario.run()
    assert not result.graph_facts["complete"]
    unknowns = [
        d for d in result.diagnostics if d["code"] == "corpus.predicate-unregistered"
    ]
    assert len(unknowns) == 1 and unknowns[0]["pointer"] == "/predicate"
    assert "architecture:unknown" in unknowns[0]["message"]


@pytest.mark.parametrize("mutation", ["header", "duplicate"])
def test_relationship_structure_fault_has_an_authored_location(
    compilation_inputs, mutation
):
    scenario = compilation_inputs
    path = scenario.tooling / "modelers/compact/semantic-areas/architecture/semantic-model.md"
    text = path.read_text()
    if mutation == "header":
        text = text.replace(
            "| Predicate | Label | Source kind | Target kind | Meaning |",
            "| Predicate | Label | Source kind | Target kind | Interpretation |",
        )
    else:
        start, end = text.index("| Predicate |"), text.index(
            "## Dependencies and Unresolved Knowledge"
        )
        text = text[:end] + text[start:end] + text[end:]
    path.write_text(text)
    result = scenario.run()
    faults = [
        d for d in result.diagnostics if d["code"] == "corpus.model-definition-invalid"
    ]
    assert not result.graph_facts["complete"] and len(faults) == 1
    assert (
        faults[0]["location"]["path"] == "architecture/semantic-model.md"
    )


def test_value_set_pointer_resolves_within_its_named_model(compilation_inputs):
    scenario = compilation_inputs
    path = scenario.tooling / "modelers/compact/semantic-areas/architecture/semantic-model.md"
    path.write_text(path.read_text().replace('`"candidate"`', '"candidate"'))
    result = scenario.run()
    (fault,) = [
        d
        for d in result.diagnostics
        if d["code"] == "corpus.value-set-definition-invalid"
    ]
    document = next(
        d
        for d in result.source_facts["documents"]
        if d["source"]["path"] == fault["location"]["path"]
    )
    assert document != result.source_facts["documents"][0]
    target = document
    for part in fault["pointer"].strip("/").split("/"):
        target = target[int(part)] if isinstance(target, list) else target[part]
    assert target["span"] == fault["location"]["span"]
    assert target["text"] == '"candidate"'
