"""Resolve corpus instance addresses in a captured system context."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import PurePosixPath
import re

from ..semantic_areas.names import SLUG
from ..source_layouts import classify_path
from ..repository_files import ToolingConfigurationError


@dataclass(frozen=True)
class ReferenceTarget:
    kind: str
    perspective: str | None = None
    repository: str | None = None
    path: str | None = None
    fragment: str | None = None
    node_kind: str | None = None


class StructureError(ValueError):
    def __init__(
        self,
        code: str,
        message: str,
        *,
        row: int | None = None,
        column: str | None = None,
        item: int | None = None,
        location: dict | None = None,
        pointer: str = "",
    ):
        super().__init__(message)
        self.code = code
        self.row = row
        self.column = column
        self.item = item
        self.location = location
        self.pointer = pointer
        self.errors = (self,)


def raise_errors(errors):
    """Raise independent faults together while preserving the first-error interface."""
    failures = tuple(fault for error in errors for fault in error.errors)
    if not failures:
        return
    if len(failures) == 1:
        raise failures[0]
    first = failures[0]
    aggregate = StructureError(
        first.code, str(first), row=first.row, column=first.column,
        item=first.item, location=first.location, pointer=first.pointer,
    )
    aggregate.errors = failures
    raise aggregate


@dataclass(frozen=True)
class SystemContext:
    repository: str
    root: str
    namespace: str
    # Includes selected context records and declared Facet/Aspect addresses.
    targets: dict[str, ReferenceTarget]
    # Directly selected Perspective dependencies that passed context validation.
    dependencies: dict[str, frozenset[str]] = field(default_factory=dict)

    layout: dict | None = field(default=None, compare=False)

    def facet_address(self, path: str) -> tuple[str, str, str]:
        if not self.layout:
            raise ToolingConfigurationError("SystemContext requires an explicitly supplied Corpus Layout.")
        try:
            relative = PurePosixPath(path).relative_to(self.root).as_posix()
        except ValueError as exc:
            raise StructureError(
                "corpus.facet-path-invalid",
                "Facet file is outside its selected system root.",
            ) from exc
        entry = classify_path(self.layout, relative)
        if entry is None or entry.get("entity") != "facet" or any(part in {"", ".", ".."} for part in relative.split("/")):
            raise StructureError("corpus.facet-path-invalid", "The Facet path does not belong to the selected Corpus Layout.")
        captures = entry["captures"]
        area, kind, subject = (captures[key] for key in ("perspective", "facet_kind", "subject"))
        address = f"{kind}/{subject}"
        perspective = f"{self.namespace}:{area}"
        return f"{perspective}:{address}", f"{area}:{kind}", perspective

    def resolve(self, href: str, *, source: str, target_kind: str | tuple[str, ...] | None = None) -> str:
        facet, _, perspective = self.facet_address(source)
        if href.startswith("#"):
            fragment = href[1:]
            if not re.fullmatch(SLUG, fragment):
                raise StructureError(
                    "corpus.reference-invalid", "Use a canonical Aspect-kind fragment."
                )
            identity = f"{facet}:{fragment}"
        elif href.startswith("corpus:/"):
            path, separator, fragment = href[len("corpus:/") :].partition("#")
            if any(part in {"", ".", ".."} for part in path.split("/")) or (
                separator and not re.fullmatch(SLUG, fragment)
            ):
                raise StructureError(
                    "corpus.reference-invalid",
                    "A corpus:/ reference requires a canonical Facet path and optional Aspect-kind fragment.",
                )
            try:
                identity, _, _ = self.facet_address(str(PurePosixPath(self.root) / path))
            except StructureError as exc:
                raise StructureError(
                    "corpus.reference-invalid",
                    "A corpus:/ reference must name a Facet path admitted by the selected Corpus Layout "
                    "and an optional canonical Aspect-kind fragment.",
                ) from exc
            if separator:
                identity += f":{fragment}"
        elif href.startswith("corpus:"):
            identity = href[len("corpus:") :]
        else:
            raise StructureError(
                "corpus.reference-invalid",
                "Use #<aspect-kind>, corpus:/<facet-path>, or corpus:<qualified-identity> for a typed reference.",
            )
        target = self.targets.get(identity)
        if target is None:
            raise StructureError(
                "corpus.reference-unresolved",
                f"Reference target {identity!r} is not in the selected corpus.",
            )
        if (
            href.startswith("#") or (href.startswith("corpus:/") and separator)
        ) and target.node_kind != "aspect":
            raise StructureError(
                "corpus.reference-kind-invalid",
                f"Fragment {href} must identify an Aspect of the current Facet; {identity} has node kind {target.node_kind or target.kind}.",
            )
        if href.startswith("corpus:/") and (
            target.repository != self.repository
            or target.path != str(PurePosixPath(self.root) / path)
        ):
            raise StructureError(
                "corpus.reference-unresolved",
                "The corpus:/ target is absent from this selected repository root; use its qualified identity to reference another root.",
            )
        if (
            target.perspective
            and target.perspective != perspective
            and target.perspective
            not in self.dependencies.get(perspective, frozenset())
        ):
            raise StructureError(
                "corpus.reference-dependency-invalid",
                f"Perspective {perspective} has no declared dependency on {target.perspective}.",
            )
        actual_kind = target.kind
        if target.node_kind not in {None, "facet", "aspect"}:
            actual_kind = target.node_kind
        permitted = (target_kind,) if isinstance(target_kind, str) else target_kind
        matches = permitted is None or any(
            target.node_kind == "aspect" if kind == "aspect" else kind == actual_kind
            for kind in permitted
        )
        if not matches:
            expected = permitted[0] if len(permitted) == 1 else "one of " + ", ".join(permitted)
            raise StructureError(
                "corpus.reference-kind-invalid",
                f"Reference requires {expected}; {identity} has kind {actual_kind}.",
            )
        return identity
