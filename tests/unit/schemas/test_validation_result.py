"""Check the validation result schema with accepted and rejected report shapes."""

from copy import deepcopy

import pytest

from continuous_assurance.contract_validation.schemas import validate_payload


pytestmark = pytest.mark.contract


@pytest.fixture
def result(inputs):
    return {
        "schema": "https://hirendra-rathor.github.io/continuous-assurance/schema/validation-result",
        "inputs": inputs,
        "scope": {"perspectives": ["queue-system:architecture"], "files": []},
        "coverage": "complete",
        "phases": ["source", "compilation", "graph"],
        "outcome": "pass",
        "diagnostics": [],
    }


def issue(severity="error"):
    return {
        "code": "architecture.decision-choice-required",
        "severity": severity,
        "owner": "architecture",
        "message": "A decision must state its choice.",
        "subject": "queue-system:architecture:decision/queue-capacity:choice",
    }


@pytest.mark.parametrize(
    ("outcome", "coverage", "phases", "diagnostics"),
    [
        ("pass", "complete", ["source", "compilation", "graph"], []),
        ("pass", "complete", ["source", "compilation", "graph"], [issue("warning")]),
        ("fail", "partial", ["source"], [issue()]),
        ("fail", "complete", ["source", "compilation", "graph"], [issue()]),
        ("incomplete", "partial", ["source"], []),
        ("incomplete", "partial", [], []),
    ],
)
def test_outcome_coverage_contract(
    repository, result, outcome, coverage, phases, diagnostics
):
    result.update(
        outcome=outcome, coverage=coverage, phases=phases, diagnostics=diagnostics
    )
    assert validate_payload(repository, "validation-result", result) == []


@pytest.mark.parametrize(
    "change",
    [
        {"coverage": "partial"},
        {"phases": ["source"]},
        {"diagnostics": [issue()]},
        {"outcome": "fail"},
        {"outcome": "incomplete"},
        {"extra": True},
        {"phases": ["source", "source", "graph"]},
    ],
)
def test_rejects_inconsistent_or_unsupported_result(repository, result, change):
    result.update(change)
    assert validate_payload(repository, "validation-result", result)


def test_overlapping_schema_constraints_emit_one_diagnostic(repository, result):
    result["phases"] = ["source"]
    errors = validate_payload(repository, "validation-result", result)
    assert len(errors) == 1
    assert errors[0]["code"] == "corpus.schema-invalid"
    assert errors[0]["pointer"] == "/phases"


@pytest.mark.parametrize("field", ["outcome", "coverage"])
def test_missing_discriminator_does_not_require_conflicting_results(
    repository, result, field
):
    result.update(coverage="partial", phases=["source"], outcome="incomplete")
    del result[field]
    errors = validate_payload(repository, "validation-result", result)
    assert len(errors) == 1
    assert errors[0]["message"] == f"'{field}' is a required property"


def test_diagnostic_preserves_locations_without_requiring_them(repository, location):
    diagnostic = issue()
    assert (
        validate_payload(
            repository, "validation-result", diagnostic, definition="diagnostic"
        )
        == []
    )
    diagnostic.update(location=location, pointer="/nodes/0/content/a~1b~0c")
    assert (
        validate_payload(
            repository, "validation-result", diagnostic, definition="diagnostic"
        )
        == []
    )
    invalid = deepcopy(diagnostic)
    invalid["pointer"] = "/invalid~escape"
    assert validate_payload(
        repository, "validation-result", invalid, definition="diagnostic"
    )
