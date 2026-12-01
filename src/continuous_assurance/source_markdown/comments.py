"""Locate adjacent HTML declaration comments without interpreting their attributes."""

from bisect import bisect_right

from .normalization import document_source


def _comment_ranges(text, start, end):
    """Find nonoverlapping comments; an unterminated opener ends the scan."""
    while start < end:
        opening = text.find("<!--", start, end)
        if opening < 0:
            return
        closing = text.find("-->", opening + 4, end)
        if closing < 0:
            return
        yield opening, closing + 3
        start = closing + 3


def _whitespace_end(text, start):
    """Find adjacency once per comment, without copying later heading prefixes."""
    while start < len(text) and text[start].isspace():
        start += 1
    return start


def declaration_comments(document, headings, tokens):
    """Index adjacent declaration comments once, excluding comments inside code."""
    return {identity: block['text'] for identity, block in declaration_blocks(document, headings, tokens).items()}


def declaration_blocks(document, headings, tokens):
    """Retain each adjacent comment's text and raw offsets for section boundaries."""
    source = document_source(document)
    comments = {}
    for token in tokens:
        if token.type == "html_block" and token.level == 0:
            start = source.normalized_lines[token.map[0]]
            end = source.line_end(token.map[1] - 1)
            for opening, closing in _comment_ranges(source.normalized, start, end):
                comments[source.offsets[closing]] = {
                    'text': source.normalized[opening + 4:closing - 3],
                    'start': source.offsets[opening], 'end': source.offsets[closing],
                }
    ends = sorted(comments)
    adjacent_until = {end: _whitespace_end(document["text"], end) for end in ends}
    result = {}
    for heading in headings:
        start = source.raw_offset(heading["span"]["start"])
        position = bisect_right(ends, start) - 1
        if position >= 0 and start <= adjacent_until[ends[position]]:
            result[heading["id"]] = comments[ends[position]]
    return result
