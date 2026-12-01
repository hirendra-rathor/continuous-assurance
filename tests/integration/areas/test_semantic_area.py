"""Semantic Area manifests, package membership, and dependencies."""

import json
import re
from copy import deepcopy

import pytest
from tests.contract_test_support import EXAMPLE_AREAS, codes, write_manifest

from continuous_assurance.contract_validation.repository.semantic_area import (
    validate_semantic_area,
)
from continuous_assurance.contract_validation.schemas import validate_payload
from tools.yaml_loader import load_yaml, load_yaml_bytes


@pytest.mark.parametrize("area", EXAMPLE_AREAS)
def test_manifest_template_reproduces_example_bindings(repository, area):
    root = repository / "contracts/continuous-assurance"
    manifest = load_yaml(root / f"examples/corpus/semantic-areas/{area}/manifest.yaml")
    template = (root / "authoring/semantic-area/manifest.template.yaml").read_text()
    # Existing examples cover empty and populated dependencies, several templates,
    # and graph policies without another maintained example package.
    parameters = {"area_slug": area, "area_version": manifest["version"]}
    parameters.update(
        {
            key: json.dumps(manifest[key])
            for key in ("dependencies", "templates", "policies", "policy_tests", "shared_profile")
        }
    )
    # Template guidance is not part of the completed manifest.
    body = "\n".join(
        line for line in template.splitlines() if not line.startswith("#")
    )
    populated = re.sub(
        r"\{\{([a-z_]+)\}\}", lambda match: parameters[match[1]], body
    )
    assert "{{" not in populated
    result = load_yaml_bytes(populated.encode())
    assert result == manifest
    assert validate_payload(repository, "semantic-area", result) == []


def test_manifest_binds_all_package_files(repository, package):
    root, manifest = package
    assert validate_payload(repository, "semantic-area", manifest) == []
    assert validate_semantic_area(repository, root) == []


def test_member_edits_do_not_require_a_manifest_refresh(repository, package):
    root, _ = package
    before = (root / "manifest.yaml").read_bytes()
    for path in root.rglob("*"):
        if path.is_file() and path.name != "manifest.yaml":
            path.write_text(path.read_text() + "\n# Updated content\n")
    assert validate_semantic_area(repository, root) == []
    assert (root / "manifest.yaml").read_bytes() == before


@pytest.mark.parametrize(
    "mutation",
    [
        {"version": "1.0"},
        {"policies": []},
        {"dependencies": [{"target": "queue-system:architecture:decision/queue-capacity", "accepts": "0.1.0"}]},
        {"model": {"path": "../semantic-model.md"}},
        {"profile": {"path": "representation-profile.md"}},
        {
            "policy_tests": [
                {
                    "path": "validation-policy/content.rego",
                }
            ]
        },
    ],
)
def test_schema_failure_stops_dependent_file_checks(repository, package, mutation):
    root, manifest = package
    manifest.update(mutation)
    write_manifest(root, manifest)
    (root / "semantic-model.md").unlink()
    assert set(codes(validate_semantic_area(repository, root))) == {
        "corpus.schema-invalid"
    }


@pytest.mark.parametrize(
    "body", ["id: [\n", "id: one\nid: two\n", "? [list, key]\n: bad\n"]
)
def test_unreadable_yaml_is_a_fatal_prerequisite(repository, package, body):
    root, _ = package
    (root / "manifest.yaml").write_text(body)
    assert codes(validate_semantic_area(repository, root)) == [
        "corpus.manifest-unreadable"
    ]


def test_missing_manifest_is_a_fatal_prerequisite(repository, package):
    root, _ = package
    (root / "manifest.yaml").unlink()
    assert codes(validate_semantic_area(repository, root)) == [
        "corpus.manifest-unreadable"
    ]


def test_independent_missing_and_unlisted_members_aggregate(repository, package):
    root, _ = package
    (root / "representation-profile/main.md").unlink()
    (root / "validation-policy/unbound.rego").write_text("package unbound\n")
    errors = validate_semantic_area(repository, root)
    assert codes(errors) == [
        "corpus.member-unlisted",
        "corpus.member-unreadable",
    ]
    assert errors == validate_semantic_area(repository, root)


def test_duplicate_paths_are_rejected(repository, package):
    root, manifest = package
    manifest["templates"].append(deepcopy(manifest["templates"][0]))
    write_manifest(root, manifest)
    assert codes(validate_semantic_area(repository, root)) == [
        "corpus.member-duplicate"
    ]


def test_symlink_alias_is_rejected(repository, package):
    root, manifest = package
    (root / "representation-profile/alias.template.md").symlink_to("entry.template.md")
    manifest["templates"].append(
        {**manifest["templates"][0], "path": "representation-profile/alias.template.md"}
    )
    write_manifest(root, manifest)
    assert codes(validate_semantic_area(repository, root)) == [
        "corpus.member-duplicate"
    ]


@pytest.mark.parametrize("relative", ["manifest.yaml", "semantic-model.md"])
def test_symlink_escape_is_rejected_before_reading(
    repository, package, tmp_path, relative
):
    root, _ = package
    outside = tmp_path / "outside"
    outside.write_bytes((root / relative).read_bytes())
    (root / relative).unlink()
    (root / relative).symlink_to(outside)
    assert codes(validate_semantic_area(repository, root)) == [
        "corpus.member-outside-package"
    ]


def test_policy_test_cannot_be_loaded_as_production_module(repository, package):
    root, manifest = package
    test = manifest["policy_tests"][0]
    manifest["policies"].append(
        {**test, "phase": "source", "entrypoint": "data.example.diagnostics"}
    )
    write_manifest(root, manifest)
    errors = validate_payload(repository, "semantic-area", manifest)
    assert codes(errors) == ["corpus.schema-invalid"]
    assert errors[0]["pointer"] == "/policies/1/path"
    assert codes(validate_semantic_area(repository, root)) == [
        "corpus.schema-invalid",
    ]


@pytest.mark.parametrize(
    "dependencies",
    [
        [{"target": "area:example", "accepts": "0.1.0"}],
        [{"target": "area:upstream", "accepts": ">=0.2.0 <0.1.0"}],
        [{"target": "area:upstream", "accepts": ">=0.1.0 <0.1.0"}],
        [{"target": "area:upstream", "accepts": "0.1.0"}] * 2,
    ],
)
def test_local_dependency_contradictions(repository, package, dependencies):
    root, manifest = package
    manifest["dependencies"] = dependencies
    write_manifest(root, manifest)
    assert codes(validate_semantic_area(repository, root)) == [
        "corpus.dependency-invalid"
    ]


def test_numeric_version_order_and_external_dependency_resolution_boundary(
    repository, package
):
    root, manifest = package
    manifest["dependencies"] = [
        {"target": "area:upstream", "accepts": ">=0.9.0 <0.10.0"}
    ]
    write_manifest(root, manifest)
    assert validate_semantic_area(repository, root) == []


@pytest.mark.parametrize("area", EXAMPLE_AREAS)
def test_illustrative_area_package_is_bound(repository, area):
    root = (
        repository
        / "contracts/continuous-assurance/examples/corpus/semantic-areas"
        / area
    )
    assert validate_semantic_area(repository, root) == []
