"""Reusable value definitions and their registry projection."""

from copy import deepcopy

import pytest
from tests.contract_test_support import MODEL

from continuous_assurance.semantic_areas.value_sets import project_value_sets
from continuous_assurance.contract_validation.schemas import validate_payload


@pytest.mark.parametrize("header", ["| `Value` | `Meaning` |", "| value | meaning |"])
def test_value_headers_follow_shared_structural_matching(
    repository, model_source_facts, header
):
    source = model_source_facts(MODEL.replace("| Value | Meaning |", header))
    assert project_value_sets(repository, source["documents"][0], "area:example") == project_value_sets(
        repository, model_source_facts(MODEL)["documents"][0], "area:example"
    )


@pytest.mark.parametrize("identity", ["example:availability", "example:decision:disposition"])
def test_values_project_from_markdown_with_identity_order_and_location(
    repository, model_source_facts, identity
):
    source = model_source_facts(MODEL.replace("example:availability", identity))
    before = deepcopy(source)
    records, errors = project_value_sets(
        repository, source["documents"][0], "area:example"
    )
    assert errors == []
    assert records[0]["values"] == ["available", "unavailable"]
    assert records[0]["id"] == identity
    assert records[0]["location"]["span"]["start"]["line"] == 5
    assert (
        validate_payload(
            repository, "graph-facts", records[0], definition="registryRecord"
        )
        == []
    )
    assert project_value_sets(repository, source["documents"][0], "area:example") == (
        records,
        [],
    )
    assert source == before


def test_value_set_identity_must_fit_the_registry_contract(
    repository, model_source_facts
):
    source = model_source_facts(
        MODEL.replace("example:availability", "example:decision:choice:disposition")
    )
    records, errors = project_value_sets(
        repository, source["documents"][0], "area:example"
    )
    assert records == []
    assert [(error["code"], error["pointer"]) for error in errors] == [
        ("corpus.value-set-definition-invalid", "/facts/2")
    ]
    assert errors[0]["location"]["span"]["start"]["line"] == 5


@pytest.mark.parametrize(
    "before,after",
    [
        ("example:availability", "other:availability"),
        ("example:availability", "example:123"),
        ("| Value | Meaning |", "| Value | Comment |"),
        ('`"unavailable"`', '`"available"`'),
        ('`"available"`', "`true`"),
        ('`"available"`', '"available"'),
        ('`"available"`', '`""`'),
        ('`"available"`', "`not JSON`"),
        ('`"available"` | The resource can serve a request.', '`"available"`'),
        ("The resource can serve a request.", ""),
    ],
)
def test_invalid_definitions_never_produce_a_partial_registry(
    repository, model_source_facts, before, after
):
    source = model_source_facts(MODEL.replace(before, after))
    records, errors = project_value_sets(
        repository, source["documents"][0], "area:example"
    )
    assert records == []
    assert {error["code"] for error in errors} == {
        "corpus.value-set-definition-invalid"
    }
    assert all(error["pointer"].startswith("/facts/") for error in errors)


def test_independent_definition_faults_aggregate(repository, model_source_facts):
    source = model_source_facts(
        MODEL.replace('`"available"`', "`false`").replace('`"unavailable"`', "`42`")
    )
    records, errors = project_value_sets(
        repository, source["documents"][0], "area:example"
    )
    assert records == []
    assert len(errors) == 2
    assert errors[0]["pointer"] != errors[1]["pointer"]
    assert [error["location"]["span"]["start"]["line"] for error in errors] == [9, 10]
    for error in errors:
        assert error["location"]["path"] == "semantic-model.md"
        assert (
            validate_payload(
                repository, "validation-result", error, definition="diagnostic"
            )
            == []
        )


def test_duplicate_value_identifies_its_authored_row(repository, model_source_facts):
    document = model_source_facts(MODEL.replace('`"unavailable"`', '`"available"`'))["documents"][0]
    records, errors = project_value_sets(repository, document, "area:example")
    assert records == [] and len(errors) == 1
    assert errors[0]["code"] == "corpus.value-set-definition-invalid"
    assert errors[0]["location"]["span"]["start"]["line"] == 10
    assert "/rows/" in errors[0]["pointer"]


@pytest.mark.parametrize(
    "suffix", ["\n### example:availability\n", "\n| Value | Meaning |\n| --- | --- |\n"]
)
def test_duplicate_set_or_table_is_rejected(repository, model_source_facts, suffix):
    records, errors = project_value_sets(
        repository, model_source_facts(MODEL + suffix)["documents"][0], "area:example"
    )
    assert records == []
    assert errors[0]["code"] == "corpus.value-set-definition-invalid"


def test_empty_set_is_invalid_but_an_area_can_have_no_sets(
    repository, model_source_facts
):
    records, errors = project_value_sets(
        repository,
        model_source_facts(MODEL.split("| `")[0])["documents"][0],
        "area:example",
    )
    assert records == []
    assert errors[0]["code"] == "corpus.value-set-definition-invalid"
    assert project_value_sets(
        repository,
        model_source_facts(
            "# Model\n\n## Value Definitions\n\nNo closed value sets.\n"
        )["documents"][0],
        "area:example",
    ) == ([], [])


@pytest.mark.parametrize("change", ["section", "identity", "area"])
def test_unusable_input_stops_dependent_definition_checks(
    repository, model_source_facts, change
):
    source = model_source_facts(MODEL)
    area = "area:example"
    if change == "section":
        source["documents"][0]["facts"][1]["text"] = "Wrong section"
    elif change == "identity":
        source["documents"][0]["facts"][1]["id"] = "f1"
    else:
        area = "demo:perspective"
    records, errors = project_value_sets(repository, source["documents"][0], area)
    assert records == []
    assert [error["code"] for error in errors] == ["corpus.value-set-input-invalid"]


def test_schema_failure_is_fatal(repository, model_source_facts):
    source = model_source_facts(MODEL)
    source["documents"][0]["facts"] = "not facts"
    records, errors = project_value_sets(
        repository, source["documents"][0], "area:example"
    )
    assert records == []
    assert {error["code"] for error in errors} == {"corpus.schema-invalid"}


@pytest.mark.parametrize("replacement", ["", "#### example:availability"])
def test_unselected_explanatory_content_declares_no_value_set(repository, model_source_facts, replacement):
    # The selected layout preserves headings and tables outside its value-set selector.
    source = model_source_facts(MODEL.replace("### example:availability", replacement))
    assert project_value_sets(repository, source["documents"][0], "area:example") == ([], [])
