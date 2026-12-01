"""Test Semantic Model predicate projection through the production Markdown reader.

Use the authored example Architecture model to verify projected meanings, ownership,
endpoint and scope fields, value-set merging, and rejection of invalid rows. These
integration cases cover the predicate table that maintained collection profiles
do not currently use; they do not construct a replacement registry projector.
"""

import pytest

from tests.integration.areas.reusable_area_support import selected_profile_sources
from tools.yaml_loader import load_yaml

from continuous_assurance.contract_validation.repository.area_documents import (
    local_source,
    project_model_definitions,
)


pytestmark = pytest.mark.checkpoint_baseline


@pytest.fixture
def example_model(repository):
    path = repository / (
        "contracts/continuous-assurance/examples/corpus/semantic-areas/"
        "architecture/semantic-model.md"
    )
    return path, path.read_text(encoding="utf-8")


def replace_cell(text, column, value, predicate="architecture:governs"):
    lines = text.splitlines()
    index = next(
        i for i, line in enumerate(lines) if line.startswith(f"| `{predicate}` |")
    )
    cells = [cell.strip() for cell in lines[index].split("|")[1:-1]]
    cells[column] = value
    lines[index] = "| " + " | ".join(cells) + " |"
    return "\n".join(lines) + "\n"


def project(repository, example_model, text):
    package = example_model[0].parent
    return project_model_definitions(
        repository,
        local_source(repository, example_model[0], text=text),
        "area:architecture",
        **selected_profile_sources(
            repository, package, load_yaml(package / "manifest.yaml")
        ),
    )


def test_projection_uses_explicit_edited_profile_inputs(
    repository, example_model, monkeypatch
):
    from continuous_assurance.contract_validation.repository import area_documents

    package = example_model[0].parent
    sources = selected_profile_sources(
        repository, package, load_yaml(package / "manifest.yaml")
    )
    template_path = next(
        path
        for path in sources["templates"]
        if path.endswith("decision-record.template.md")
    )
    template = sources["templates"][template_path]
    original = template["text"]
    edited = original.replace(
        "The architectural choice made for the modeled system.",
        "An edited description supplied in memory.",
    )
    assert original != edited
    sources["templates"][template_path] = local_source(
        repository, repository / template_path, text=edited
    )["documents"][0]
    model_text = example_model[1].replace(
        "One choice that can be justified and replaced independently.",
        "An edited model meaning.",
    )
    payload = local_source(repository, example_model[0], text=model_text)

    def unexpected_read(*args, **kwargs):
        pytest.fail("Projection must not reload package members.")

    monkeypatch.setattr(area_documents, "local_source", unexpected_read)
    monkeypatch.setattr(area_documents, "PackageSources", unexpected_read)
    definitions, errors = project_model_definitions(
        repository, payload, "area:architecture", **sources
    )
    assert errors == []
    aspect = definitions.model.facets["architecture:decision"]["choice"]
    assert aspect.description == "An edited model meaning."
    assert (
        aspect.fields["choice"].description
        == "An edited description supplied in memory."
    )
    assert (repository / template_path).read_text() == original


def test_projection_preserves_located_profile_diagnostics(repository, example_model):
    package = example_model[0].parent
    sources = selected_profile_sources(
        repository, package, load_yaml(package / "manifest.yaml")
    )
    template = next(iter(sources["templates"].values()))
    del template["text"]
    definitions, errors = project_model_definitions(
        repository,
        local_source(repository, example_model[0]),
        "area:architecture",
        **sources,
    )
    assert definitions is None and len(errors) == 1
    assert errors[0]["code"] == "corpus.profile-definition-invalid"
    assert errors[0]["location"]["path"] == template["source"]["path"]
    assert "requires captured Markdown text" in errors[0]["message"]


@pytest.mark.parametrize(
    "scope, cycles, cross_perspective, cross_repository",
    [
        ("same-perspective", "forbidden", False, False),
        ("cross-perspective", "allowed", True, False),
        ("cross-repository", "forbidden", True, True),
    ],
)
def test_predicate_fields_and_value_sets_are_projected(
    repository, example_model, scope, cycles, cross_perspective, cross_repository
):
    text = replace_cell(replace_cell(example_model[1], 6, scope), 7, cycles)
    model, errors = project(repository, example_model, text)
    assert errors == []
    records = {record["id"]: record for record in model.records}
    assert {record["category"] for record in records.values()} == {
        "facet-kind",
        "aspect-kind",
        "predicate",
        "value-set",
    }
    predicate = records["architecture:governs"]
    assert {key: value for key, value in predicate.items() if key != "location"} == {
        "id": "architecture:governs",
        "category": "predicate",
        "label": "Governs",
        "area": "area:architecture",
        "description": "The choice constrains how the responsibility is fulfilled.",
        "outgoing_count": "Zero or more.",
        "source_kinds": ["aspect"],
        "target_kinds": ["aspect"],
        "source_aspect_kinds": ["architecture:decision:choice"],
        "target_aspect_kinds": ["architecture:subsystem:responsibility-allocation"],
        "cross_perspective": cross_perspective,
        "cross_repository": cross_repository,
        "cycles": cycles,
    }
    assert predicate["location"]["path"] == str(
        example_model[0].relative_to(repository)
    )
    assert predicate["location"]["span"]["start"]["line"] > 0
    assert records["architecture:superseded-by"]["target_aspect_kinds"] == [
        "architecture:decision:choice"
    ]
    assert records["architecture:decision-disposition"]["values"] == [
        "candidate",
        "adopted",
        "superseded",
    ]


@pytest.mark.parametrize(
    "column, value",
    [
        (0, "`architecture:superseded-by`"),
        (0, "`other:governs`"),
        (2, "`architecture:unknown:source`"),
        (3, "`architecture:unknown:target`"),
        (3, "`architecture:unknown-facet`"),
        (6, "unbounded"),
        (7, "sometimes"),
    ],
)
def test_invalid_predicates_return_no_partial_registry(
    repository, example_model, column, value
):
    text = replace_cell(example_model[1], column, value)
    model, errors = project(repository, example_model, text)
    assert model is None
    assert {error["code"] for error in errors} == {"corpus.model-definition-invalid"}
    assert all(error["location"]["span"]["start"]["line"] > 0 for error in errors)


def test_independent_predicate_faults_keep_both_row_locations(
    repository, example_model
):
    text = replace_cell(example_model[1], 2, "`architecture:unknown:source`")
    text = replace_cell(text, 7, "sometimes", "architecture:superseded-by")
    model, errors = project(repository, example_model, text)
    assert model is None
    assert len(errors) == 2
    assert {error["code"] for error in errors} == {"corpus.model-definition-invalid"}
    assert len({error["location"]["span"]["start"]["line"] for error in errors}) == 2


def test_value_and_model_faults_aggregate_without_a_partial_registry(repository, example_model):
    text = example_model[1].replace('`"adopted"`', '`"candidate"`')
    text = replace_cell(text, 2, "`architecture:unknown:source`")
    model, errors = project(repository, example_model, text)
    assert model is None
    assert {error["code"] for error in errors} == {
        "corpus.value-set-definition-invalid", "corpus.model-definition-invalid",
    }
    assert len(errors) == 2
    assert len({error["location"]["span"]["start"]["line"] for error in errors}) == 2
