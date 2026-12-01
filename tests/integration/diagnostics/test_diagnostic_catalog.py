"""Check the shared diagnostic catalog against validator codes and its schema.

These contract tests verify coverage, severity, and policy-failure classification,
and reject malformed or duplicate catalog entries before consumers use them.
"""

import ast
import re
from copy import deepcopy

import pytest

from continuous_assurance.contract_validation.schemas import (
    diagnostic,
    validate_payload,
)
from tools.yaml_loader import YamlLoadError, load_yaml, load_yaml_bytes


pytestmark = [pytest.mark.contract, pytest.mark.checkpoint_baseline]


@pytest.fixture
def catalog(repository):
    return load_yaml(
        repository
        / "contracts/continuous-assurance/vocabularies/corpus-diagnostics.yaml"
    )


def test_catalog_matches_codes_emitted_by_the_implemented_validators(
    repository, catalog
):
    assert (
        validate_payload(repository, "validation-result", catalog, definition="catalog")
        == []
    )
    emitted = set()
    for path in (repository / "src/continuous_assurance").rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            # Producers can carry a code through a typed input exception before
            # constructing the diagnostic. Inventory literal codes across both
            # parsing and validation, including those exception paths.
            if (
                isinstance(node, ast.Constant)
                and isinstance(node.value, str)
                and node.value.startswith("corpus.")
            ):
                emitted.add(node.value)
    for path in (repository / "contracts/continuous-assurance/validation-policy").rglob(
        "*.rego"
    ):
        if not path.name.endswith("_test.rego"):
            emitted.update(re.findall(r'"(corpus\.[a-z][a-z0-9-]*)"', path.read_text()))
    assert emitted == set(catalog["diagnostics"])
    for code, entry in catalog["diagnostics"].items():
        example = diagnostic(code, entry["condition"])
        assert example["severity"] == entry["severity"]
        assert (
            validate_payload(
                repository, "validation-result", example, definition="diagnostic"
            )
            == []
        )


def test_shared_and_native_prerequisite_codes_are_cataloged(repository, catalog):
    from continuous_assurance.integrity_engine.checks import GRAPH_CHECKS

    suite = load_yaml(
        repository / "contracts/continuous-assurance/validation-policy/manifest.yaml"
    )
    declared = {
        code for check in suite["checks"] for code in check["prerequisite_codes"]
    }
    declared.update(code for check in GRAPH_CHECKS for code in check.prerequisite_codes)
    assert declared <= catalog["diagnostics"].keys()


@pytest.mark.parametrize(
    "code", ["corpus.policy-evaluation-failed", "corpus.policy-result-invalid"]
)
def test_policy_failures_belong_to_binding_checks_in_both_phases(catalog, code):
    assert catalog["diagnostics"][code]["check"] == "binding"


@pytest.mark.parametrize(
    "field,value",
    [
        ("severity", "fatal"),
        ("check", "unowned"),
        ("condition", ""),
    ],
)
def test_invalid_catalog_entry_is_rejected(repository, catalog, field, value):
    invalid = deepcopy(catalog)
    invalid["diagnostics"]["corpus.schema-invalid"][field] = value
    assert validate_payload(
        repository, "validation-result", invalid, definition="catalog"
    )


def test_invalid_catalog_code_is_rejected(repository, catalog):
    catalog["diagnostics"]["CA_LEGACY_CODE"] = catalog["diagnostics"].pop(
        "corpus.schema-invalid"
    )
    assert validate_payload(
        repository, "validation-result", catalog, definition="catalog"
    )


@pytest.mark.parametrize("severity", ["error", "warning"])
def test_duplicate_catalog_codes_are_rejected_before_they_can_overwrite_a_rule(
    severity,
):
    serialized = f"diagnostics:\n  corpus.schema-invalid: {{severity: error}}\n  corpus.schema-invalid: {{severity: {severity}}}\n"
    with pytest.raises(YamlLoadError, match="duplicate key"):
        load_yaml_bytes(serialized.encode())
