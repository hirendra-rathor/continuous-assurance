"""Select a modeler's instructions and area context for bounded agent reads."""

from pathlib import Path

from continuous_assurance.contract_validation.schemas import validate_payload
from continuous_assurance.repository_files import InputError
from continuous_assurance.repository_sources.modelers import resolve_modeler
from continuous_assurance.repository_sources.areas import capture_areas
from continuous_assurance.source_layouts.versions import MODELER_REFERENCE_LAYOUTS
from continuous_assurance.source_capture import SourceCapture
from continuous_assurance.yaml_loader import YamlLoadError

from .errors import ToolError
from .paths import physical_member, load_yaml


def _resolve(root, tooling_root, reference=None):
    try:
        return resolve_modeler(root, tooling_root=tooling_root, reference=reference)
    except InputError as exc:
        raise ToolError(exc.code, str(exc)) from exc


def invocation_modeler(values, corpus, *, tooling_root):
    """Use the authored context reference, checking any prepared input reference.

    Before a corpus context exists, an explicit input reference or package path
    can select authoring instructions; guidance passes no corpus before layout
    preparation. An existing context must declare the current layout and modeler.
    """
    reference = values.get("modeler")
    supplied = "modeler" in values or "modeler_root" in values
    path = physical_member(corpus, "model/corpus-context.yaml") if corpus is not None else None
    if path is not None and path.exists():
        try:
            context = load_yaml(path)
        except (OSError, YamlLoadError) as exc:
            raise ToolError("invalid-input", f"Cannot read model context: {exc}") from exc
        if not isinstance(context, dict):
            raise ToolError("invalid-input", "The model context must be a mapping")
        if context.get("layout_version") not in MODELER_REFERENCE_LAYOUTS:
            raise ToolError("invalid-input", "Use Corpus Layout " + ", ".join(MODELER_REFERENCE_LAYOUTS))
        captured = context.get("modeler")
        if captured is None:
            raise ToolError("invalid-input", "The model context requires a modeler reference")
        if reference is not None and reference != captured:
            raise ToolError("corpus.modeler-mismatch", "Input and corpus modeler references differ")
        reference = captured
    if reference is None and not supplied:
        return None
    if reference is not None or "modeler" in values:
        if validate_payload(tooling_root, "modeler", reference, definition="packageReference"):
            raise ToolError("invalid-input", "modeler requires a supported identity and positive integer revision")
    raw = values.get("modeler_root")
    if "modeler_root" in values and (not isinstance(raw, str) or not Path(raw).is_absolute()):
        raise ToolError("invalid-input", "modeler_root must be an absolute package directory")
    root = Path(raw) if raw is not None else tooling_root / "modelers" / reference["id"]
    return _resolve(root, tooling_root, reference)


def inspect_package(root, *, tooling_root):
    """Resolve the modeler and check its entry points and complete area supply."""
    modeler = _resolve(root, tooling_root)
    capture = SourceCapture({})
    areas, diagnostics = capture_areas(modeler.area_root, tooling_root=tooling_root, capture=capture)
    diagnostics = [*diagnostics, *capture.diagnostics]
    if diagnostics:
        raise ToolError("invalid-modeler-context", "; ".join(item["message"] for item in diagnostics))
    paths = ["modeler.yaml", "main.md", "AGENTS.md",
             *("semantic-areas/" + area.manifest.path for area in areas)]
    for name in paths:
        path = physical_member(modeler.root, name)
        if not path.is_file():
            raise ToolError("not-regular-file", str(path))
    return modeler
