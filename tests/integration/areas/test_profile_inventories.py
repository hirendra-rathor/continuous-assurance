"""Pin maintained profile inventories independently of their declarations.

These integration checks bind real templates and query each manifest's graph
policy with OPA. A fixed fixture detects unintended field changes and a policy
that accidentally selects another area's registry. Parser tests own field rules.
The fixture pins structural predicate rules and closed value members. Definition
service tests check authored descriptions and ownership; compiler integration
separately exercises claims using those registrations.
"""

import json
import os
from pathlib import Path
import shutil
import subprocess

import pytest

from tests.integration.areas.reusable_area_support import selected_profile_sources

from continuous_assurance.contract_validation.repository.area_documents import (
    local_source,
    project_model_definitions,
)
from continuous_assurance.contract_validation.repository.policy_bindings import (
    shared_policy_modules,
)
from continuous_assurance.source_layouts import read_document
from tools.yaml_loader import load_yaml


pytestmark = pytest.mark.contract

PACKAGES = sorted(
    path
    for family in ("compact",)
    for path in (Path(__file__).resolve().parents[3] / "modelers" / family / "semantic-areas").glob("*/manifest.yaml")
)


def expected_inventory(manifest):
    return manifest.parents[2] / "qualification/fixtures/maintained-profile-inventories.yaml"


def test_pins_cover_the_maintained_area_inventory():
    for expected in {expected_inventory(path) for path in PACKAGES}:
        assert set(load_yaml(expected)) == {
            load_yaml(path)["id"] for path in PACKAGES if expected_inventory(path) == expected
        }


@pytest.mark.parametrize("manifest_path", PACKAGES, ids=lambda path: path.parent.name)
def test_compact_templates_leave_classifications_for_the_modeler(repository, manifest_path):
    sources = selected_profile_sources(repository, manifest_path.parent, load_yaml(manifest_path))
    grammar = sources["layout"]["markdown"]["template"]
    for path, document in sources["templates"].items():
        for field in read_document(grammar, document)["records"]:
            if field["data"].get("values") in (None, "None."):
                continue
            marker = "{{choose a value}}"
            expected = "- " + marker if field["data"]["type"] == "strings" else marker
            assert field["body"] == expected, (path, field["name"])


@pytest.mark.parametrize("manifest_path", PACKAGES, ids=lambda path: path.parent.name)
def test_profile_and_bound_policy_match_the_pinned_inventory(repository, manifest_path):
    manifest = load_yaml(manifest_path)
    package = manifest_path.parent
    expected = load_yaml(expected_inventory(manifest_path))[manifest["id"]]
    assert manifest["version"] == expected["version"]
    definitions, errors = project_model_definitions(
        repository,
        local_source(repository, package / manifest["model"]["path"]),
        manifest["id"],
        version=manifest["version"],
        **selected_profile_sources(repository, package, manifest),
    )
    assert errors == []
    actual = {
        record["id"]: record["field_types"]
        for record in definitions.records
        if record["category"] == "aspect-kind"
    }
    assert actual == expected["aspects"]

    predicates = {
        record["id"]: {
            key: value for key, value in record.items()
            if key not in {"id", "category", "location", "area", "description"}
        }
        for record in definitions.records
        if record["category"] == "predicate"
    }
    assert predicates == expected.get("predicates", {})
    value_sets = {
        record["id"]: record["values"]
        for record in definitions.records
        if record["category"] == "value-set"
    }
    assert value_sets == expected.get("value_sets", {})

    bindings = [
        binding for binding in manifest["policies"] if binding["phase"] == "graph"
    ]
    entrypoints = {binding["entrypoint"] for binding in bindings}
    assert len(entrypoints) == 1
    query = next(iter(entrypoints)).removesuffix(".diagnostics") + ".fields"
    opa = shutil.which(os.environ.get("OPA", "opa"))
    assert opa, "OPA is required to check the manifest-bound policy inventory."
    command = [opa, "eval", "--format=json", "--stdin-input"]
    for path in [
        *shared_policy_modules(repository),
        *(package / binding["path"] for binding in bindings),
    ]:
        command.extend(["--data", str(path)])
    command.append(query)
    result = subprocess.run(
        command,
        input=json.dumps({"registries": definitions.records}),
        text=True,
        capture_output=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    values = json.loads(result.stdout).get("result", [])
    assert len(values) == 1, f"The bound graph policy must define {query}."
    assert values[0]["expressions"][0]["value"] == {
        kind: {name: value for name, value in fields.items() if name != "references"}
        for kind, fields in expected["aspects"].items()
    }
