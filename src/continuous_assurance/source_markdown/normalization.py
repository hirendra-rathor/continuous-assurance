"""Parse captured Markdown into syntax facts with original source spans."""

from __future__ import annotations

import re

from ..source_models import CapturedFile
from .parser import ParseLimit, markdown_parser
from .positions import SourceText
from .tables import table_cells


class ParsedDocument(dict):
    """Source-fact document with process-local syntax retained outside JSON fields.

    Readers can reuse the parser's tokens and position index. Serialization
    exposes only the source, text, and facts required by the exchange contract.
    """

    def __init__(self, source, tokens, binding, facts):
        super().__init__(source=binding, text=source.text, facts=facts)
        self._syntax_source = source
        self._syntax_tokens = tokens


def document_source(document):
    source = getattr(document, "_syntax_source", None)
    if source is not None and source.text == document["text"]:
        return source
    return SourceText(document["text"])


def document_tokens(document):
    source = getattr(document, "_syntax_source", None)
    if source is not None and source.text == document["text"]:
        return document._syntax_tokens
    return markdown_parser().parse(document_source(document).normalized)


def document_collections(document, *, tokens=None, source=None):
    """Select tables and lists outside quotes and other block containers."""
    tokens = document_tokens(document) if tokens is None else tokens
    source = document_source(document) if source is None else source
    kinds = {"table_open": "table", "bullet_list_open": "list", "ordered_list_open": "list"}
    starts = {
        (kinds[token.type], source.offsets[token.meta["source_start"]])
        for token in tokens if token.type in kinds and token.level == 0
    }
    return [fact for fact in document["facts"]
            if (fact["kind"], source.raw_offset(fact["span"]["start"])) in starts]


def _links(tokens, offsets, source):
    for index, token in enumerate(tokens):
        if token.type != "link_open":
            continue
        start, end = token.meta["source_offsets"]
        label = []
        for child_index in range(index + 1, len(tokens)):
            child = tokens[child_index]
            if child.type == "link_close":
                break
            if child.type in {"text", "text_special", "code_inline"}:
                label.append(child.content)
            elif child.type in {"softbreak", "hardbreak"}:
                label.append("\n")
        yield {
            "kind": "link",
            "label": "".join(label),
            "target": token.attrGet("href"),
            "span": source.span(offsets[start], offsets[end]),
        }


def parse_document(captured: CapturedFile) -> dict:
    source = SourceText(captured.content.decode("utf-8"))
    parser = markdown_parser()
    env: dict = {}
    tokens = parser.parse(source.normalized, env)
    facts: list[dict] = []
    lists: list[dict] = []
    table_depth = 0

    for index, token in enumerate(tokens):
        if token.type == "table_close":
            table_depth -= 1
        if token.type == "table_open":
            table_depth += 1
        elif table_depth:
            continue
        bounds = token.meta.get("source_lines", [])
        if not token.map or not bounds:
            if token.type in {"bullet_list_close", "ordered_list_close"}:
                lists.pop()
            continue
        span = source.span(
            token.meta["source_start"], source.line_end(token.map[1] - 1)
        )
        fact = None
        if token.type in {"heading_open", "paragraph_open"}:
            inline = tokens[index + 1]
            inline_bounds = [(token.meta["source_start"], bounds[0][1]), *bounds[1:]]
            offsets = source.content_offsets(inline.content, inline_bounds)
            fact = {
                "kind": "heading" if token.type == "heading_open" else "paragraph",
                "text": source.restore_endings(inline.content, offsets),
            }
            if token.type == "heading_open":
                fact["level"] = int(token.tag[1:])
                fact["document_level"] = token.level == 0
            facts.extend(_links(inline.children or [], offsets, source))
        elif token.type in {"fence", "code_block"}:
            body_bounds = bounds[1:] if token.type == "fence" else bounds
            offsets = source.content_offsets(token.content, body_bounds)
            fact = {
                "kind": "code",
                "info": token.info.strip(),
                "text": source.restore_endings(token.content, offsets),
            }
        elif token.type == "table_open":
            cells = [table_cells(source, token.meta["source_start"], bounds[0][1])]
            cells.extend(table_cells(source, *bound) for bound in bounds[2:])
            for row in cells:
                for cell in row:
                    offsets = cell.pop("_offsets")
                    inline_tokens = []
                    try:
                        parser.inline.parse(cell["text"], parser, env, inline_tokens)
                    except ParseLimit as exc:
                        exc.span = cell["span"]
                        raise
                    facts.extend(_links(inline_tokens, offsets, source))
            fact = {
                "kind": "table",
                "columns": cells[0],
                "rows": [
                    {
                        "cells": row,
                        "span": source.span(
                            bounds[row_index + 2][0],
                            source.line_end(token.map[0] + row_index + 2),
                        ),
                    }
                    for row_index, row in enumerate(cells[1:])
                ],
            }
        elif token.type in {"bullet_list_open", "ordered_list_open"}:
            fact = {
                "kind": "list",
                "ordered": token.type == "ordered_list_open",
                "items": [],
            }
            lists.append(fact)
        elif token.type == "list_item_open":
            text = re.sub(
                r"^(?:[-+*]|[0-9]+[.)])[ \t]*", "", source.slice(span)
            ).rstrip("\r\n")
            lists[-1]["items"].append({"text": text, "span": span})
        elif token.type == "html_block":
            fact = {"kind": "paragraph", "text": source.slice(span)}
        if fact is not None:
            fact["span"] = span
            facts.append(fact)

    facts.sort(
        key=lambda fact: (
            fact["span"]["start"]["line"],
            fact["span"]["start"]["column"],
            fact["span"]["end"]["line"],
            fact["span"]["end"]["column"],
            fact["kind"],
        )
    )
    for index, fact in enumerate(facts, 1):
        fact["id"] = f"f{index}"
    # Syntax inside a quote or list cannot take ownership of document sections.
    # Walk the ordered facts once; the stack has at most the six heading levels.
    headings = iter(fact for fact in facts if fact["kind"] == "heading" and fact["document_level"])
    heading = next(headings, None)
    ancestry: list[dict] = []
    for fact in facts:
        position = source.raw_offset(fact["span"]["start"])
        while heading is not None and source.raw_offset(heading["span"]["start"]) <= position:
            while ancestry and ancestry[-1]["level"] >= heading["level"]:
                ancestry.pop()
            ancestry.append(heading)
            heading = next(headings, None)
        fact["heading_path"] = [owner["id"] for owner in ancestry if owner is not fact]
    return ParsedDocument(source, tokens, captured.source.binding(), facts)
