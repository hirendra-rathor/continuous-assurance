"""Resolve captured reusable definitions for exploration and governing-release reads.

The service interprets shared Markdown facts and bound profiles. It neither
loads corpus instances nor assigns corpus revision provenance to local assets.
"""

from __future__ import annotations

from collections.abc import Iterable
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path

from continuous_assurance.contract_validation.schema_uris import schema_id

from ..diagnostics import diagnostic, ordered_diagnostics
from ..repository_files import AREA_REPOSITORY
from ..repository_sources import (
    LoadedAreaSources,
    ResolvedArea,
    load_areas,
)
from ..source_markdown import parse_document
from ..source_markdown.parser import parse_error_location
from ..source_models import CapturedFile
from .models import ModelDefinition
from .resolution import CapturedDefinitions

SCHEMA = schema_id("semantic-area-definitions")


@dataclass(frozen=True)
class SemanticAreaDefinition:
    area: ResolvedArea
    model: ModelDefinition
    value_sets: tuple[dict, ...]
    document: dict
    profile: dict
    explanation: dict

    def to_dict(self) -> dict:
        from .serialization import area_definition

        return area_definition(self)


class SemanticAreaCatalog:
    """One captured definition view; resolving it performs no further file reads."""

    def __init__(
        self,
        sources: LoadedAreaSources,
        definitions: Iterable[SemanticAreaDefinition],
        diagnostics: Iterable[dict],
    ):
        self.sources = sources
        self.definitions = tuple(definitions)
        self.diagnostics = tuple(ordered_diagnostics(diagnostics))

    @classmethod
    def load(
        cls, area_root: Path, *, tooling_root: Path
    ) -> SemanticAreaCatalog:
        sources = load_areas(area_root, tooling_root=tooling_root)
        return cls.from_captured(
            sources.areas,
            sources.files,
            tooling_root=tooling_root,
            diagnostics=sources.diagnostics,
        )

    @classmethod
    def from_captured(
        cls,
        areas: Iterable[ResolvedArea],
        files: Iterable[CapturedFile],
        *,
        tooling_root: Path,
        diagnostics: Iterable[dict] = (),
    ) -> SemanticAreaCatalog:
        # A standalone caller can supply captured files without importing a
        # corpus type or rereading the current tooling tree. Corpus bytes never
        # enter a reusable definition exchange or receive local-file provenance.
        sources = deepcopy(
            LoadedAreaSources(
                tuple(areas),
                tuple(
                    item
                    for item in files
                    if item.source.repository == AREA_REPOSITORY
                ),
                tuple(diagnostics),
            )
        )
        documents = {}
        errors = list(sources.diagnostics)
        for captured in sources.documents:
            try:
                documents[(captured.source.repository, captured.source.path)] = (
                    parse_document(captured)
                )
            except (UnicodeDecodeError, ValueError, RecursionError) as exc:
                errors.append(
                    diagnostic(
                        "corpus.markdown-unusable",
                        f"Cannot parse {captured.source.path}: {str(exc)[:512]}",
                        location=parse_error_location(captured.source, exc),
                    )
                )
        return cls.from_prepared(
            sources, CapturedDefinitions(sources.areas, documents, tooling_root=tooling_root),
            diagnostics=errors,
        )

    @classmethod
    def from_prepared(cls, sources, prepared, *, diagnostics=()):
        """Retain resolved definitions without parsing or binding them again."""
        documents, definitions = prepared.documents, []
        errors = list(diagnostics)
        for area in sources.areas:
            document = (
                documents.get((area.model.repository, area.model.path))
                if area.model
                else None
            )
            if document is None:
                errors.append(
                    diagnostic(
                        "corpus.model-definition-invalid",
                        f"The model for {area.id} is unavailable.",
                        subject=area.id,
                    )
                )
                continue
            explanation, _ = prepared.explanation(area.id, document)
            model, values, faults = prepared.resolve(area.id, document)
            errors.extend({**fault, "subject": area.id} for fault in faults)
            if model is None:
                continue
            profile_source = dict(area.members)[area.definition["profile"]["path"]]
            profile = documents[(profile_source.repository, profile_source.path)]
            definitions.append(
                SemanticAreaDefinition(
                    area,
                    model,
                    tuple(values),
                    document,
                    profile,
                    explanation,
                )
            )
        by_id = {definition.area.id: definition for definition in definitions}
        for definition in definitions:
            dependencies = {
                d["target"] for d in definition.area.definition["dependencies"]
            }
            for predicate in definition.model.predicates.values():
                for endpoint in (*predicate.source_kinds, *predicate.target_kinds):
                    owner = "area:" + endpoint.split(":", 1)[0]
                    if owner == definition.area.id:
                        continue
                    target = by_id.get(owner)
                    if owner in dependencies and target is None:
                        # The unavailable prerequisite is diagnosed below.
                        continue
                    known = target is not None and (
                        endpoint in target.model.facets
                        or any(
                            endpoint == f"{facet}:{name}"
                            for facet, aspects in target.model.facets.items()
                            for name in aspects
                        )
                    )
                    if not known:
                        errors.append(
                            diagnostic(
                                "corpus.model-definition-invalid",
                                f"Predicate endpoint {endpoint} must name a kind in a declared dependency.",
                                subject=definition.area.id,
                                location=predicate.location,
                            )
                        )
        # A failed contract also blocks definitions that depend on it. Keep
        # independently usable areas available in the same catalog.
        blocked = {
            area.id
            for area in sources.areas
            if any(_belongs_to(error, area.id, sources.areas) for error in errors)
        }
        blocked.update(
            area.id
            for area in sources.areas
            if not any(d.area.id == area.id for d in definitions)
        )
        while True:
            additions = {
                area.id
                for area in sources.areas
                if area.id not in blocked
                and any(
                    dependency["target"] in blocked
                    for dependency in area.definition["dependencies"]
                )
            }
            if not additions:
                break
            for identity in sorted(additions):
                errors.append(
                    diagnostic(
                        "corpus.area-selection-invalid",
                        f"A required definition for {identity} is unavailable.",
                        subject=identity,
                    )
                )
            blocked.update(additions)
        return cls(
            sources, [d for d in definitions if d.area.id not in blocked], errors
        )

    def resolve(
        self, area_id: str, *, version: str | None = None
    ) -> tuple[SemanticAreaDefinition | None, list[dict]]:
        """Return the requested governing release or located diagnostics, never a fallback."""
        definition, errors = self._resolve(area_id, version=version)
        return deepcopy(definition), errors

    def definition_data(self, area_id: str, *, version: str | None = None):
        """Serialize one definition with isolated mutable leaves, without copying its model."""
        definition, errors = self._resolve(area_id, version=version)
        return definition.to_dict() if definition else None, errors

    def describe(self, area_id: str) -> dict:
        """Project navigation metadata without serializing fields or source documents."""
        definition, errors = self._resolve(area_id)
        captured = next((area for area in self.sources.areas if area.id == area_id), None)
        return {
            "id": area_id,
            "available": definition is not None,
            "diagnostics": errors,
            "label": definition.explanation["label"] if definition else None,
            "version": definition.area.version if definition else None,
            "description": definition.explanation["purpose"] if definition else None,
            "manifest": captured.manifest.binding() if captured else None,
            "source": definition.area.model.path if definition else None,
        }

    def _resolve(self, area_id: str, *, version: str | None = None):
        definition = next((d for d in self.definitions if d.area.id == area_id), None)
        if definition is not None and (
            version is None or definition.area.version == version
        ):
            return definition, []
        available = next(
            (area for area in self.sources.areas if area.id == area_id), None
        )
        if available and version is not None and version != available.version:
            return None, [
                diagnostic(
                    "corpus.area-selection-invalid",
                    f"{area_id} requires release {version}; the captured release is {available.version}.",
                    subject=area_id,
                )
            ]
        faults = [d for d in self.diagnostics if _belongs_to(d, area_id, self.sources.areas)]
        return None, deepcopy(
            faults
            or [
                diagnostic(
                    "corpus.area-selection-invalid",
                    f"No usable captured definition is available for {area_id}.",
                    subject=area_id,
                )
            ]
        )

    def to_dict(
        self, *, area_id: str | None = None, version: str | None = None
    ) -> dict:
        definitions, errors = self.definitions, list(self.diagnostics)
        if version is not None and area_id is None:
            definitions = []
            errors.append(
                diagnostic(
                    "corpus.area-selection-invalid",
                    "A governing version requires a Semantic Area identity.",
                )
            )
        elif area_id is not None:
            definition, selection_errors = self._resolve(area_id, version=version)
            errors = ordered_diagnostics([*errors, *selection_errors])
            definitions = [definition] if definition else []
        return {
            "schema": SCHEMA,
            "inputs": {
                "repositories": [{"id": AREA_REPOSITORY, "source": "local-files"}],
                "files": [item.source.binding() for item in self.sources.files],
                "areas": [area.binding() for area in self.sources.areas],
                "registries": [
                    area.model.binding() for area in self.sources.areas if area.model
                ],
                "systems": [],
            },
            "complete": not errors,
            "definitions": [d.to_dict() for d in definitions],
            "diagnostics": deepcopy(errors),
        }


