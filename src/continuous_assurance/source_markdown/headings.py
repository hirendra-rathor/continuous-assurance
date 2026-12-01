"""Select document headings while excluding quoted and nested Markdown."""

from .normalization import document_tokens


def document_headings(document: dict, *, tokens=None) -> list[dict]:
    """Document-level headings exclude headings inside quotes, lists, and code."""
    tokens = document_tokens(document) if tokens is None else tokens
    positions = {
        (token.map[0] + 1, int(token.tag[1:]))
        for token in tokens
        if token.type == "heading_open" and token.level == 0
    }
    return [
        fact
        for fact in document["facts"]
        if fact["kind"] == "heading"
        and (fact["span"]["start"]["line"], fact["level"]) in positions
    ]
