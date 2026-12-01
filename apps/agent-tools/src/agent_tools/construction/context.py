"""Select construction guidance and validate retained report envelopes."""

from functools import lru_cache
from pathlib import Path

from continuous_assurance.contract_validation.schemas import schema_validator_uri
from continuous_assurance.runtime_resources import runtime_root
from continuous_assurance.model_lifecycle.workspace import GROUPS, GROUP_AREAS
from continuous_assurance.contract_validation.schema_uris import schema_id
from continuous_assurance.yaml_loader import (
    load_yaml_bytes, load_trusted_yaml_bytes, YamlLoadError,
)
from continuous_assurance.repository_files import LocalFiles, InputError

from ..errors import ToolError
from ..paths import physical_member, read_bytes


TOOLING = runtime_root()


def resolve_construction_basis(values: dict, *, group: str, modeler_id: str | None) -> str:
    """Validate the active compact construction guidance mode."""
    if group not in (*GROUPS, "compact"):
        raise ToolError("invalid-input", "unsupported perspective group")
    if group == "compact" and modeler_id != "compact":
        raise ToolError("invalid-input", "compact group requires the selected compact modeler package")
    if modeler_id == "compact":
        if values.get("construction_mode", "bounded-survey") != "bounded-survey":
            raise ToolError("invalid-input", "compact construction_mode must be bounded-survey")
        return "bounded-survey"
    raise ToolError("invalid-input", "Construction requires the available compact modeler package; detailed modeling is unavailable")


def read_yaml(path: Path, *, trusted_resource: bool = False, reader=None):
    try:
        if reader is not None:
            _, content, _ = reader.read(path.relative_to(reader.root).as_posix())
        else:
            content = read_bytes(path)
        return (load_trusted_yaml_bytes if trusted_resource else load_yaml_bytes)(content)
    except InputError as exc:
        code = exc.code if exc.code == "corpus.input-limit-exceeded" else "invalid-yaml"
        raise ToolError(code, str(exc)) from exc
    except (YamlLoadError, OSError) as exc:
        raise ToolError("invalid-yaml", f"{path}: {exc}") from exc


def area_manifests(root: Path, *, budget=None) -> dict[str, tuple[Path, dict]]:
    """Read unambiguous manifest facts; corpus validation owns conformance checks.

    Discovery follows the area-set contract: immediate nonhidden directories
    are packages, and their manifest IDs, not directory names, identify areas.
    Fail before returning facts when a package cannot supply its identity/basis.
    """
    manifests = {}
    reader = LocalFiles("repo:semantic-areas", root, budget=budget)
    try:
        names = reader.directory_entries(".")
    except InputError as exc:
        raise ToolError(exc.code, str(exc)) from exc
    for name in names:
        package = root / name
        if package.name.startswith(".") or not package.is_dir():
            continue
        path = physical_member(root, package / "manifest.yaml")
        value = read_yaml(path, reader=reader)
        if not isinstance(value, dict) or any(
            not isinstance(value.get(key), str) or not value[key].strip()
            for key in ("id", "version", "layout_version")
        ):
            raise ToolError("invalid-area-selection", f"{path}: expected id, version, and layout_version strings")
        if value["id"] in manifests:
            raise ToolError("invalid-area-selection", f"Multiple manifests for {value['id']}")
        manifests[value["id"]] = (path, value)
    if not manifests:
        raise ToolError("invalid-area-selection", f"No Semantic Area manifests in {root}")
    return manifests


def group_areas(group: str, modeler_id: str, area_root: Path) -> tuple[str, ...]:
    """Select group members without requiring a prepared corpus or records."""
    if group == "compact":
        if modeler_id != "compact":
            raise ToolError("invalid-input", "compact group requires the selected compact modeler package")
        return tuple(identity.removeprefix("area:") for identity in area_manifests(area_root))
    if group not in GROUPS:
        raise ToolError("invalid-input", "unsupported perspective group")
    return GROUP_AREAS[group]


@lru_cache
def validator(name: str, contract: str = "construction"):
    uri = schema_id(contract, package="agent-tools")
    return schema_validator_uri(TOOLING, f"{uri}#/$defs/{name}")


def schema_errors(value: object, name: str, contract: str = "construction") -> list[dict]:
    return [{"code": "invalid-" + name, "location": "/".join(map(str, e.absolute_path)),
             "detail": e.message} for e in sorted(validator(name, contract).iter_errors(value), key=lambda e: str(e.path))]


def require_schema(value: object, name: str, contract: str = "construction"):
    errors = schema_errors(value, name, contract)
    if errors:
        raise ToolError(errors[0]["code"], f"{errors[0]['location']}: {errors[0]['detail']}")
