"""Public source values retain identity independently of decoded payloads."""

from dataclasses import replace

from continuous_assurance.source_models import FileSelection
from continuous_assurance.repository_sources.models import ResolvedArea


def test_resolved_area_remains_usable_in_sets_and_mapping_keys():
    area = ResolvedArea("area:example", "0.1.0", FileSelection("repo:semantic-areas", "example/manifest.yaml"))
    populated = replace(area, definition={"dependencies": []})
    assert {area, populated} == {area}
    assert {area: "selected"}[populated] == "selected"
    assert replace(area, version="0.2.0") != area
    assert (
        replace(area, model=FileSelection("repo:semantic-areas", "example/semantic-model.md")) != area
    )


def test_resolved_area_does_not_alias_its_supplied_manifest():
    definition = {"dependencies": [{"target": "area:upstream", "accepts": "0.1.0"}]}
    area = ResolvedArea("area:example", "0.1.0", FileSelection("repo:semantic-areas", "example/manifest.yaml"), definition)
    before = hash(area)
    definition["dependencies"][0]["accepts"] = "0.2.0"
    assert area.definition["dependencies"][0]["accepts"] == "0.1.0"
    area.definition["dependencies"].clear()
    assert len(definition["dependencies"]) == 1
    assert hash(area) == before
