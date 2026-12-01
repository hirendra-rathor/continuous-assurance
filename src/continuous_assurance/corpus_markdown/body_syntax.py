"""Check bounded block and inline Markdown without changing authored text.

Section bodies use block syntax; table cells and already-separated list items
use inline syntax. Parser line maps always address CommonMark line boundaries.
"""

from __future__ import annotations

import re

from ..source_markdown.parser import markdown_parser
from ..source_markdown.positions import markdown_lines
from .structure import StructureError


def reject(message):
    raise StructureError("corpus.section-structure-invalid", message)


def _check_inline(tokens):
    if any(t.type in {"html_inline", "image"} for t in tokens):
        reject("Raw HTML and images are unsupported; use code or an ordinary link.")


def inline_scalar(text):
    """A cell or simple list item cannot introduce a block container."""
    tokens = markdown_parser().parseInline(text)
    for token in tokens:
        _check_inline(token.children or [])


def blocks(text):
    """Return top-level blocks after checking the supported Markdown forms."""
    environment = {}
    tokens = markdown_parser().parse(text, environment)
    lines = markdown_lines(text)
    forbidden = {"blockquote_open", "html_block", "hr", "code_block"}
    list_items = 0
    for token in tokens:
        if token.type == "list_item_open":
            list_items += 1
        elif token.type == "list_item_close":
            list_items -= 1
        if token.type in forbidden:
            reject(
                "Blockquotes, raw HTML, thematic breaks, and indented code are unsupported; use a string code fence or an ordinary link."
            )
        _check_inline(token.children or [])
        if (
            token.type == "inline"
            and list_items
            and re.match(r"\[[ xX]\]\s", token.content)
        ):
            reject("Task lists are unsupported; list items must be scalar values.")
        if token.type == "paragraph_open" and token.map:
            first = lines[token.map[0]]
            if re.match(r"\s*(?:#{7,}\s|\[\^|:\s)", first):
                reject(
                    "Headings stop at H6; footnotes and definition lists are unsupported."
                )
    # Actual reference definitions are removed from the token stream. The
    # parser environment distinguishes them from continuation text and fences.
    if environment.get("references"):
        reject(
            "Use inline links; footnotes and link-definition blocks are unsupported."
        )
    return [t for t in tokens if t.level == 0 and (t.nesting == 1 or t.type == "fence")]


def scalar_text(text, *, parsed=None):
    top = blocks(text) if parsed is None else parsed
    if any(t.type not in {"paragraph_open", "fence"} for t in top):
        reject(
            "A string field contains paragraphs and optional code fences; collections require their declared type or an object field."
        )
