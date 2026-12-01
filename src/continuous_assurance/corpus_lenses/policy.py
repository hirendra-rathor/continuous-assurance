"""Capture and validate selection policy without a corpus or UI inventory."""

from pathlib import Path

from continuous_assurance.yaml_loader import load_yaml, YamlLoadError
from ..contract_validation.schemas import schema_validator
from .models import LensDefinition, LensError


def load_policy(tooling_root: Path, path: Path | None = None) -> tuple[LensDefinition, ...]:
    """Fail fast on an unusable policy; predicate availability is snapshot-specific."""
    validator = schema_validator(tooling_root, "lens-policy")
    try:
        payload = load_yaml(path or tooling_root / "contracts/continuous-assurance/lenses.yaml")
        error = next(validator.iter_errors(payload), None)
        if error:
            raise ValueError(error.message)
        definitions = tuple(LensDefinition(item["id"], item["title"], item["direction"],
                            tuple(item["categories"]), tuple(item["predicates"])) for item in payload["lenses"])
        if len({item.id for item in definitions}) != len(definitions):
            raise ValueError("Lens identities must be unique.")
        return definitions
    except (OSError, ValueError, YamlLoadError) as exc:
        raise LensError("invalid-lens-policy", f"Cannot load lens policy: {exc}") from exc
