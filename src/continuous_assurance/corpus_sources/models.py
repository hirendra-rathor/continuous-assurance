"""Requests and captured bytes shared with the Markdown front end."""

from __future__ import annotations

from dataclasses import dataclass, field
from copy import deepcopy
from pathlib import Path

from ..repository_files import TOOLING_REPOSITORY
from ..source_models import CapturedFile, FileSelection
from ..repository_sources.models import ResolvedArea, ResolvedPolicySuite
from .git import CheckoutGuard


@dataclass(frozen=True)
class RepositorySelection:
    id: str
    root: Path
    revision: str = "HEAD"
    # None discovers tracked Markdown under selected systems (the checkout when
    # no systems are requested); () selects no corpus documents.
    files: tuple[str, ...] | None = None


@dataclass(frozen=True)
class FilesystemRepositorySelection:
    """Select current corpus files; no Git metadata or revision is required."""

    id: str
    root: Path
    # Discovery has the same system boundary as committed selections.
    files: tuple[str, ...] | None = None


@dataclass(frozen=True)
class SourceSelection:
    repositories: tuple[RepositorySelection | FilesystemRepositorySelection, ...]
    # One complete local set; None requests no reusable area inputs.
    area_root: Path | None = None
    registries: tuple[FileSelection, ...] = ()
    systems: tuple[FileSelection, ...] = ()
    # Integrity callers request the shared suite before parsing fixes inputs.
    include_integrity_policies: bool = False
    # Retain non-semantic content in the same capture for downstream readers.
    supporting: tuple[FileSelection, ...] = ()
    # Otherwise resolve the context under tooling/modelers/<id>.
    modeler_root: Path | None = None
    # Graph readers can use the same area releases from another package revision.
    # Authoring and validation keep the recorded package selection by default.
    require_modeler_revision: bool = True


@dataclass(frozen=True)
class LoadedSources:
    repositories: tuple[tuple[str, str], ...]
    files: tuple[CapturedFile, ...]
    areas: tuple[ResolvedArea, ...]
    registries: tuple[FileSelection, ...]
    diagnostics: tuple[dict, ...]
    # Preserve requested-to-resolved registry paths for consumers that request
    # a governing document at its standard path, including through a symlink.
    registry_bindings: tuple[tuple[FileSelection, FileSelection], ...] = ()
    systems: tuple[FileSelection, ...] = ()

    policy_suite: ResolvedPolicySuite | None = None
    # Committed inputs retain the existing (identity, revision) pairs above.
    local_repositories: tuple[str, ...] = ()

    # Definitions selected from each captured context, keyed by its source.
    layouts: tuple[tuple[FileSelection, dict], ...] = ()
    # Markdown members selected by content rules may use another file extension.
    markdown_sources: frozenset[FileSelection] = frozenset()
    contexts: tuple[dict, ...] = ()
    modeler: dict | None = None
    # In-process build boundary only; guards are not serialized as provenance.
    checkout_guards: tuple[CheckoutGuard, ...] = field(default=(), repr=False, compare=False)

    def verify_unchanged(self) -> None:
        """Reject observed checkout changes before accepting the operation."""
        for guard in self.checkout_guards:
            guard.verify_unchanged()

    @property
    def complete(self) -> bool:
        return not self.diagnostics

    @property
    def inputs(self) -> dict:
        return {
            **({"modeler": deepcopy(self.modeler)} if self.modeler is not None else {}),
            "contexts": deepcopy(list(self.contexts)),
            "repositories": sorted(
                [
                    {"id": TOOLING_REPOSITORY, "source": "local-files"},
                    *[
                        {"id": identity, "revision": revision}
                        for identity, revision in self.repositories
                    ],
                    *[
                        {"id": identity, "source": "local-files"}
                        for identity in self.local_repositories
                    ],
                ],
                key=lambda item: item["id"],
            ),
            "files": [item.source.binding() for item in self.files],
            "areas": [area.binding() for area in self.areas],
            "registries": [source.binding() for source in self.registries],
            "systems": [source.binding() for source in self.systems],
        }

    @property
    def documents(self) -> tuple[CapturedFile, ...]:
        return tuple(
            item
            for item in self.files
            if (item.source.path.endswith(".md") or item.source in self.markdown_sources
                or item.roles & {"model", "profile", "templates"}) and item.roles != {"symlink"}
        )

    @property
    def corpus_files(self) -> tuple[FileSelection, ...]:
        return tuple(item.source for item in self.files if "corpus" in item.roles)
