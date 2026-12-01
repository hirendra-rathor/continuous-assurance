"""Qualify offline measurement records against shared diagnostic and marker contracts.

Analysis uses retained evidence; no construction workflow or model session runs.
"""

from pathlib import Path
import pytest

from tools.construction_measurement.records import PACKAGE
from tools.construction_measurement.records import MeasurementError, validate
from tools.yaml_loader import load_yaml


pytestmark = pytest.mark.contract


ROOT = Path(__file__).resolve().parents[3]


def test_measurement_diagnostic_categories_name_existing_corpus_codes():
    from tools.construction_measurement.validation import DIAGNOSTIC_CATEGORIES

    catalog = load_yaml(ROOT / "contracts/continuous-assurance/vocabularies/corpus-diagnostics.yaml")
    assert DIAGNOSTIC_CATEGORIES.keys() <= catalog["diagnostics"].keys()
    # Query availability, workspace preparation, and reader access are outside construction
    # validation. Graph structure mixes authored constraints and projection
    # faults, so no single category fits. Keep exclusions explicit so each new
    # diagnostic still requires a classification decision.
    assert catalog["diagnostics"].keys() - DIAGNOSTIC_CATEGORIES.keys() == {
        "corpus.context-selection-incomplete", "corpus.context-response-too-large",
        "corpus.graph-scope-unavailable", "corpus.graph-structure-invalid",
        "corpus.graph-file-evidence-unsupported", "corpus.graph-file-evidence-incomplete",
        "corpus.workspace-input-invalid", "corpus.modeling-scope-invalid", "corpus.workspace-root-unavailable",
        "corpus.workspace-path-invalid", "corpus.workspace-context-invalid",
        "corpus.workspace-identity-mismatch",
        "corpus.workspace-shape-invalid", "corpus.workspace-write-failed",
        "corpus.workspace-tooling-invalid",
        "corpus.workspace-unassociated", "corpus.workspace-layout-unsupported",
        "corpus.workspace-ambiguous", "corpus.workspace-registry-busy",
        "corpus.workspace-registry-invalid",
        "corpus.workspace-access-denied", "corpus.workspace-repository-mismatch",
        "corpus.workspace-source-changed", "corpus.checkout-unverified",
    }
    assert DIAGNOSTIC_CATEGORIES["corpus.profile-structure-invalid"] == "tooling-contract"
    for code in ("corpus.source-dirty", "corpus.source-index-flags", "corpus.source-line-endings", "corpus.source-transformation"):
        assert DIAGNOSTIC_CATEGORIES[code] == "tooling-contract"
    assert DIAGNOSTIC_CATEGORIES["corpus.field-required"] == "profile-conformance"
    assert DIAGNOSTIC_CATEGORIES["corpus.aspect-required"] == "profile-conformance"


def test_marker_purposes_match_the_offline_completion_categories():
    from tools.construction_measurement.completion import PURPOSES

    schema = load_yaml(PACKAGE / "measurement.schema.yaml")["$defs"]
    purposes = schema["activity"]["properties"]["purpose"]["enum"]
    assert purposes == list(PURPOSES)
    for purpose in purposes:
        validate({"activity": "authoring", "purpose": purpose, "subject": "fixture", "reason": "initial"}, "activity")


@pytest.mark.parametrize("purpose", [None, "invented", ""])
def test_activity_markers_reject_missing_or_unsupported_purpose(purpose):
    marker = {"activity": "authoring", "subject": "fixture", "reason": "initial"}
    if purpose is not None:
        marker["purpose"] = purpose
    with pytest.raises(MeasurementError, match="invalid-record"):
        validate(marker, "activity")


def test_measurement_cli_exposes_only_offline_operations(monkeypatch, capsys):
    from tools.construction_measurement.__main__ import main

    monkeypatch.setattr("sys.argv", ["construction_measurement", "run", "/unused/plan.yaml"])
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 2
    assert "invalid choice: 'run'" in capsys.readouterr().err
