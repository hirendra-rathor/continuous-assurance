"""Interpret local and shared Markdown field declarations at their authored locations."""

from dataclasses import dataclass
import re

from ..diagnostics import diagnostic
from ..source_layouts.results import located_diagnostics
from ..source_markdown.structure import structural_name
from .models import FieldDefinition
from .names import SLUG


SCALARS = {"string", "boolean", "reference"}
COLLECTIONS = {"strings", "booleans", "references", "records"}
TYPES = SCALARS | COLLECTIONS | {"object"}


def read_field(data, heading, location, value_sets, *, required=True, column=False, column_headings=None):
    kind = data.get("type")
    if kind not in (SCALARS if column else TYPES):
        raise ValueError("A field requires a supported type; table columns accept scalar types.")
    minimum = data.get("minimum", 0)
    if kind == "object" and "minimum" in data:
        raise ValueError("Object sections do not accept Minimum; constrain their declared fields instead.")
    if minimum and kind in {"boolean", "reference"}:
        raise ValueError("Minimum applies to text length or collection size.")
    target = data.get("target", "None.")
    content = data.get("content")
    is_reference = kind in {"reference", "references"} or (kind == "object" and content == "references")
    if is_reference != (target != "None."):
        raise ValueError("Reference fields require Target; other field types cannot declare one.")
    if target != "None." and (target == "facet" or not re.fullmatch(r"[a-z][a-z0-9-]*(?::[a-z][a-z0-9-]*){0,2}", target)):
        raise ValueError("Target must name an accepted context or qualified kind, or aspect.")
    values = data.get("values", "None.")
    if values != "None." and (kind not in {"string", "strings"} or values not in value_sets):
        raise ValueError("Values must name a selected string value set.")
    if content is not None and (kind != "object" or content not in COLLECTIONS):
        raise ValueError("Content declares an object's single list or record table.")
    column_attributes = data.get("columns", {})
    if column_attributes and not (kind == "records" or content == "records"):
        raise ValueError("Column declarations belong to a records field or Content: records.")
    columns = {}
    for name in dict.fromkeys([*(column_headings or {}), *column_attributes]):
        if name not in column_attributes:
            continue
        if structural_name(name) != name or name.startswith("_"):
            raise ValueError("Each column requires a normalized, non-reserved name.")
        label = (column_headings or {}).get(name, name)
        options = {"description": label, **column_attributes[name]}
        columns[name] = read_field(options, {**heading, "heading": label}, location, value_sets, column=True)
    if (kind == "records" or content == "records") and not columns:
        raise ValueError("A record table requires explicit scalar column declarations.")
    return FieldDefinition(kind, data.get("required", required), None if target == "None." else target,
        value_sets.get(values, ()), minimum, description=data["description"], heading=heading["heading"],
        location=location, content_type=content, columns=columns, strict=True)


@dataclass(frozen=True)
class SharedProfile:
    fields: dict[str, FieldDefinition]
    allow_empty_evidence: bool


def read_shared_profile(document, inspection):
    """Interpret one captured shared profile, including its reserved evidence section."""
    source = document["source"]
    errors = located_diagnostics(inspection, source["repository"], "corpus.profile-definition-invalid", document=document)
    fields = {}
    allow_empty_evidence = False
    for record in inspection["records"]:
        name = record["name"]
        location = {**source, "span": record["span"]}
        if record["entity"] == "evidence-definition":
            allow_empty_evidence = record["data"]["empty_evidence"]
        else:
            try:
                if not re.fullmatch(SLUG, name):
                    raise ValueError("A shared field requires a lowercase slug name.")
                fields[name] = read_field(record["data"], record, location, {})
            except ValueError as exc:
                errors.append(diagnostic("corpus.profile-definition-invalid", str(exc), location=location))
    return SharedProfile(fields, allow_empty_evidence), errors
