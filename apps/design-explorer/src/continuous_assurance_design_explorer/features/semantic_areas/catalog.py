"""Project captured area definitions into navigation metadata without instance reads."""

from urllib.parse import urlencode

from ...labels import structural_label


def build_definition_catalog(config):
    catalog = config.definition_catalog
    areas = []
    navigation = {source.id: source for source in config.semantic_sources}
    identities = {area.id for area in catalog.sources.areas}
    ordered = [identity for identity in navigation if identity in identities]
    ordered.extend(sorted(identities - set(ordered)))
    for order, identity in enumerate(ordered):
        selection = navigation.get(identity)
        metadata = catalog.describe(identity)
        data = catalog.definition_data(identity)[0]
        facets = data["facet_kinds"] if data else []
        # definition_data returns a detached exchange; the shared catalog retains
        # the authored labels used by compilation and source inspection.
        for facet in facets:
            for aspect in facet["aspects"]:
                aspect["label"] = structural_label(aspect["label"])
                _field_labels(aspect["fields"])
        areas.append(
            {
                "id": identity,
                "label": metadata["label"] or (selection.label if selection else identity),
                "version": metadata["version"],
                "description": (
                    metadata["description"]
                    if metadata["available"]
                    else "The selected definition is unavailable."
                ),
                "manifest": metadata["manifest"],
                "source": metadata["source"],
                "href": f"/semantic-areas/{identity}/",
                "explorer_href": "/semantic-areas/explorer/?"
                + urlencode({"area": identity}),
                "available": metadata["available"],
                "diagnostics": metadata["diagnostics"],
                "definition": data,
                "order": order,
                "stats": {
                    "facet_kind_count": len(facets),
                    "aspect_kind_count": sum(len(f["aspects"]) for f in facets),
                    "predicate_count": len(data["predicates"]) if data else 0,
                },
            }
        )
    return {
        "kind": "design-explorer-semantic-area-catalog",
        **({"modeler": config.modeler} if config.modeler is not None else {}),
        "explorer_href": "/semantic-areas/explorer/",
        "areas": areas,
        "complete": not catalog.diagnostics,
        "diagnostics": list(catalog.diagnostics),
        "stats": {
            "area_count": len(areas),
            "available_area_count": sum(a["available"] for a in areas),
        },
    }


def _field_labels(fields):
    for field in fields:
        field["label"] = structural_label(field["label"])
        _field_labels(field["fields"])
        _field_labels(field["columns"])
