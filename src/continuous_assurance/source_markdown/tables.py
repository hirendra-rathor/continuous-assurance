"""Retain every authored cell from tables already recognized by the parser."""

from __future__ import annotations

from .positions import SourceText


def table_cells(source: SourceText, start: int, end: int) -> list[dict]:
    """Use markdown-it's pipe escaping while retaining unpadded row widths.

    Recognition and row boundaries come from the Markdown AST. This mapping
    supplies offsets lost by the parser when it pads or truncates table rows.
    """
    while start < end and source.normalized[start].isspace():
        start += 1
    while end > start and source.normalized[end - 1].isspace():
        end -= 1
    separators = [
        index
        for index in range(start, end)
        if source.normalized[index] == "|"
        and (index == start or source.normalized[index - 1] != "\\")
    ]
    boundaries = [start - 1, *separators, end]
    # The final boundary closes the last pair; it has no following boundary.
    ranges = list(zip(boundaries, boundaries[1:], strict=False))
    if separators and separators[0] == start:
        ranges.pop(0)
    if separators and separators[-1] == end - 1:
        ranges.pop()
    cells = []
    for left, right in ranges:
        left += 1
        while left < right and source.normalized[left].isspace():
            left += 1
        while right > left and source.normalized[right - 1].isspace():
            right -= 1
        indices = [
            index
            for index in range(left, right)
            if not (
                source.normalized[index] == "\\"
                and index + 1 < right
                and source.normalized[index + 1] == "|"
            )
        ]
        cells.append(
            {
                "text": "".join(source.normalized[index] for index in indices),
                "span": source.span(left, right),
                "_offsets": [*indices, right],
            }
        )
    return cells
