"""Exercise the schema URI resolver for canonical IDs and local files.

Real repository schemas and temporary resources exercise core and named-package
identities, fragments, containment, and invalid mappings without network access.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from referencing.exceptions import NoSuchResource

from continuous_assurance.yaml_loader import load_trusted_yaml
from continuous_assurance.contract_validation.schema_uris import (
    SCHEMA_ID_PREFIX,
    local_schema_resolver,
    schema_id,
    schema_id_for_path,
    schema_id_for_repo_path,
    schema_path_for_id,
)


REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
REPOSITORY_SCHEMA_PATHS = tuple(
    sorted(
        [
            *(REPOSITORY_ROOT / "taxonomy").rglob("*.schema.yaml"),
            *(REPOSITORY_ROOT / "contracts").rglob("*.schema.yaml"),
        ]
    )
)


def _write_schema(path: Path, schema_id: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "\n".join(
            (
                "$schema: https://json-schema.org/draft/2020-12/schema",
                f"$id: {schema_id}",
                "type: object",
                "",
            )
        ),
        encoding="utf-8",
    )


@pytest.mark.parametrize(
    "path",
    REPOSITORY_SCHEMA_PATHS,
    ids=lambda path: path.relative_to(REPOSITORY_ROOT).as_posix(),
)
def test_repository_schema_id_and_path_mapping_round_trip(path: Path) -> None:
    schema = load_trusted_yaml(path)
    schema_id = schema_id_for_path(REPOSITORY_ROOT, path)

    assert schema["$id"] == schema_id
    assert schema_path_for_id(REPOSITORY_ROOT, schema_id) == path
    assert schema_path_for_id(REPOSITORY_ROOT, f"{schema_id}#/$defs/confidence") == path


@pytest.mark.parametrize(
    ("repo_path", "schema_id"),
    (
        (
            Path("contracts/continuous-assurance/schemas/common.schema.yaml"),
            "https://hirendra-rathor.github.io/continuous-assurance/schema/common",
        ),
        (
            Path("contracts/agent-tools/schemas/files.schema.yaml"),
            "https://hirendra-rathor.github.io/continuous-assurance/schema/agent-tools/files",
        ),
        (
            Path("contracts/workflows/schemas/run-outcomes.schema.yaml"),
            "https://hirendra-rathor.github.io/continuous-assurance/schema/workflows/run-outcomes",
        ),
    ),
)
def test_schema_id_uses_semantic_package_and_extensionless_resource(
    repo_path: Path,
    schema_id: str,
) -> None:
    assert schema_id_for_repo_path(repo_path) == schema_id
    assert schema_path_for_id(REPOSITORY_ROOT, schema_id) == REPOSITORY_ROOT / repo_path


@pytest.mark.parametrize(
    ("resource", "package", "expected"),
    (
        ("common", "continuous-assurance", "https://hirendra-rathor.github.io/continuous-assurance/schema/common"),
        ("files", "agent-tools", "https://hirendra-rathor.github.io/continuous-assurance/schema/agent-tools/files"),
        ("run-outcomes", "workflows", "https://hirendra-rathor.github.io/continuous-assurance/schema/workflows/run-outcomes"),
        ("new-resource", "new-package", "https://hirendra-rathor.github.io/continuous-assurance/schema/new-package/new-resource"),
    ),
)
def test_schema_id_from_semantic_names(resource: str, package: str, expected: str) -> None:
    assert schema_id(resource, package=package) == expected
    assert schema_id_for_repo_path(f"contracts/{package}/schemas/{resource}.schema.yaml") == expected


def test_schema_id_defaults_to_the_core_package() -> None:
    assert schema_id("common") == "https://hirendra-rathor.github.io/continuous-assurance/schema/common"


@pytest.mark.parametrize("segment", ("", "../common", "Sample", "sample_name", "common#/$defs/name"))
@pytest.mark.parametrize("field", ("resource", "package"))
def test_schema_id_rejects_noncanonical_names(segment: str, field: str) -> None:
    arguments = {"resource": "common", "package": "sample", field: segment}
    with pytest.raises(ValueError, match=f"invalid schema {field}"):
        schema_id(**arguments)


def test_new_contract_package_requires_no_resolver_registration(tmp_path: Path) -> None:
    relative_path = Path(
        "contracts/new-package/schemas/new-resource.schema.yaml"
    )
    schema_id = f"{SCHEMA_ID_PREFIX}new-package/new-resource"
    path = tmp_path / relative_path
    _write_schema(path, schema_id)

    assert schema_id_for_repo_path(relative_path) == schema_id
    assert schema_path_for_id(tmp_path, schema_id) == path
    assert (
        local_schema_resolver(tmp_path).get_or_retrieve(schema_id).value.contents["$id"]
        == schema_id
    )


def test_local_resolver_loads_a_schema_without_a_catalog() -> None:
    schema_id = f"{SCHEMA_ID_PREFIX}common"

    resolved = local_schema_resolver(REPOSITORY_ROOT).resolver().lookup(
        f"{schema_id}#/$defs/displayName"
    )

    assert resolved.contents["type"] == "string"
    assert resolved.contents["minLength"] == 1


def test_core_and_named_package_resources_have_distinct_ids(tmp_path: Path) -> None:
    registry = local_schema_resolver(tmp_path)
    for package, suffix in (("continuous-assurance", "shared"), ("sample", "sample/shared")):
        path = tmp_path / "contracts" / package / "schemas/shared.schema.yaml"
        schema_id = f"{SCHEMA_ID_PREFIX}{suffix}"
        _write_schema(path, schema_id)

        assert schema_id_for_path(tmp_path, path) == schema_id
        assert schema_path_for_id(tmp_path, schema_id) == path
        assert registry.get_or_retrieve(schema_id).value.contents["$id"] == schema_id


def test_core_schema_id_omits_the_package_segment() -> None:
    with pytest.raises(ValueError, match="canonical schema ID suffix"):
        schema_path_for_id(REPOSITORY_ROOT, f"{SCHEMA_ID_PREFIX}continuous-assurance/common")


def test_local_resolver_loads_schemas_lazily(tmp_path: Path) -> None:
    schema_id = f"{SCHEMA_ID_PREFIX}late-package/late-resource"
    registry = local_schema_resolver(tmp_path)
    _write_schema(
        tmp_path
        / "contracts"
        / "late-package"
        / "schemas"
        / "late-resource.schema.yaml",
        schema_id,
    )

    assert registry.get_or_retrieve(schema_id).value.contents["$id"] == schema_id


def test_local_resolver_requires_exact_loaded_schema_id(tmp_path: Path) -> None:
    schema_id = f"{SCHEMA_ID_PREFIX}sample/example"
    _write_schema(
        tmp_path / "contracts/sample/schemas/example.schema.yaml",
        f"{SCHEMA_ID_PREFIX}sample/wrong",
    )

    with pytest.raises(NoSuchResource):
        local_schema_resolver(tmp_path).get_or_retrieve(schema_id)


def test_schema_mapping_rejects_ambiguous_physical_matches(tmp_path: Path) -> None:
    schema_id = f"{SCHEMA_ID_PREFIX}shared/example"
    _write_schema(
        tmp_path / "contracts/shared/schemas/example.schema.yaml",
        schema_id,
    )
    _write_schema(
        tmp_path / "taxonomy/domain/shared/schemas/example.schema.yaml",
        schema_id,
    )

    with pytest.raises(ValueError, match="multiple local schema files"):
        schema_path_for_id(tmp_path, schema_id)

    with pytest.raises(NoSuchResource):
        local_schema_resolver(tmp_path).get_or_retrieve(schema_id)


@pytest.mark.parametrize("suffix", ["missing", "missing/example"])
def test_schema_mapping_rejects_missing_physical_match(tmp_path: Path, suffix: str) -> None:
    schema_id = f"{SCHEMA_ID_PREFIX}{suffix}"

    with pytest.raises(ValueError, match="no local schema file"):
        schema_path_for_id(tmp_path, schema_id)

    with pytest.raises(NoSuchResource):
        local_schema_resolver(tmp_path).get_or_retrieve(schema_id)


def test_schema_id_for_path_rejects_path_outside_repository(
    tmp_path: Path,
) -> None:
    repo_root = tmp_path / "repository"
    repo_root.mkdir()
    outside_path = tmp_path / "outside.schema.yaml"

    with pytest.raises(ValueError, match="must be under repository root"):
        schema_id_for_path(repo_root, outside_path)


def test_schema_mapping_rejects_physical_symlink_escape(tmp_path: Path) -> None:
    repo_root = tmp_path / "repository"
    schemas_link = repo_root / "contracts/sample/schemas"
    schemas_link.parent.mkdir(parents=True)
    outside_schemas = tmp_path / "outside-schemas"
    outside_schemas.mkdir()
    schemas_link.symlink_to(outside_schemas, target_is_directory=True)
    schema_id = f"{SCHEMA_ID_PREFIX}sample/example"
    _write_schema(outside_schemas / "example.schema.yaml", schema_id)

    with pytest.raises(ValueError, match="schema ID escapes"):
        schema_path_for_id(repo_root, schema_id)


def test_schema_mapping_fails_closed_when_other_candidate_escapes(
    tmp_path: Path,
) -> None:
    repo_root = tmp_path / "repository"
    schemas_link = repo_root / "contracts/shared/schemas"
    schemas_link.parent.mkdir(parents=True)
    outside_schemas = tmp_path / "outside-schemas"
    outside_schemas.mkdir()
    schemas_link.symlink_to(outside_schemas, target_is_directory=True)
    schema_id = f"{SCHEMA_ID_PREFIX}shared/example"
    _write_schema(
        repo_root / "taxonomy/domain/shared/schemas/example.schema.yaml",
        schema_id,
    )

    with pytest.raises(ValueError, match="schema ID escapes"):
        schema_path_for_id(repo_root, schema_id)


@pytest.mark.parametrize(
    "path",
    (
        "taxonomy/artifacts/sample/schemas/example.schema.yaml",
        "taxonomy/domain/failure-modes/example.schema.yaml",
        "contracts/sample/example.schema.yaml",
        "contracts/sample/schemas/nested/example.schema.yaml",
        "schemas/sample/example.schema.yaml",
    ),
)
def test_repository_schema_paths_must_match_a_supported_shape(path: str) -> None:
    with pytest.raises(ValueError, match="schema path must match"):
        schema_id_for_repo_path(path)


@pytest.mark.parametrize(
    "path",
    (
        "/contracts/sample/schemas/example.schema.yaml",
        "contracts//sample/schemas/example.schema.yaml",
        "contracts/./sample/schemas/example.schema.yaml",
        "contracts/sample/../sample/schemas/example.schema.yaml",
        r"contracts\sample\schemas\example.schema.yaml",
    ),
)
def test_repository_schema_paths_must_be_canonical_posix_paths(path: str) -> None:
    with pytest.raises(ValueError, match="invalid repository schema path"):
        schema_id_for_repo_path(path)


@pytest.mark.parametrize(
    "path",
    (
        "contracts/Sample/schemas/example.schema.yaml",
        "contracts/sample_package/schemas/example.schema.yaml",
        "contracts/sample/schemas/Example.schema.yaml",
        "contracts/sample/schemas/example.json",
        "contracts/sample/schemas/.schema.yaml",
    ),
)
def test_repository_schema_paths_require_canonical_segments_and_suffix(
    path: str,
) -> None:
    with pytest.raises(ValueError):
        schema_id_for_repo_path(path)


@pytest.mark.parametrize(
    "schema_id",
    [
        pytest.param("https://example.com/continuous-assurance/schema/common", id="foreign-origin"),
        pytest.param(
            "https://defenseloop.ai/schema/continuous-assurance/common",
            id="former-namespace",
        ),
        pytest.param(
            "https://hirendra-rathor.github.io/continuous-assurance/schemas/common",
            id="plural-prefix",
        ),
        pytest.param(
            "https://hirendra-rathor.github.io/cloud/schema/common",
            id="foreign-product",
        ),
        pytest.param(
            "https://hirendra-rathor.github.io/continuous-assurance-foo/schema/common",
            id="product-prefix-boundary",
        ),
    ],
)
def test_schema_mapping_requires_canonical_prefix(schema_id: str) -> None:
    with pytest.raises(ValueError) as error:
        schema_path_for_id(REPOSITORY_ROOT, schema_id)
    assert str(error.value) == f"schema ID must start with {SCHEMA_ID_PREFIX}: {schema_id}"


@pytest.mark.parametrize(
    "schema_id",
    [
        pytest.param(SCHEMA_ID_PREFIX, id="empty-suffix"),
        pytest.param(f"{SCHEMA_ID_PREFIX}/x/y", id="leading-slash"),
        pytest.param(f"{SCHEMA_ID_PREFIX}x/y/", id="trailing-slash"),
        pytest.param(f"{SCHEMA_ID_PREFIX}x//y", id="double-slash"),
        pytest.param(f"{SCHEMA_ID_PREFIX}x/./y", id="dot-segment"),
        pytest.param(f"{SCHEMA_ID_PREFIX}x\\y", id="backslash"),
        pytest.param(f"{SCHEMA_ID_PREFIX}../x", id="parent-segment"),
        pytest.param(f"{SCHEMA_ID_PREFIX}x/y/z", id="extra-segment"),
        pytest.param(f"{SCHEMA_ID_PREFIX}x/y.schema.yaml", id="physical-suffix"),
        pytest.param(f"{SCHEMA_ID_PREFIX}X/y", id="uppercase-package"),
        pytest.param(f"{SCHEMA_ID_PREFIX}x/y_name", id="underscore-resource"),
        pytest.param(f"{SCHEMA_ID_PREFIX}x/y?version=1", id="query"),
        pytest.param(f"{SCHEMA_ID_PREFIX}x/%2F", id="encoded-separator"),
    ],
)
def test_schema_mapping_rejects_noncanonical_ids(
    tmp_path: Path,
    schema_id: str,
) -> None:
    with pytest.raises(ValueError, match=r"schema (package|resource)|canonical schema ID suffix"):
        schema_path_for_id(tmp_path, schema_id)
