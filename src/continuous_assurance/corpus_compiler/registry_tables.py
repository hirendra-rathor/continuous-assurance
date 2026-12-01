"""Read designated registry sections from already parsed Markdown facts."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from ..source_markdown.encoding import code_span
from ..source_markdown.headings import document_headings
from ..contract_validation.schemas import schema_validator
from ..diagnostics import diagnostic


class RegistryTables:
    def __init__(self, document: dict, tooling_root: Path):
        self.document = document
        self.tooling_root = tooling_root
        self.errors: list[dict] = []

    def location(self, fact: dict) -> dict:
        return {**self.document["source"], "span": fact["span"]}

    def reject(self, message: str, fact: dict) -> None:
        self.errors.append(
            diagnostic(
                "corpus.registry-definition-invalid",
                message,
                location=self.location(fact),
            )
        )

    def section_table(
        self,
        name: str,
        headers: list[str],
    ) -> list[tuple[list[str], dict]]:
        return self.section_tables(name, [headers], required_tables=True)[
            tuple(headers)
        ]

    def section_tables(
        self, name: str, layouts: list[list[str]], *, required_tables: bool = False
    ) -> dict[tuple[str, ...], list[tuple[list[str], dict]]]:
        """Read one section once, allowing at most one table of each layout."""
        rows = {tuple(headers): [] for headers in layouts}
        facts = self.document["facts"]
        headings = [
            f
            for f in document_headings(self.document)
            if f["level"] == 2 and f["text"] == name
        ]
        tables = [
            f
            for f in facts
            if f["kind"] == "table"
            and f["heading_path"]
            and len(headings) == 1
            and f["heading_path"][-1] == headings[0]["id"]
        ]
        counts = Counter(tuple(c["text"] for c in table["columns"]) for table in tables)
        if (
            len(headings) != 1
            or any(layout not in rows or count > 1 for layout, count in counts.items())
            or (required_tables and any(counts[layout] != 1 for layout in rows))
        ):
            anchor = (
                headings[0]
                if headings
                else {
                    "span": {
                        "start": {"line": 1, "column": 1},
                        "end": {"line": 1, "column": 1},
                    }
                }
            )
            quantity = "one table" if required_tables else "zero or one table"
            columns = "; ".join(" | ".join(headers) for headers in layouts)
            self.reject(
                f"Require one {name} section with {quantity} per recognized layout: {columns}.",
                anchor,
            )
            return rows
        for table in tables:
            headers = tuple(c["text"] for c in table["columns"])
            for row in table["rows"]:
                cells = [cell["text"] for cell in row["cells"]]
                if len(cells) != len(headers) or any(
                    not cell.strip() for cell in cells
                ):
                    self.reject(
                        f"Every {name} row must supply all {len(headers)} fields.", row
                    )
                else:
                    rows[headers].append((cells, row))
        return rows

    def identity(
        self, cell: str, row: dict, *, definition="kindId", prefix=""
    ) -> str | None:
        try:
            identity = code_span(cell)
        except ValueError:
            identity = ""
        validator = schema_validator(
            self.tooling_root, "corpus-common", definition=definition
        )
        if not identity.startswith(prefix) or not validator.is_valid(identity):
            self.reject(
                f"Supply a {definition} code span in scope {prefix or 'of this registry'}.",
                row,
            )
            return None
        return identity

    def unique(self, records: list[dict]) -> list[dict]:
        counts = Counter((record["category"], record["id"]) for record in records)
        for record in records:
            key = record["category"], record["id"]
            if counts[key] > 1:
                self.errors.append(
                    diagnostic(
                        "corpus.registry-definition-invalid",
                        f"Registry identity {record['id']} has repeated {record['category']} definitions.",
                        subject=record["id"],
                        location=record["location"],
                    )
                )
        return [] if self.errors else records