def _belongs_to(error, area_id, areas):
    if error.get("subject") == area_id:
        return True
    for area in areas:
        binding = area.binding() if isinstance(area, ResolvedArea) else area
        if binding["id"] != area_id:
            continue
        origin, location = binding["manifest"], error.get("location", {})
        if (location.get("repository") == origin["repository"]
                and location.get("path", "").startswith(origin["path"].rsplit("/", 1)[0] + "/")):
            return True
    return False


def resolve_definition(payload, area_id, *, version):
    """Select a governing definition from an already captured definition exchange."""
    definition = next((d for d in payload["definitions"] if d["id"] == area_id), None)
    if definition is not None and definition["version"] == version:
        return deepcopy(definition), []
    available = next((a for a in payload["inputs"]["areas"] if a["id"] == area_id), None)
    if available is not None and available["version"] != version:
        return None, [diagnostic(
            "corpus.area-selection-invalid",
            f"{area_id} requires release {version}; the captured release is {available['version']}.",
            subject=area_id,
        )]
    errors = [d for d in payload["diagnostics"] if _belongs_to(d, area_id, payload["inputs"]["areas"])]
    return None, deepcopy(errors or [diagnostic(
        "corpus.area-selection-invalid", f"No usable captured definition is available for {area_id}.",
        subject=area_id,
    )])
