"""Decode the bounded Markdown value encodings using selected field types."""

from __future__ import annotations

from collections.abc import Callable

from ..source_models import CapturedFile, FileSelection
from ..source_markdown import parse_document
from .body_syntax import inline_scalar, scalar_text
from ..source_markdown.positions import markdown_lines
from ..source_markdown.parser import markdown_parser
from ..semantic_areas.models import FieldDefinition
from .structure import StructureError, raise_errors
from ..source_markdown.structure import column_name, scalar_cell


def field_text(text: str) -> str:
    lines = markdown_lines(text)
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    return "".join(lines).rstrip()


def _invalid(message: str) -> StructureError:
    return StructureError("corpus.field-value-invalid", message)


def reference_links(text: str, *, multiple: bool = False) -> list[str]:
    tokens = markdown_parser().parse(text.strip())
    if [token.type for token in tokens] != [
        "paragraph_open",
        "inline",
        "paragraph_close",
    ]:
        raise _invalid("Supply a Markdown reference link.")
    children = tokens[1].children or []
    links = []
    inside = False
    for token in children:
        if token.type == "link_open" and not inside:
            inside = True
            links.append(token.attrGet("href"))
        elif token.type == "link_close" and inside:
            inside = False
        elif not inside and not (token.type == "text" and not token.content.strip()):
            raise _invalid(
                "Only reference links and separating spaces are permitted here."
            )
    if inside or not links or (not multiple and len(links) != 1):
        raise _invalid(
            "Supply exactly one Markdown reference link."
            if not multiple
            else "Supply source-reference links separated by spaces."
        )
    return links


def simple_items(text: str, *, decode=None) -> list:
    """Check each direct item independently after establishing one outer list."""
    tokens = markdown_parser().parse(text)
    if (
        not tokens
        or tokens[0].type not in {"bullet_list_open", "ordered_list_open"}
        or tokens[-1].type != tokens[0].type.replace("_open", "_close")
        or any(token.level == 0 for token in tokens[1:-1])
    ):
        raise _invalid(
            "Supply one ordered or bullet list with one simple value per item."
        )
    parts, start = [], None
    for index, token in enumerate(tokens):
        if token.type == "list_item_open" and token.level == 1:
            start = index
        elif token.type == "list_item_close" and token.level == 1:
            parts.append(tokens[start:index + 1])
    if not parts:
        raise _invalid("Use None. for an empty collection.")
    items, errors = [], []
    for item_index, part in enumerate(parts):
        try:
            if [token.type for token in part] != [
                "list_item_open", "paragraph_open", "inline", "paragraph_close", "list_item_close",
            ]:
                raise _invalid(
                    "Each list item must contain one paragraph; nested blocks and collections are invalid."
                )
            items.append(decode(part[2].content) if decode else part[2].content)
        except StructureError as exc:
            for fault in exc.errors:
                fault.item = item_index
                errors.append(fault)
    raise_errors(errors)
    return items


def decode_value(
    text: str,
    definition: FieldDefinition,
    resolve: Callable[[str, str | None], str],
    *,
    parsed=None,
    inline=False,
    allow_empty=False,
    template=False,
) -> object:
    body = field_text(text)
    kind = definition.type
    if not body.strip() and not (kind == "string" and allow_empty):
        raise _invalid("A supplied field or table cell cannot be blank.")
    if kind == "string":
        if definition.strict:
            if inline:
                inline_scalar(body)
            else:
                scalar_text(body, parsed=parsed)
        value = body
        if template and definition.values and value == "{{choose a value}}":
            if not any(len(member) >= definition.minimum for member in definition.values):
                raise _invalid("No model-defined value meets this field's minimum length.")
            return value
    elif kind == "boolean":
        if body.strip() not in {"true", "false"}:
            raise _invalid("A boolean value is the plain word true or false.")
        value = body.strip() == "true"
    elif kind == "reference":
        value = {"$ref": resolve(reference_links(body)[0], definition.target)}
    elif kind in {"strings", "booleans", "references"}:
        item = FieldDefinition(
            {"strings": "string", "booleans": "boolean", "references": "reference"}[
                kind
            ],
            target=definition.target,
            values=definition.values,
            strict=definition.strict,
        )
        value = (
            []
            if body == "None."
            else simple_items(body, decode=lambda text: decode_value(
                text, item, resolve, inline=True, template=template
            ))
        )
    elif kind == "records":
        value = (
            [] if body == "None." else decode_records(body, definition.fields, resolve, template=template)
        )
    else:
        raise StructureError(
            "corpus.field-type-unsupported",
            f"No accepted Markdown encoding is defined for {kind!r}.",
        )
    if definition.values and kind == "string" and value not in definition.values:
        raise _invalid("Use one of the field's model-defined values.")
    if isinstance(value, (str, list)) and len(value) < definition.minimum:
        raise _invalid(
            f"This field requires at least {definition.minimum} characters or items."
        )
    return value


def record_table(text: str) -> dict:
    tokens = markdown_parser().parse(text)
    if (
        not tokens
        or tokens[0].type != "table_open"
        or tokens[-1].type != "table_close"
        or sum(token.type == "table_open" for token in tokens) != 1
    ):
        raise _invalid("Supply exactly one pipe table, with no surrounding prose.")
    document = parse_document(
        CapturedFile(FileSelection("repo:value", "value.md"), text.encode())
    )
    return next(fact for fact in document["facts"] if fact["kind"] == "table")


def decode_records(
    text: str,
    fields: dict[str, FieldDefinition],
    resolve: Callable[[str, str | None], str],
    *,
    template: bool = False,
) -> list[dict]:
    table = record_table(text)
    names = [column_name(cell["text"]) for cell in table["columns"]]
    if len(set(names)) != len(names) or any(name not in fields for name in names):
        raise _invalid("Record columns must be distinct model-defined field names.")
    if any(field.required and name not in names for name, field in fields.items()):
        raise _invalid("The record table is missing a required field column.")
    if any(
        fields[name].type not in {"string", "boolean", "reference"} for name in names
    ):
        raise StructureError(
            "corpus.field-type-unsupported",
            "Record cells must be strings, booleans, or typed references.",
        )
    values, errors = [], []
    for row_index, row in enumerate(table["rows"]):
        if len(row["cells"]) != len(names):
            errors.append(StructureError(
                "corpus.field-value-invalid", "Every record row must have one cell per column.",
                row=row_index,
            ))
            continue
        record = {}
        for name, cell in zip(names, row["cells"], strict=True):
            try:
                record[name] = decode_value(
                    cell["text"], fields[name], resolve, inline=True, template=template
                )
            except StructureError as exc:
                for fault in exc.errors:
                    fault.row, fault.column = row_index, name
                    errors.append(fault)
        values.append(record)
    raise_errors(errors)
    return values


def decode_evidence(
    text: str, resolve: Callable[[str, str | None], str], *, cell: bool = False
) -> list[str]:
    body = field_text(text)
    if (scalar_cell(body) if cell else body) == "No evidence supplied.":
        return []
    values = (
        [resolve(href, "source-reference") for href in reference_links(body, multiple=True)]
        if cell else simple_items(body, decode=lambda item: resolve(reference_links(item)[0], "source-reference"))
    )
    if len(set(values)) != len(values):
        raise _invalid("Evidence must name each Source Reference once.")
    return values
