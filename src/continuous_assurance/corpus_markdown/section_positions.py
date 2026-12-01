"""Index section bounds and authored cells once for decoding and diagnostics."""

from __future__ import annotations

from bisect import bisect_left

from ..source_markdown.positions import SourceText
from ..source_markdown.normalization import document_collections
from ..source_markdown.structure import column_name


def pointer_name(name):
    return name.replace("~", "~0").replace("/", "~1")


class SectionIndex:
    def __init__(self, document, headings, *, source=None, tokens=None):
        self.document = document
        self.source = source if source is not None else SourceText(document["text"])
        self.headings = headings
        self.offsets = [self.source.raw_offset(h["span"]["start"]) for h in headings]
        self.by_line = {h["span"]["start"]["line"]: h for h in headings}
        self.body_ends = dict(
            zip(
                (h["id"] for h in headings),
                [*self.offsets[1:], len(document["text"])], strict=False,
            )
        )
        self.tables = {}
        self.lists = {}
        for fact in document_collections(document, tokens=tokens, source=self.source):
            if fact["heading_path"]:
                index = self.tables if fact["kind"] == "table" else self.lists
                index.setdefault(fact["heading_path"][-1], []).append(fact)

    def descendants(self, heading, end):
        start = self.source.raw_offset(heading["span"]["end"])
        return self.headings[
            bisect_left(self.offsets, start) : bisect_left(self.offsets, end)
        ]

    def table(self, heading, end):
        return self._only(self.tables, heading, end)

    def list(self, heading, end):
        return self._only(self.lists, heading, end)

    def _only(self, facts, heading, end):
        start = self.source.raw_offset(heading["span"]["end"])
        stop = min(end, self.body_ends.get(heading["id"], end))
        matches = [
            fact
            for fact in facts.get(heading["id"], [])
            if start <= self.source.raw_offset(fact["span"]["start"]) < stop
        ]
        return matches[0] if len(matches) == 1 else None

    def cell(self, heading, end, row, column):
        table = self.table(heading, end)
        if (
            table is None
            or not isinstance(row, int)
            or not 0 <= row < len(table["rows"])
        ):
            return None
        names = [column_name(c["text"]) for c in table["columns"]]
        if column not in names:
            return None
        cells = table["rows"][row]["cells"]
        position = names.index(column)
        return cells[position] if position < len(cells) else None

    def locate_error(self, heading, end, error, *, items_pointer="/_items"):
        """Enrich a known row or item fault without losing it if facts are absent."""
        if error.location is not None:
            return
        error.location = {**self.document["source"], "span": heading["span"]}
        located = None
        if error.row is not None:
            error.pointer = f"/_rows/{error.row}"
            if error.column is not None:
                error.pointer += f"/{pointer_name(error.column)}"
                located = self.cell(heading, end, error.row, error.column)
            else:
                table = self.table(heading, end)
                if table is not None and 0 <= error.row < len(table["rows"]):
                    located = table["rows"][error.row]
        elif error.item is not None:
            error.pointer = f"{items_pointer}/{error.item}"
            collection = self.list(heading, end)
            if collection is not None and 0 <= error.item < len(collection["items"]):
                located = collection["items"][error.item]
        if located is not None:
            error.location["span"] = located["span"]

    def record_locations(self, section, path, end, locations):
        locations[path] = section["_location"]
        heading = self.by_line.get(section["_location"]["span"]["start"]["line"])
        table = self.table(heading, end) if heading else None
        collection = self.list(heading, end) if heading else None
        if "_value" in section and heading:
            start = self.source.raw_offset(heading["span"]["end"])
            stop = min(end, self.body_ends.get(heading["id"], end))
            body = self.document["text"][start:stop]
            first = start + len(body) - len(body.lstrip())
            last = start + len(body.rstrip())
            if first < last:
                locations[f"{path}/_value"] = {
                    **self.document["source"],
                    "span": {"start": self.source.position(first), "end": self.source.position(last)},
                }
        if section.get("_items") and collection is not None:
            for index, (_, item) in enumerate(zip(section["_items"], collection["items"], strict=False)):
                locations[f"{path}/_items/{index}"] = {
                    **self.document["source"], "span": item["span"],
                }
        if section.get("_rows") and table is not None:
            names = [column_name(c["text"]) for c in table["columns"]]
            for row_index, (value, row) in enumerate(
                zip(section["_rows"], table["rows"], strict=False)
            ):
                for column, cell in zip(names, row["cells"], strict=False):
                    if column in value:
                        locations[
                            f"{path}/_rows/{row_index}/{pointer_name(column)}"
                        ] = {
                            **self.document["source"],
                            "span": cell["span"],
                        }
        for name, child in section.get("_sections", {}).items():
            self.record_locations(
                child, f"{path}/_sections/{pointer_name(name)}", end, locations
            )
