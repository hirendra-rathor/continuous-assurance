"""Validate alternate area sets through compilation, policies, and snapshots.

Real example definitions, corpus files, schemas, and OPA qualify the complete
capture boundary. No policy or compiler substitute participates in these tests.
"""

from dataclasses import replace
import shutil

from continuous_assurance.corpus_snapshots import build_corpus
from continuous_assurance.corpus_snapshots.validation import validate_snapshot


def test_external_area_set_supplies_the_whole_build_and_survives_later_edits(validation_inputs, tmp_path):
    inputs = validation_inputs
    package = tmp_path / "modeler"
    shutil.move(inputs.tooling / "modelers/compact", package)
    selected = package / "semantic-areas"
    # Package names locate manifests, but manifests own identities. This also
    # catches downstream code that reconstructs paths from an area identity.
    (selected / "architecture").rename(selected / "design-contract")
    request = replace(inputs.selection, area_root=selected, modeler_root=package)

    def after_capture(stage):
        if stage == "validating":
            shutil.rmtree(selected)

    result = build_corpus(request, tooling_root=inputs.tooling, on_stage=after_capture)
    assert result.validation_result["outcome"] == "pass", result.validation_result["diagnostics"]
    snapshot = result.snapshot.to_payload()
    assert validate_snapshot(snapshot, tooling_root=inputs.tooling) == []
    assert {"id": "repo:semantic-areas", "source": "local-files"} in snapshot["inputs"]["repositories"]
    assert snapshot["definitions"]["inputs"]["repositories"] == [
        {"id": "repo:semantic-areas", "source": "local-files"}
    ]
    architecture = next(a for a in snapshot["inputs"]["areas"] if a["id"] == "area:architecture")
    assert architecture["manifest"] == {"repository": "repo:semantic-areas", "path": "design-contract/manifest.yaml"}
    assert architecture["members"] and architecture["layout_version"] == "0.5.0"
    policies = result.validation_result["execution"]["policies"]
    assert {p["source"]["repository"] for p in policies if p["owner"] == "architecture"} == {"repo:semantic-areas"}
    assert {p["source"]["repository"] for p in policies if p["owner"] == "corpus"} == {"repo:tooling"}
