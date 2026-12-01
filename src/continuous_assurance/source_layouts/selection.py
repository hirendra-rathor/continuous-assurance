"""Select a supported layout from captured corpus context or an area manifest.

Selection fails before member inspection when metadata or its declared version
is unusable. This module does not discover source roots, migrate files, or
convert source contents. Source loaders retain ownership of captured bytes.
"""

from pathlib import Path

from continuous_assurance.contract_validation.schemas import validate_payload
from continuous_assurance.source_models import CapturedFile
from continuous_assurance.contract_validation.schema_uris import schema_id
from continuous_assurance.yaml_loader import YamlLoadError

from .definitions import load_layout
from .metadata import CONTEXT_SCHEMA, read_metadata


_FAMILIES = {
    CONTEXT_SCHEMA: ("corpus-context", "corpus-layout"),
    schema_id("semantic-area"): ("semantic-area", "semantic-area-layout"),
}

# The unreleased product accepts only the current representation of each family.
_LAYOUT_FILES = {
    "corpus-layout": "corpus-layout-release-resources.yaml",
    "semantic-area-layout": "semantic-area-layout-labels.yaml",
}


def layout_path(repository: Path, family: str) -> Path:
    return repository / "contracts/continuous-assurance" / _LAYOUT_FILES[family]


class LayoutSelectionError(ValueError):
    """Rejected entrypoint metadata, with a stable code and captured identity."""

    def __init__(self, code: str, entrypoint: CapturedFile, detail: str):
        super().__init__(detail)
        self.code = code
        self.source = entrypoint.source
        self.entrypoint = entrypoint


def select_layout(repository: Path, entrypoint: CapturedFile) -> dict:
    """Read layout_version from captured metadata and select its layout family.

    The caller locates and captures the entrypoint independently of the layout.
    Missing versions have no default. Support is equality with an explicitly
    distributed definition, regardless of major version or apparent file shape.
    Invalid installed definitions raise LayoutDefinitionError separately from
    input selection failures. Repository schema configuration errors propagate.
    """
    try:
        metadata = read_metadata(entrypoint.content)
    except (YamlLoadError, RecursionError) as exc:
        raise LayoutSelectionError("layout.metadata-invalid", entrypoint, str(exc)[:512]) from exc
    if not isinstance(metadata, dict) or not isinstance(metadata.get("schema"), str):
        raise LayoutSelectionError(
            "layout.metadata-invalid", entrypoint, "The entrypoint must declare its schema."
        )
    if metadata["schema"] not in _FAMILIES:
        raise LayoutSelectionError(
            "layout.metadata-invalid", entrypoint, "Expected a corpus context or Semantic Area manifest."
        )
    if "layout_version" not in metadata:
        raise LayoutSelectionError(
            "layout.version-missing", entrypoint, "Declare layout_version in the entrypoint."
        )
    schema, family = _FAMILIES[metadata["schema"]]
    errors = validate_payload(repository, "corpus-common", metadata["layout_version"], definition="version")
    if errors:
        raise LayoutSelectionError("layout.metadata-invalid", entrypoint, str(errors))
    layout = load_layout(repository, layout_path(repository, family))
    if metadata["layout_version"] != layout["version"]:
        supported = layout["version"]
        raise LayoutSelectionError(
            "layout.version-unsupported", entrypoint,
            f"{family} {metadata['layout_version']} is unsupported by this reader; "
            f"supported versions: {supported}.",
        )
    errors = validate_payload(repository, schema, metadata)
    if errors:
        raise LayoutSelectionError("layout.metadata-invalid", entrypoint, str(errors))
    return layout
