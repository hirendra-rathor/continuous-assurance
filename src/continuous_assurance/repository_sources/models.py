"""Selections and captures of reusable area contracts and policy suites."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field

from ..diagnostics import diagnostic
from ..source_models import CapturedFile, FileSelection


def area_layout_conflict(versions):
    """Report a set-wide conflict without choosing a preferred area layout."""
    selected = sorted(set(versions))
    if len(selected) > 1:
        return diagnostic("corpus.area-selection-invalid",
            f"A combined load requires one Semantic Area Layout version. The selected versions are {', '.join(selected)}.")
    return None


@dataclass(frozen=True)
class ResolvedArea:
    """The selected manifest's identity, declared version, and captured path."""

    id: str
    version: str
    # Local origin and path relative to the supplied Semantic Area directory.
    manifest: FileSelection
    # Decoded from the captured manifest; model is the resolved member binding,
    # including any symlink resolution performed by the loader.
    definition: dict = field(default_factory=dict, compare=False, hash=False)
    model: FileSelection | None = None

    members: tuple[tuple[str, FileSelection], ...] = ()

    layout: dict = field(default_factory=dict, compare=False, hash=False)

    def __post_init__(self):
        object.__setattr__(self, "layout", deepcopy(self.layout))
        # Decoded content is payload, not identity, and must not alias the
        # loader's mutable manifest used for dependency checks.
        object.__setattr__(self, "definition", deepcopy(self.definition))

    def binding(self) -> dict:
        """Describe the release derived from this captured manifest."""
        return {
            "id": self.id, "version": self.version,
            "layout_version": self.definition["layout_version"],
            "manifest": self.manifest.binding(),
            "members": [source.binding() for source in sorted({s for _, s in self.members})],
        }


@dataclass(frozen=True)
class ResolvedPolicySuite:
    manifest: FileSelection
    definition: dict = field(compare=False, hash=False)
    members: tuple[tuple[str, FileSelection], ...] = ()

    def __post_init__(self):
        object.__setattr__(self, "definition", deepcopy(self.definition))


@dataclass(frozen=True)
class LoadedAreaSources:
    areas: tuple[ResolvedArea, ...]
    files: tuple[CapturedFile, ...]
    diagnostics: tuple[dict, ...]

    @property
    def documents(self) -> tuple[CapturedFile, ...]:
        return tuple(
            item
            for item in self.files
            if (item.source.path.endswith(".md") or item.roles & {"model", "profile", "templates"})
            and item.roles != {"symlink"}
        )

    @property
    def complete(self) -> bool:
        return not self.diagnostics
