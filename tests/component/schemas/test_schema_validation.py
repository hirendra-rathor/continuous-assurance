"""Exercise the schema validation tool on maintained schemas and bounded temporary schema roots."""

from __future__ import annotations

from pathlib import Path

import yaml

from tools.schema_uris import SCHEMA_ID_PREFIX
from tools.validate_schemas import main, validate


REPO_ROOT = Path(__file__).resolve().parents[3]
RETAINED_SCHEMA_ROOTS = (
    Path("contracts/continuous-assurance"),
    Path("contracts/cli"),
)
DRAFT_2020_12_URI = "https://json-schema.org/draft/2020-12/schema"


def _write_schema(
    repo_root: Path,
    package: str,
    resource: str,
    **overrides: object,
) -> Path:
    schema_path = (
        repo_root
        / "contracts"
        / package
        / "schemas"
        / f"{resource}.schema.yaml"
    )
    schema_path.parent.mkdir(parents=True, exist_ok=True)
    schema: dict[str, object] = {
        "$schema": DRAFT_2020_12_URI,
        "$id": f"{SCHEMA_ID_PREFIX}{package}/{resource}",
        "type": "object",
    }
    schema.update(overrides)
    schema_path.write_text(
        yaml.safe_dump(schema, sort_keys=False),
        encoding="utf-8",
    )
    return schema_path


def test_retained_schema_scope_validates() -> None:
    assert validate(REPO_ROOT, RETAINED_SCHEMA_ROOTS) == []


def test_cli_accepts_repeated_schema_roots(
    capsys, tmp_path: Path,
) -> None:
    _write_schema(tmp_path, "first", "example")
    _write_schema(tmp_path, "second", "example")
    result = main(
        [
            "--repo-root",
            str(tmp_path),
            "--schema-root",
            "contracts/first",
            "--schema-root",
            "contracts/second",
        ]
    )

    assert result == 0
    assert "validated repository schemas" in capsys.readouterr().out


def test_scoped_validation_reports_unresolved_reference(
    tmp_path: Path,
) -> None:
    _write_schema(
        tmp_path,
        "sample",
        "example",
        properties={
            "value": {
                "$ref": f"{SCHEMA_ID_PREFIX}missing/value",
            }
        },
    )

    errors = validate(tmp_path, (Path("contracts/sample"),))

    assert len(errors) == 1
    assert "unresolved $ref" in errors[0]
    assert f"{SCHEMA_ID_PREFIX}missing/value" in errors[0]


def test_scoped_validation_checks_embedded_examples(
    tmp_path: Path,
) -> None:
    _write_schema(
        tmp_path,
        "sample",
        "example",
        properties={"name": {"type": "string"}},
        required=["name"],
        examples=[{"name": 42}],
    )

    errors = validate(tmp_path, (Path("contracts/sample"),))

    assert len(errors) == 1
    assert "examples[0].name" in errors[0]
    assert "is not of type 'string'" in errors[0]
