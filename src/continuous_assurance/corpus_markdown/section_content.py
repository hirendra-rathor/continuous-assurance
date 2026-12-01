"""Decode profile-declared heading sections with bounded, flat body collections.

Only headings recurse. Section records retain display headings, typed values,
and source locations; paragraphs precede at most one collection and all children.
"""

from __future__ import annotations

from dataclasses import replace
import re

from ..source_markdown.parser import markdown_parser
from ..source_markdown.positions import SourceText, markdown_lines
from .body_syntax import blocks, scalar_text, reject as _reject
from .section_positions import SectionIndex, pointer_name
from ..semantic_areas.names import VARIABLE_TITLE
from ..semantic_areas.models import FieldDefinition
from .structure import StructureError, raise_errors
from ..source_markdown.structure import structural_name
from .values import decode_value, field_text


def _body(text, definition, resolve, *, template=False):
    body = field_text(text)
    top = blocks(body)
    kind = definition.type
    if kind == "object":
        if body == "None." and definition.content_type:
            key = "_rows" if definition.content_type == "records" else "_items"
            return {"_text": "", key: []}
        collections = [
            t
            for t in top
            if t.type in {"table_open", "bullet_list_open", "ordered_list_open"}
        ]
        if len(collections) > 1:
            _reject(
                "An object body permits at most one table or one list; split collections under separate headings."
            )
        if any(
            t.type
            not in {
                "paragraph_open",
                "fence",
                "table_open",
                "bullet_list_open",
                "ordered_list_open",
            }
            for t in top
        ):
            _reject(
                "An object body permits introductory text and one declared collection."
            )
        result = {"_text": body}
        if collections:
            collection = collections[0]
            if top[-1] != collection:
                _reject(
                    "All direct prose must precede the collection and child headings."
                )
            expected = (
                "records"
                if collection.type == "table_open"
                else definition.content_type
            )
            if (
                expected is None
                or definition.content_type != expected
                or (
                    collection.type != "table_open"
                    and expected not in {"strings", "booleans", "references"}
                )
            ):
                _reject(
                    "The object's Content attribute must declare its table or list encoding."
                )
            lines = markdown_lines(body)
            before = "".join(lines[: collection.map[0]])
            content = "".join(lines[collection.map[0] :])
            result["_text"] = field_text(before)
            collection_definition = FieldDefinition(
                expected,
                target=definition.target,
                fields=definition.columns,
                strict=True,
            )
            result["_rows" if expected == "records" else "_items"] = decode_value(
                content, collection_definition, resolve, template=template
            )
        return result
    if kind == "string":
        scalar_text(body, parsed=top)
    elif kind in {"boolean", "reference"}:
        if any(t.type != "paragraph_open" for t in top):
            _reject("A scalar value cannot contain a Markdown container.")
    value = decode_value(
        body,
        replace(definition, fields=definition.columns),
        resolve,
        parsed=top,
        allow_empty=kind == "string",
        template=template,
    )
    return {
        {
            "string": "_text",
            "boolean": "_value",
            "reference": "_value",
            "records": "_rows",
        }.get(kind, "_items"): value
    }


def decode_section(
    document, heading, end, definition, resolve, headings, *, index=None, template=False
):
    """Aggregate independent field faults and attach their authored locations."""
    index = index if index is not None else SectionIndex(document, headings)
    try:
        return _decode_section(
            document, heading, end, definition, resolve, headings, index, template
        )
    except StructureError as exc:
        for fault in exc.errors:
            index.locate_error(heading, end, fault)
        raise_errors(exc.errors)


