"""Translate parser offsets to spans in the unchanged UTF-8 source text."""

from __future__ import annotations

from bisect import bisect_right
import re


def markdown_lines(text: str) -> list[str]:
    """Split only CRLF, CR, and LF, retaining their original bytes as text."""
    return re.findall(r"[^\r\n]*(?:\r\n|\r|\n)|[^\r\n]+$", text)


class SourceCoordinates:
    """Index raw text lines without building Markdown parser normalization maps."""

    def __init__(self, text: str):
        self.text = text
        self.line_starts = [0] + [
            match.end() for match in re.finditer(r"\r\n|\r|\n", text)
        ]

    def position(self, raw_offset: int) -> dict[str, int]:
        line = bisect_right(self.line_starts, raw_offset) - 1
        return {"line": line + 1, "column": raw_offset - self.line_starts[line] + 1}

    def raw_offset(self, position: dict) -> int:
        line, column = position["line"] - 1, position["column"] - 1
        if line < 0 or line >= len(self.line_starts) or column < 0:
            raise ValueError("Source position is outside the captured text.")
        start = self.line_starts[line]
        end = (
            self.line_starts[line + 1]
            if line + 1 < len(self.line_starts)
            else len(self.text)
        )
        # Columns address code points before the line terminator, or its start.
        line_end = end
        while line_end > start and self.text[line_end - 1] in "\r\n":
            line_end -= 1
        if start + column > line_end:
            raise ValueError("Source column is outside the captured line.")
        return start + column

    def span_offsets(self, span: dict) -> tuple[int, int]:
        """Validate span bounds without allocating the addressed source text."""
        start, end = self.raw_offset(span["start"]), self.raw_offset(span["end"])
        if end < start:
            raise ValueError("Source span ends before it starts.")
        return start, end

    def slice(self, span: dict) -> str:
        start, end = self.span_offsets(span)
        return self.text[start:end]


class SourceText(SourceCoordinates):
    """Add parser offset maps to the shared raw source coordinate contract."""

    def __init__(self, text: str):
        super().__init__(text)
        self.offsets: list[int] = []
        normalized = []
        # A leading UTF-8 BOM is an encoding signature, not Markdown content.
        # Keep it in the captured text and map parser offsets past it.
        index = 1 if text.startswith("\ufeff") else 0
        while index < len(text):
            self.offsets.append(index)
            char = text[index]
            if char == "\r":
                char = "\n"
                if text[index : index + 2] == "\r\n":
                    index += 1
            normalized.append("\ufffd" if char == "\0" else char)
            index += 1
        self.offsets.append(len(text))
        self.normalized = "".join(normalized)
        self.normalized_lines = [0] + [
            match.end() for match in re.finditer("\n", self.normalized)
        ]

    def span(self, start: int, end: int) -> dict:
        return {
            "start": self.position(self.offsets[start]),
            "end": self.position(self.offsets[end]),
        }

    def line_end(self, line: int) -> int:
        return (
            self.normalized_lines[line + 1]
            if line + 1 < len(self.normalized_lines)
            else len(self.normalized)
        )

    def content_offsets(self, content: str, bounds: list[tuple[int, int]]) -> list[int]:
        """Map de-indented parser content back to its source lines.

        Block rules supply their current bounds, including list/quote prefixes.
        A tab partly consumed as indentation can become leading spaces; those
        spaces map to that tab's code point rather than inventing columns.
        """
        offsets = []
        lines = re.findall(r"[^\n]*\n|[^\n]+$", content)
        for index, line in enumerate(lines):
            if index >= len(bounds):
                raise ValueError("Parser content exceeds its source lines.")
            start, end = bounds[index]
            body = line.removesuffix("\n")
            found = self.normalized.find(body, start, end)
            padding_offsets = []
            if found < 0:
                stripped = body.lstrip(" ")
                found = self.normalized.find(stripped, start, end) if stripped else end
                padding = len(body) - len(stripped)
                if found < 0 or not padding:
                    raise ValueError("Parser content cannot be located in the source.")
                whitespace_start = found
                while whitespace_start > start and self.normalized[whitespace_start - 1] in " \t":
                    whitespace_start -= 1
                line_start = self.normalized_lines[
                    bisect_right(self.normalized_lines, whitespace_start) - 1
                ]
                column = len(self.normalized[line_start:whitespace_start].expandtabs(4))
                expanded = []
                for position in range(whitespace_start, found):
                    width = 4 - column % 4 if self.normalized[position] == "\t" else 1
                    expanded.extend([position] * width)
                    column += width
                if len(expanded) < padding:
                    raise ValueError("Parser content cannot be located in the source.")
                padding_offsets = expanded[-padding:]
            offsets.extend(padding_offsets)
            offsets.extend(range(found, found + len(body) - len(padding_offsets)))
            if line.endswith("\n"):
                offsets.append(end)
        # Also map the exclusive end, including empty content.
        offsets.append(
            (offsets[-1] + 1) if offsets else (bounds[0][0] if bounds else 0)
        )
        return offsets

    def restore_endings(self, content: str, offsets: list[int]) -> str:
        return "".join(
            (
                self.text[
                    self.offsets[offsets[index]] : self.offsets[offsets[index] + 1]
                ]
                if char == "\n" and offsets[index] < len(self.normalized)
                else char
            )
            for index, char in enumerate(content)
        )
