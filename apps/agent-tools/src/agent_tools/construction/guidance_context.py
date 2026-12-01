"""Bind guidance to a package and area selection before authoring setup.

Only reading selectors are interpreted here. The shared model lifecycle
owns source, candidate and write checks for modeling operations.
"""

from dataclasses import dataclass
from pathlib import Path

from continuous_assurance.repository_sources.modelers import ResolvedModeler

from ..errors import ToolError
from ..modeler import invocation_modeler
from ..paths import physical_member, directory, selected_file
from .context import (TOOLING, group_areas, read_yaml,
                      resolve_construction_basis)


@dataclass(frozen=True)
class GuidanceContext:
    values: dict
    group: str | None
    area_root: Path
    modeler: ResolvedModeler | None
    areas: tuple[str, ...]
    area_versions: tuple[tuple[str, str], ...] = ()

    @classmethod
    def from_package(cls, root: Path, *, group: str, mode=None):
        """Select preparation guidance without an input file or corpus."""
        values = {"modeler_root": str(root), "perspective_group": group}
        if mode is not None:
            values["construction_mode"] = mode
        return cls.from_values(values)

    @classmethod
    def load(cls, path: Path):
        return cls.from_values(read_yaml(selected_file(path)))

    @classmethod
    def from_values(cls, values):
        """Use construction group inputs or reconciliation Perspective inputs."""
        if not isinstance(values, dict):
            raise ToolError("invalid-input", "Guidance input must be a mapping")
        corpus = None
        if "corpus" in values:
            raw = values["corpus"].get("root") if isinstance(values["corpus"], dict) else None
            if not isinstance(raw, str) or not Path(raw).is_absolute():
                raise ToolError("invalid-input", "corpus.root must be an absolute path")
            path = Path(raw)
            if ".." in path.parts:
                raise ToolError("outside-root", raw)
            # Check existing ancestors without requiring or creating the future root.
            ancestor = path
            while not ancestor.exists() and not ancestor.is_symlink():
                ancestor = ancestor.parent
            path = physical_member(directory(ancestor), path)
            if path.exists():
                corpus = directory(path)
        modeler = invocation_modeler(values, corpus, tooling_root=TOOLING)
        if modeler is None:
            raise ToolError("invalid-input", "Guidance requires an explicitly selected modeler package")
        if modeler.reference["id"] != "compact":
            raise ToolError("invalid-input", "Detailed modeling guidance is unavailable; select the compact modeler")
        area_root = modeler.area_root
        group = values.get("perspective_group")
        versions = ()
        if "perspective_group" in values:
            modeler_id = modeler.reference["id"]
            areas = group_areas(group, modeler_id, area_root)
            mode = resolve_construction_basis(values, group=group, modeler_id=modeler_id)
            values = {**values, "construction_mode": mode}
        else:
            if corpus is None:
                raise ToolError("invalid-input", "Supply a perspective_group or an existing reconciliation corpus")
            versions = _reconciliation_bindings(values, corpus)
            areas = tuple(area for area, _ in versions)
        return cls(values, group, area_root, modeler, areas, versions)


def _reconciliation_bindings(values, corpus):
    """Retain each selected Perspective's governing area identity and release."""
    context = read_yaml(physical_member(corpus, "model/corpus-context.yaml"))
    entries = context.get("perspective") if isinstance(context, dict) else None
    if not isinstance(entries, list) or not entries:
        raise ToolError("invalid-input", "Reconciliation guidance requires declared Perspectives")
    perspectives = {}
    for entry in entries:
        if (not isinstance(entry, dict) or not isinstance(entry.get("id"), str)
                or not entry["id"] or not isinstance(entry.get("semantic_area"), str)
                or not entry["semantic_area"].startswith("area:")
                or not entry["semantic_area"][5:] or entry["id"] in perspectives):
            raise ToolError("invalid-input", "Perspectives need unique identities and Semantic Area references")
        perspectives[entry["id"]] = entry
    selected = values.get("perspectives", list(perspectives))
    if (not isinstance(selected, list) or not selected
            or any(not isinstance(name, str) or name not in perspectives for name in selected)
            or len(set(selected)) != len(selected)):
        raise ToolError("invalid-input", "Select distinct existing Perspective identities")
    versions = {}
    for name in selected:
        entry = perspectives[name]
        area = entry["semantic_area"].removeprefix("area:")
        version = entry.get("version")
        if not isinstance(version, str) or not version.strip():
            raise ToolError("invalid-input", f"{name}: missing governing area release version")
        if area in versions and versions[area] != version:
            raise ToolError("invalid-area-selection", f"Selected Perspectives require different releases of area:{area}")
        versions[area] = version
    return tuple(versions.items())
