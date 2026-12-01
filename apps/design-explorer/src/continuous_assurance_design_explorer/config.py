"""Resolve the modeler definitions and explanation resources used by Design Explorer."""

from dataclasses import dataclass, field
from pathlib import Path
from threading import Lock

from continuous_assurance.semantic_areas import SemanticAreaCatalog
from continuous_assurance.repository_sources.modelers import resolve_modeler
from continuous_assurance.repository_files import InputError
from .resources import STATIC_ROOT as STATIC_ROOT
from .navigation import semantic_area_order
from .features.semantic_areas.config import AreaSource

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 0


class DesignExplorerConfigError(ValueError):
    """The selected definition package cannot be used."""


@dataclass(frozen=True, slots=True)
class DesignExplorerConfig:
    """Immutable definition supply, independent of model qualification."""

    repo_root: Path
    area_root: Path
    modeler: dict
    semantic_sources: tuple[AreaSource, ...]
    content_roots: tuple[Path, ...] = ()
    _definition_catalog: SemanticAreaCatalog | None = field(default=None, init=False, compare=False, repr=False)
    _catalog_lock: object = field(default_factory=Lock, init=False, compare=False, repr=False)
    _explanation_graphs: object | None = field(default=None, init=False, compare=False, repr=False)

    @property
    def semantic_area_root(self):
        return self.area_root

    @property
    def explanation_graphs(self):
        from .features.semantic_areas.explanation_graphs import ExplanationGraphs
        if self._explanation_graphs is None:
            object.__setattr__(self, "_explanation_graphs", ExplanationGraphs(self))
        return self._explanation_graphs

    @property
    def definition_catalog(self):
        if self._definition_catalog is not None:
            return self._definition_catalog
        with self._catalog_lock:
            if self._definition_catalog is None:
                catalog = SemanticAreaCatalog.load(self.area_root, tooling_root=self.repo_root)
                object.__setattr__(self, "_definition_catalog", catalog)
            return self._definition_catalog

    @classmethod
    def load(cls, repo_root, *, modeler_root=None):
        root = Path(repo_root).resolve()
        try:
            package = resolve_modeler(modeler_root or root / "modelers/compact", tooling_root=root)
        except InputError as exc:
            raise DesignExplorerConfigError(str(exc)) from exc
        # This shipped list orders navigation only; manifests own all members.
        sources = tuple(AreaSource(identity, identity.removeprefix("area:").replace("-", " ").title())
                        for identity in semantic_area_order())
        return cls(root, package.area_root, package.reference, sources, (package.root,))