def _decode_section(
    document, heading, end, definition, resolve, headings, index, template
):
    source = index.source
    start = source.raw_offset(heading["span"]["end"])
    descendants = index.descendants(heading, end)
    direct, depth = [], heading["level"]
    errors = []
    if descendants and (definition.type != "object" or depth == 6):
        raise StructureError(
            "corpus.section-structure-invalid",
            "Only object sections below H6 can contain child headings.",
            location={**document["source"], "span": descendants[0]["span"]},
        )
    for child in descendants:
        if child["level"] <= depth:
            raise StructureError(
                "corpus.section-structure-invalid",
                "Child sections must be nested beneath their owning heading.",
                location={**document["source"], "span": child["span"]},
            )
        if child["level"] == depth + 1:
            direct.append(child)
        elif not direct and not errors:
            errors.append(StructureError(
                "corpus.section-structure-invalid", "A child heading cannot skip a level.",
                location={**document["source"], "span": child["span"]},
                pointer=f"/_sections/{pointer_name(structural_name(child['text']))}",
            ))
    first = source.raw_offset(descendants[0]["span"]["start"]) if descendants else end
    name = structural_name(heading["text"])
    result = {
        "_name": name,
        "_heading": heading["text"],
        "_level": depth,
        "_type": definition.type,
        "_location": {**document["source"], "span": heading["span"]},
    }
    try:
        result.update(_body(document["text"][start:first], definition, resolve, template=template))
    except StructureError as exc:
        errors.extend(exc.errors)
    if definition.type != "object":
        raise_errors(errors)
        return result
    children, supplied, seen_names = {}, set(), set()
    for child_index, child in enumerate(direct):
        child_name = structural_name(child["text"])
        pointer = f"/_sections/{pointer_name(child_name)}"
        location = {**document["source"], "span": child["span"]}
        selected = child_name if child_name in definition.fields else VARIABLE_TITLE
        invalid = (
            child_name.startswith("_") or child_name in seen_names
            or selected not in definition.fields or selected in supplied
        )
        seen_names.add(child_name)
        if selected in definition.fields:
            supplied.add(selected)
        if child_name == VARIABLE_TITLE and not template:
            errors.append(StructureError(
                "corpus.section-structure-invalid",
                "Replace the source-account title placeholder with an authored heading.",
                location=location, pointer=pointer,
            ))
            continue
        if invalid:
            errors.append(StructureError(
                "corpus.section-structure-invalid",
                "A child must match a distinct declared sibling; only the declared source-account position accepts a variable title.",
                location=location, pointer=pointer,
            ))
            continue
        child_end = (
            source.raw_offset(direct[child_index + 1]["span"]["start"])
            if child_index + 1 < len(direct)
            else end
        )
        try:
            children[child_name] = decode_section(
                document,
                child,
                child_end,
                definition.fields[selected],
                resolve,
                descendants,
                index=index,
                template=template,
            )
        except StructureError as exc:
            for fault in exc.errors:
                if (
                    selected != VARIABLE_TITLE
                    and VARIABLE_TITLE in definition.fields
                    and str(fault).startswith("Only object sections")
                ):
                    fault.args = (
                        f"{fault} The heading {child['text']!r} names a fixed sibling; "
                        "use a different heading for a variable source account.",
                    )
                fault.pointer = pointer + fault.pointer
                errors.append(fault)
    for name, child_definition in definition.fields.items():
        if child_definition.required and name not in supplied:
            errors.append(StructureError(
                "corpus.field-required", f"A required child section is missing: {name!r}.",
                pointer=f"/_sections/{pointer_name(name)}",
            ))
    raise_errors(errors)
    result["_sections"] = children
    return result


def without_declarations(text):
    """Remove reusable template comments while retaining line and column positions."""
    lines = markdown_lines(text)
    for token in markdown_parser().parse(SourceText(text).normalized):
        if token.type == "html_block" and token.content.lstrip().startswith("<!--"):
            for index in range(*token.map):
                prefix = "\ufeff" if index == 0 and lines[index].startswith("\ufeff") else ""
                lines[index] = prefix + re.sub(r"[^\r\n]", " ", lines[index][len(prefix):])
    return "".join(lines)
