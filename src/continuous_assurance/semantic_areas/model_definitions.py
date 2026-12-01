"""Read Semantic Model inventories and project located registry records.

Profile binding supplies field encodings separately from the model's meanings.
"""

from __future__ import annotations

from ..diagnostics import diagnostic, ordered_diagnostics
from .model_layout import area_layout, read_model_layout
from .models import ModelDefinition


def read_model_definition(
    document: dict,
    *,
    area_id: str,
    version: str,
    layout=None,
    inspection=None,
    tooling_root=None,
) -> tuple[ModelDefinition | None, list[dict]]:
    """Aggregate model layout errors; invalid models return no definition."""
    layout = area_layout(layout, tooling_root=tooling_root)
    facets, predicates, facet_kinds, errors = read_model_layout(
        document, area_id=area_id, layout=layout, inspection=inspection
    )
    return (
        None
        if errors
        else ModelDefinition(area_id, version, facets, predicates, facet_kinds, layout)
    ), ordered_diagnostics(errors)


def model_registry_records(document: dict, model: ModelDefinition) -> list[dict]:
    """Project validated kinds and predicates with their authored locations."""
    records = [
        {"id": identity, "category": "facet-kind", "area": model.id,
         "label": definition.label, "concern": definition.concern,
         **({"section": definition.section} if definition.section and definition.section != definition.label else {}),
         "boundary": definition.boundary, "location": definition.location}
        for identity, definition in model.facet_kinds.items()
    ]
    records.extend(
        {
            "id": facet + ":" + name,
            "category": "aspect-kind",
            "area": model.id,
            "facet_kind": facet,
            "description": aspect.description,
            **({"label": aspect.heading} if aspect.heading else {}),
            "location": aspect.location,
            "field_types": {key: value.type for key, value in aspect.fields.items()},
        }
        for facet, aspects in model.facets.items()
        for name, aspect in aspects.items()
    )
    records.extend(
        {**definition.registry_record(identity), "area": model.id}
        for identity, definition in model.predicates.items()
    )
    return records


def dependency_errors(model: ModelDefinition, dependencies) -> list[dict]:
    """Check foreign endpoint authorization without resolving another package."""
    permitted = {model.id, *dependencies}
    return ordered_diagnostics(
        diagnostic(
            "corpus.model-definition-invalid",
            f"Predicate endpoint {endpoint} must name a kind in a declared dependency.",
            location=predicate.location,
        )
        for predicate in model.predicates.values()
        for endpoint in (*predicate.source_kinds, *predicate.target_kinds)
        if "area:" + endpoint.split(":", 1)[0] not in permitted
    )
