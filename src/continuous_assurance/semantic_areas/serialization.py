"""Serialize reusable definitions with authored order and source explanations."""

from copy import deepcopy


def field_definition(name, definition):
    result = {
        "name": name,
        "label": definition.heading or name,
        "description": definition.description,
        "type": definition.type,
        "required": definition.required,
        "minimum": definition.minimum,
        "location": deepcopy(definition.location),
        "fields": [
            field_definition(key, value) for key, value in definition.fields.items()
        ],
        "columns": [
            field_definition(key, value) for key, value in definition.columns.items()
        ],
    }
    if definition.target is not None:
        result["target"] = definition.target
    if definition.values:
        result["values"] = list(definition.values)
    if definition.content_type is not None:
        result["content_type"] = definition.content_type
    return result


def area_definition(definition):
    area, model, document = definition.area, definition.model, definition.document
    facets = []
    for identity, aspects in model.facets.items():
        kind = model.facet_kinds[identity]
        facets.append(
            {
                "id": identity,
                "label": kind.label,
                "concern": kind.concern,
                "boundary": kind.boundary,
                "location": deepcopy(kind.location),
                "aspects": [
                    {
                        "id": f"{identity}:{name}",
                        "label": aspect.heading or name,
                        "meaning": aspect.description,
                        "multiplicity": aspect.multiplicity,
                        "required": aspect.required,
                        "allow_empty_evidence": aspect.allow_empty_evidence,
                        "location": deepcopy(aspect.location),
                        "fields": [
                            field_definition(key, value)
                            for key, value in aspect.fields.items()
                        ],
                    }
                    for name, aspect in aspects.items()
                ],
            }
        )
    return {
        "id": area.id,
        "version": area.version,
        **deepcopy(definition.explanation),
        "dependencies": deepcopy(area.definition["dependencies"]),
        "facet_kinds": facets,
        "predicates": [
            {
                "id": identity,
                **({"label": predicate.label} if predicate.label is not None else {}),
                "source_kinds": list(predicate.source_kinds),
                "target_kinds": list(predicate.target_kinds),
                "meaning": predicate.meaning,
                "outgoing_count": predicate.outgoing_count,
                "cross_perspective": predicate.cross_perspective,
                "cross_repository": predicate.cross_repository,
                "cycles": predicate.cycles,
                "location": deepcopy(predicate.location),
            }
            for identity, predicate in model.predicates.items()
        ],
        "value_sets": deepcopy(list(definition.value_sets)),
        "explanations": [
            {
                "source": deepcopy(doc["source"]),
                "markdown": doc["text"],
            }
            for doc in (document, definition.profile)
        ],
    }
