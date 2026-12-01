"""Bounded application requests over the shared Graph Access interface."""

from base64 import b64decode
from copy import deepcopy
from dataclasses import replace
from functools import cached_property, lru_cache

from continuous_assurance.diagnostics import ordered_diagnostics
from continuous_assurance.graph_access import GraphAccessError, GraphQuery
from continuous_assurance.source_markdown.parser import ParseLimit
from ...labels import structural_label
from .reading_markdown import plain_heading

READER_MAX_WORK = 50000


class ReadingQueries:
    def __init__(self, access):
        self.access = access
        # Cache only successful eligibility checks, not copies of document text.
        self.check_text = lru_cache(maxsize=256)(self._check_text)
        # Node contents are fixed for this reader's snapshot. Return detached
        # copies so page consumers cannot mutate later lookup results.
        self._cached_node = lru_cache(maxsize=4096)(self._node)

    @cached_property
    def predicate_labels(self):
        records, _ = self.collect("registry", registry_category="predicate")
        return {record["definition"]["id"]: record["definition"]["label"]
                for record in records if record["definition"].get("label")}

    def _check_text(self, source, selection):
        self.text(source, selection)

    def collect(self, operation, **kwargs):
        query = GraphQuery(self.access.snapshot_id, operation, limit=200, max_work=READER_MAX_WORK, **kwargs)
        records = []
        while True:
            result = self.access.query(query)
            records.extend(result.records)
            if result.next_cursor is None:
                return records, result
            query = replace(query, cursor=result.next_cursor)

    def node(self, identity):
        return deepcopy(self._cached_node(identity))

    def _node(self, identity):
        records, _ = self.collect("lookup", identity=identity)
        if records[0]["category"] != "node":
            raise GraphAccessError("invalid-selection", "Select a corpus node for this reader.")
        return records[0]["node"]

    def evidence(self, identities):
        """Resolve distinct claim sources while retaining individually unavailable references."""
        resolved, diagnostics = [], []
        for key in sorted(set(identities)):
            try:
                node = self.node(key)
            except GraphAccessError as exc:
                if exc.code not in {"identity-not-found", "scope-unavailable"}:
                    raise
                diagnostics.extend(exc.diagnostics or [{"code": "reader.evidence-unavailable",
                    "severity": "warning", "owner": "reader", "subject": key,
                    "message": "The evidence reference could not be resolved in this snapshot."}])
                continue
            if node["node_kind"] == "source-reference":
                resolved.append(node)
            else:
                diagnostics.append({"code": "reader.evidence-unavailable", "severity": "warning",
                    "owner": "reader", "subject": key, "message": "Claim evidence must identify a Source Reference."})
        return resolved, ordered_diagnostics(diagnostics)

    def text(self, source, selection):
        query = GraphQuery(self.access.snapshot_id, "content", source=source,
                           selection=selection, content_limit=1048576)
        chunks = []
        while True:
            result = self.access.query(query)
            content = result.records[0]
            if content["total_bytes"] > 4 * 1024 * 1024:
                raise GraphAccessError("content-unavailable", "This document exceeds the reader's 4 MiB display limit.")
            chunks.append(b64decode(content["bytes"]))
            if result.next_cursor is None:
                break
            query = replace(query, cursor=result.next_cursor)
        try:
            return b"".join(chunks).decode("utf-8")
        except UnicodeError as exc:
            raise GraphAccessError("content-unavailable", "This captured file is not UTF-8 text.") from exc


def label(node):
    heading = node.get("heading", {}).get("text")
    try:
        value = plain_heading(heading) if heading else ""
    except ParseLimit:
        value = ""
    if not value:
        title = node.get("content", {}).get("title")
        # Navigation summaries can repeat the raw heading. Repeating a heading
        # with no display text does not provide a usable fallback label.
        value = next((v for v in (node.get("label"), title)
                      if isinstance(v, str) and v.strip() and v != heading), None) or node["id"]
    return structural_label(value) if node.get("node_kind") == "aspect" else value


def source_order(node):
    location = node.get("heading", {}).get("location", node["location"])
    start = location["span"]["start"]
    return location["repository"], location["path"], start["line"], start["column"], node["id"]
