"""Retained interpretation metadata for the structured knowledge in a query page.

Definitions supply declared collection types; captured syntax supplies the actual
table columns, including optional columns and header-only tables. This index
never reads source files or decodes section bodies again.
"""

from collections import defaultdict

from ..semantic_areas.names import VARIABLE_TITLE
from ..source_markdown.structure import column_name
from .models import GraphAccessError


def _heading_key(location):
    start = location["span"]["start"]
    return location["repository"], location["path"], start["line"], start["column"]


class KnowledgeIndex:
    def __init__(self, definitions, documents):
        try:
            self._prepare(definitions, documents)
        except (KeyError, TypeError, ValueError, IndexError) as exc:
            raise GraphAccessError("invalid-snapshot",
                "Retained knowledge metadata could not be prepared.") from exc

    def _prepare(self, definitions, documents):
        self.fields = {
            aspect["id"]: aspect["fields"]
            for area in definitions["definitions"]
            for facet in area["facet_kinds"]
            for aspect in facet["aspects"]
        }
        self.tables = {}
        for document in documents:
            headings = {fact["id"]: fact for fact in document["facts"] if fact["kind"] == "heading"}
            tables = defaultdict(list)
            for fact in document["facts"]:
                if fact["kind"] == "table" and fact["heading_path"]:
                    tables[fact["heading_path"][-1]].append(
                        [column_name(cell["text"]) for cell in fact["columns"]])
            for identity, heading in headings.items():
                self.tables[_heading_key({**document["source"], "span": heading["span"]})] = tables[identity]

    def for_records(self, records):
        """Return detached context only for full Aspects on this bounded page."""
        result = {}
        try:
            for record in records:
                if record["category"] != "node":
                    continue
                node = record["node"]
                if node["node_kind"] == "aspect" and "content" in node:
                    result[node["id"]] = self._fields(node["content"], self.fields[node["aspect_kind"]])
        except (KeyError, TypeError, ValueError) as exc:
            raise GraphAccessError("invalid-snapshot",
                "Retained definitions or table metadata cannot interpret the returned knowledge.") from exc
        return result

    def _fields(self, content, definitions):
        declared = {field["name"]: field for field in definitions}
        result = {}
        for name, section in content.items():
            definition = declared[name] if name in declared else declared[VARIABLE_TITLE]
            if definition["type"] != section["_type"]:
                raise ValueError("Section type differs from its retained definition.")
            metadata = {"type": definition["type"]}
            if "content_type" in definition:
                metadata["content_type"] = definition["content_type"]
            if "_rows" in section:
                tables = self.tables[_heading_key(section["_location"])]
                if len(tables) > 1 or (not tables and section["_rows"]):
                    raise ValueError("A section must have one captured table or an explicit empty collection.")
                metadata["columns"] = list(tables[0]) if tables else [c["name"] for c in definition["columns"]]
                if not metadata["columns"]:
                    raise ValueError("Table columns are unavailable.")
            if "_sections" in section:
                metadata["fields"] = self._fields(section["_sections"], definition["fields"])
            result[name] = metadata
        return result
