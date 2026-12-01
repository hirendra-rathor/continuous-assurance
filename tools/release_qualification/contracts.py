"""Load qualification exchanges and report bounded, stable input diagnostics."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from jsonschema import Draft202012Validator

from continuous_assurance.contract_validation.schema_uris import local_schema_resolver
from continuous_assurance.yaml_loader import load_yaml, YamlLoadError

ROOT = Path(__file__).resolve().parents[2]
SCHEMAS = ROOT / "contracts/release-qualification/schemas"


class QualificationError(ValueError):
    """A failed qualification stage, with a code retained in its evidence."""

    def __init__(self, code: str, message: str):
        self.code = "release-qualification." + code
        super().__init__(f"{self.code}: {message}")


def read_document(path: Path):
    try:
        return load_yaml(path)
    except (OSError, YamlLoadError) as exc:
        raise QualificationError("unreadable-input", f"{path}: {exc}") from exc


def validate(kind: str, value, *, fragment: str = "") -> None:
    """Validate an exchange or its schema fragment before semantic checks."""
    schema = load_yaml(SCHEMAS / f"{kind}.schema.yaml")
    if fragment:
        schema = {"$ref": schema["$id"] + fragment}
    validator = Draft202012Validator(schema, registry=local_schema_resolver(ROOT))
    error = next(validator.iter_errors(value), None)
    if error:
        location = "/" + "/".join(str(part) for part in error.absolute_path)
        raise QualificationError("invalid-" + kind, f"{location}: {error.message}")


def digest(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def write_document(path: Path, value) -> None:
    """Publish a complete JSON document without exposing partially written state."""
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    temporary.replace(path)
