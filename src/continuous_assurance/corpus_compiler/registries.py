"""Project universal and area registries without interpreting model prose."""

from __future__ import annotations

from pathlib import Path

from ..source_models import FileSelection
from ..corpus_sources import LoadedSources
from ..diagnostics import diagnostic
from ..repository_files import TOOLING_REPOSITORY, UNIVERSAL_REGISTRY_PATH
from ..semantic_areas.model_definitions import model_registry_records
from ..semantic_areas.resolution import resolve_model_definition
from ..semantic_areas.registry_context import definition_context_location
from .registry_tables import RegistryTables

UNIVERSAL_REGISTRY = FileSelection(
    TOOLING_REPOSITORY,
    UNIVERSAL_REGISTRY_PATH,
)


def universal_registry(
    document: dict, tooling_root: Path
) -> tuple[list[dict], list[dict]]:
    reader = RegistryTables(document, tooling_root)
    records = []
    for cells, row in reader.section_table(
        "Corpus Node Registry", ["Node kind", "Architectural meaning"]
    ):
        identity = reader.identity(cells[0], row)
        if identity is not None:
            if ":" in identity:
                reader.reject("Universal node kinds must be unqualified.", row)
                continue
            records.append(
                {
                    "category": "node-kind",
                    "id": identity,
                    "description": cells[1],
                    "location": reader.location(row),
                }
            )
    kinds = {r["id"] for r in records}
    predicates: dict[str, dict] = {}
    for cells, row in reader.section_table(
        "Corpus Edge Registry", ["Subject", "Predicate", "Object", "Meaning"]
    ):
        source, predicate, target = [reader.identity(cell, row) for cell in cells[:3]]
        if None in (source, predicate, target):
            continue
        if source not in kinds or target not in kinds or ":" in predicate:
            reader.reject(
                "Universal predicate endpoints must name registered universal node kinds and the predicate must be unqualified.",
                row,
            )
            continue
        location = reader.location(row)
        record = predicates.setdefault(
            predicate,
            {
                "category": "predicate",
                "id": predicate,
                "location": location,
                "endpoint_pairs": [],
            },
        )
        if any(
            (p["source_kind"], p["target_kind"]) == (source, target)
            for p in record["endpoint_pairs"]
        ):
            reader.reject(
                f"Predicate {predicate} repeats the {source}-to-{target} endpoint pair.",
                row,
            )
            continue
        record["endpoint_pairs"].append(
            {"source_kind": source, "target_kind": target, "description": cells[3],
             "location": location}
        )
    for record in predicates.values():
        record["endpoint_pairs"].sort(
            key=lambda p: (p["source_kind"], p["target_kind"])
        )
    records.extend(predicates.values())
    return reader.unique(records), reader.errors


def area_registry(
    document: dict, area_id: str, tooling_root: Path, *, area=None, documents=None,
    definitions=None,
) -> tuple[list[dict], list[dict]]:
    if area is None:
        return [], [
            diagnostic(
                "corpus.model-definition-invalid",
                "Registry projection requires a captured governing area release.",
                subject=area_id,
            )
        ]
    model, values, errors = (
        definitions.resolve(area_id, document)
        if definitions is not None
        else resolve_model_definition(
            document,
            tooling_root=tooling_root,
            area_id=area_id,
            version=area.version,
            area=area,
            documents=documents,
        )
    )
    if errors:
        return [], errors
    return model_registry_records(document, model) + values, []


def project_registries(
    loaded: LoadedSources, facts: dict, tooling_root: Path, *, definitions=None
) -> tuple[list[dict], list[dict], set[tuple[str, str]]]:
    documents = {FileSelection(**d["source"]): d for d in facts["documents"]}
    records, errors = [], []
    models = {area.model: area.id for area in loaded.areas if area.model is not None}
    universal = dict(loaded.registry_bindings).get(
        UNIVERSAL_REGISTRY, UNIVERSAL_REGISTRY
    )
    expected = {universal, *models}
    area_categories = ("facet-kind", "aspect-kind", "predicate", "value-set")
    unavailable = {
        (category, area.id.removeprefix("area:"))
        for area in loaded.areas
        if area.model is None
        for category in area_categories
    }
    for binding in sorted(expected | set(loaded.registries)):
        document = documents.get(binding)
        scope = (
            ""
            if binding == universal
            else models.get(binding, "area:").removeprefix("area:")
        )
        governed = {
            (category, scope)
            for category in (
                ("node-kind", "predicate") if binding == universal else area_categories
            )
        }
        if (
            binding not in loaded.registries
            or document is None
            or binding not in expected
        ):
            errors.append(
                diagnostic(
                    "corpus.registry-input-invalid",
                    f"Registry {binding.repository}:{binding.path} must be captured, parsed, and bound as the universal registry or a selected area's model.",
                    location=(
                        {
                            **binding.binding(),
                            "span": {
                                "start": {"line": 1, "column": 1},
                                "end": {"line": 1, "column": 1},
                            },
                        }
                        if document is not None
                        else None
                    ),
                )
            )
            if binding in expected:
                unavailable.update(governed)
            continue
        if binding == universal:
            projected, faults = universal_registry(document, tooling_root)
        else:
            projected, faults = area_registry(
                document, models[binding], tooling_root,
                area=next(a for a in loaded.areas if a.id == models[binding]),
                documents={(b.repository, b.path): d for b, d in documents.items()},
                definitions=definitions,
            )
        for record in projected:
            context = definition_context_location(document, record)
            if context is not None:
                record["context_location"] = context
        records.extend(projected)
        errors.extend(faults)
        if faults:
            unavailable.update(governed)
    return records, errors, unavailable
