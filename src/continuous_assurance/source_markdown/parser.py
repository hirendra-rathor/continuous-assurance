"""The single markdown-it adapter, including source-location instrumentation.

The dependency is pinned because this module attaches metadata to parser
tokens. No parser token or rule implementation crosses the source-fact API.
"""

from __future__ import annotations

from functools import lru_cache

from markdown_it import MarkdownIt
from markdown_it.parser_block import ParserBlock
from markdown_it.parser_inline import ParserInline

from ..diagnostics import document_location


MAX_NESTING = 100
MAX_INLINE_BYTES = 32 * 1024
DOCUMENT_INLINE_BUDGET = 1024 * 1024
_BUDGET_KEY = "continuous_assurance_inline_remaining"


class ParseLimit(ValueError):
    """The parser could otherwise silently omit content beyond its limit."""

    span: dict | None = None


def parse_error_location(source, error):
    location = document_location(source)
    if isinstance(error, ParseLimit) and error.span is not None:
        location["span"] = error.span
    return location


def _charge_inline(text, remaining):
    # Check character count first so rejecting a very large run needs no UTF-8 copy.
    size = len(text)
    if size <= MAX_INLINE_BYTES and not text.isascii():
        size = len(text.encode("utf-8"))
    if size > MAX_INLINE_BYTES:
        raise ParseLimit("An inline Markdown run exceeds 32 KiB. Split the paragraph or table cell.")
    remaining -= max(64, size)
    if remaining < 0:
        raise ParseLimit("Markdown exceeds the document-wide inline parsing budget. Split the document.")
    return remaining


def _bounded_inlines(state):
    tokens = [token for token in state.tokens if token.type == "inline"]
    remaining = DOCUMENT_INLINE_BUDGET
    try:
        for token in tokens:
            remaining = _charge_inline(token.content, remaining)
        # Count actual calls separately, including nested image text and
        # capture's second pass over table cells that the library pads or drops.
        state.env[_BUDGET_KEY] = DOCUMENT_INLINE_BUDGET
        for token in tokens:
            if token.children is None:
                token.children = []
            state.md.inline.parse(token.content, state.md, state.env, token.children)
    except ParseLimit as exc:
        if token.map:
            start = {"line": token.map[0] + 1, "column": 1}
            exc.span = {"start": start, "end": start}
        raise


class _Blocks(ParserBlock):
    def tokenize(self, state, startLine, endLine):
        if state.level >= state.md.options["maxNesting"]:
            raise ParseLimit("Markdown nesting exceeds the parser's capacity.")
        super().tokenize(state, startLine, endLine)


class _Inlines(ParserInline):
    def parse(self, src, md, env, tokens):
        env[_BUDGET_KEY] = _charge_inline(src, env.get(_BUDGET_KEY, DOCUMENT_INLINE_BUDGET))
        return super().parse(src, md, env, tokens)

    def tokenize(self, state):
        if state.level >= state.md.options["maxNesting"]:
            raise ParseLimit("Inline Markdown nesting exceeds the parser's capacity.")
        super().tokenize(state)


def _block_positions(rule):
    def apply(state, start, end, silent):
        before = len(state.tokens)
        accepted = rule(state, start, end, silent)
        if accepted and not silent:
            for token in state.tokens[before:]:
                if token.map and "source_lines" not in token.meta:
                    token.meta["source_start"] = state.bMarks[token.map[0]] + max(
                        0, state.tShift[token.map[0]]
                    )
                    token.meta["source_lines"] = [
                        (state.bMarks[line], state.eMarks[line])
                        for line in range(*token.map)
                    ]
        return accepted

    return apply


def _link_positions(rule):
    def apply(state, silent):
        start, before = state.pos, len(state.tokens)
        accepted = rule(state, silent)
        if accepted and not silent:
            for token in state.tokens[before:]:
                if token.type == "link_open" and "source_offsets" not in token.meta:
                    token.meta["source_offsets"] = (start, state.pos)
        return accepted

    return apply


def create_markdown_parser() -> MarkdownIt:
    """Create the common grammar and capacity guards for capture or presentation.

    Each consumer owns its mutable rules; capture instrumentation is separate.
    """
    parser = MarkdownIt("commonmark")
    parser.block, parser.inline = _Blocks(), _Inlines()
    # Reapply the preset to the replacement chains with our capacity limit;
    # configuring without the option would restore CommonMark's lower default.
    parser.configure("commonmark", {"maxNesting": MAX_NESTING}).enable("table")
    parser.core.ruler.at("inline", _bounded_inlines)
    # Preserve destinations for capture or the presentation resolver to assess.
    parser.validateLink = lambda target: True
    return parser


@lru_cache(maxsize=1)
def markdown_parser() -> MarkdownIt:
    """Return the capture parser; callers must not modify its rules or options."""
    parser = create_markdown_parser()
    # Preserve the parser's alternate rule chains when wrapping its rules.
    for entry in list(parser.block.ruler.__rules__):
        parser.block.ruler.at(
            entry.name, _block_positions(entry.fn), {"alt": entry.alt}
        )
    for entry in list(parser.inline.ruler.__rules__):
        if entry.name in {"link", "autolink"}:
            parser.inline.ruler.at(
                entry.name, _link_positions(entry.fn), {"alt": entry.alt}
            )
    return parser
