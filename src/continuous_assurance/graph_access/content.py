"""Read explanations and supporting bytes exclusively from the retained capture."""

from base64 import b64encode
from collections import defaultdict
from functools import lru_cache, partial
import re

from ..source_markdown.positions import SourceCoordinates
from ..source_models import FileSelection
from .models import GraphAccessError


def _source_coordinates(files, source):
    content = files[source].content
    coordinates = SourceCoordinates(content.decode("utf-8"))
    byte_lines = [0, *(m.end() for m in re.finditer(rb"\r\n|\r|\n", content))]
    return coordinates, byte_lines


def _span_bounds(source_index, source, first_line, first_column, last_line, last_column):
    coordinates, byte_lines = source_index(source)

    def offset(line, column):
        raw = coordinates.raw_offset({"line": line, "column": column})
        prefix = coordinates.text[coordinates.line_starts[line - 1]:raw]
        return byte_lines[line - 1] + len(prefix.encode("utf-8"))

    start, end = offset(first_line, first_column), offset(last_line, last_column)
    if end < start:
        raise ValueError("Source span ends before it starts.")
    return start, end


class CapturedContent:
    def __init__(self, snapshot, *, nodes=()):
        self.files = {item.source: item for item in snapshot.content}
        self.documents = {FileSelection(**item["source"]): item
                          for item in snapshot.documents}
        self.content_locations = snapshot.content_locations
        # Each instance owns bounded, thread-safe memoization. Binary content
        # never needs text decoding; only requested source spans build indices.
        # Bind the inputs rather than self so caches cannot retain their owner.
        self._source_index = lru_cache(maxsize=32)(partial(_source_coordinates, self.files))
        self._span_offsets = lru_cache(maxsize=256)(partial(_span_bounds, self._source_index))
        # Resolve reading ranges once, before query work begins. Keep offsets
        # into the retained documents, never a separate text copy per identity.
        self._text_offsets = {}
        self.field_locations = {}
        sections = defaultdict(list)
        try:
            for node in nodes:
                if node["node_kind"] == "aspect":
                    for name, section in node["content"].items():
                        location = section["_location"]
                        self.field_locations[node["id"], name] = None
                        sections[FileSelection(location["repository"], location["path"])].append(
                            (node["id"], name, location))
        except (KeyError, TypeError, ValueError, IndexError) as exc:
            raise GraphAccessError("invalid-snapshot", "Retained Aspect field metadata could not be prepared.") from exc
        locations = defaultdict(list)
        for location in self.content_locations.values():
            locations[FileSelection(location["repository"], location["path"])].append(location)
        for source, values in locations.items():
            if source not in self.documents:
                continue
            coordinates = SourceCoordinates(self.documents[source]["text"])
            for location in values:
                try:
                    self._text_offsets[self._text_key(location)] = coordinates.span_offsets(location["span"])
                except (KeyError, ValueError) as exc:
                    raise GraphAccessError("invalid-snapshot", "A source location cannot be resolved in the captured text.") from exc
            if sections[source]:
                self._prepare_fields(source, sections[source], coordinates)

    def _prepare_fields(self, source, sections, coordinates):
        """Prepare raw field bodies once from declarations and document headings.

        A following heading at the same or a lower level ends the body. Nested
        headings remain inside it; quoted, listed, and fenced headings do not
        delimit fields. The owning Aspect supplies the outer bound.
        """
        try:
            headings = [fact for fact in self.documents[source]["facts"]
                        if fact["kind"] == "heading" and fact["document_level"]]
            following, bounds = [], {}
            for heading in reversed(headings):
                while following and following[-1]["level"] > heading["level"]:
                    following.pop()
                end = (coordinates.line_starts[following[-1]["span"]["start"]["line"] - 1]
                       if following else len(coordinates.text))
                finish = heading["span"]["end"]
                # Normalized heading spans usually end at column one of the
                # following line; that position already includes the terminator.
                if finish["column"] == 1:
                    start = coordinates.raw_offset(finish)
                elif finish["line"] < len(coordinates.line_starts):
                    start = coordinates.line_starts[finish["line"]]
                else:
                    start = len(coordinates.text)
                bounds[self._text_key({**source.binding(), "span": heading["span"]})] = start, end
                following.append(heading)
            for identity, name, location in sections:
                start, end = bounds[self._text_key(location)]
                aspect = self.content_locations[identity]
                if (aspect["repository"], aspect["path"]) != (source.repository, source.path):
                    raise ValueError("A field and its Aspect must use the same captured source.")
                aspect_start, aspect_end = self._text_offsets[self._text_key(aspect)]
                end = min(end, aspect_end)
                if not aspect_start <= start <= end:
                    raise ValueError("A field body must lie within its Aspect.")
                extent = {**source.binding(), "span": {
                    "start": coordinates.position(start), "end": coordinates.position(end)}}
                self.field_locations[identity, name] = extent
                self._text_offsets[self._text_key(extent)] = start, end
        except (KeyError, TypeError, ValueError, IndexError) as exc:
            raise GraphAccessError("invalid-snapshot", "A declared field cannot be located in the captured Markdown.") from exc

    def field_extent(self, identity, name):
        """Read a prepared field body; an absent optional field has no text."""
        if (identity, name) not in self.field_locations:
            return "", 0, 0
        location = self.field_locations[identity, name]
        if location is None:
            raise GraphAccessError("content-unavailable", "The declared field's Markdown was not captured in this snapshot.")
        source = FileSelection(location["repository"], location["path"])
        start, end = self._text_offsets[self._text_key(location)]
        return self.documents[source]["text"], start, end

    @staticmethod
    def _text_key(location):
        span = location["span"]
        return (location["repository"], location["path"], span["start"]["line"], span["start"]["column"],
                span["end"]["line"], span["end"]["column"])

    def _bounds(self, source, location):
        if location is None:
            return 0, len(self.files[source].content)
        span = location["span"]
        try:
            return self._span_offsets(source, span["start"]["line"], span["start"]["column"],
                                      span["end"]["line"], span["end"]["column"])
        except (KeyError, ValueError, UnicodeError) as exc:
            raise GraphAccessError("invalid-snapshot", "A source location cannot be resolved in the captured text.") from exc

    def excerpt(self, location):
        source = FileSelection(location["repository"], location["path"])
        start, end = self._bounds(source, location)
        return self.files[source].content[start:end].decode("utf-8")

    def document(self, source, work):
        """Expose captured syntax in authored order without interpreting links."""
        document = self.documents.get(source)
        if document is None:
            raise GraphAccessError("content-unavailable", "No normalized Markdown document was captured for this file.")
        records = []
        for fact in document["facts"]:
            if not work.spend():
                break
            if fact["kind"] in {"heading", "link", "code"}:
                record = {"category": "document-fact", "source": source.binding(), "fact": fact}
                target = work.index.navigation_target(source, fact["target"]) if fact["kind"] == "link" else None
                if target is not None:
                    record["target_identity"] = target
                records.append(record)
        return records

    def read(self, source, location, offset, limit):
        capture = self.files.get(source)
        if capture is None:
            raise GraphAccessError("content-unavailable", "The requested file was not captured in this snapshot.")
        start, end = self._bounds(source, location)
        size = end - start
        if offset and offset >= size:
            raise GraphAccessError("invalid-cursor", "The content continuation is outside this captured excerpt.")
        stop = min(offset + limit, size)
        return {"category": "content", "source": source.binding(), "location": location,
                "roles": sorted(capture.roles), "encoding": "base64",
                "bytes": b64encode(capture.content[start + offset:start + stop]).decode("ascii"),
                "offset": offset, "total_bytes": size}, stop if stop < size else None

    def markdown_extent(self, identity):
        """Return retained text and prepared code-point bounds without scanning."""
        location = self.content_locations.get(identity)
        if location is None:
            raise GraphAccessError("content-unavailable", "No authored Markdown extent was retained for this identity.")
        source = FileSelection(location["repository"], location["path"])
        if source not in self.files or source not in self.documents:
            raise GraphAccessError("content-unavailable", "The identity's Markdown was not captured in this snapshot.")
        try:
            start, end = self._text_offsets[self._text_key(location)]
        except (KeyError, ValueError, UnicodeError) as exc:
            raise GraphAccessError("invalid-snapshot", "A source location cannot be resolved in the captured text.") from exc
        return self.documents[source]["text"], start, end

    def markdown(self, identity, offset, limit):
        """Page prepared reading extents by Unicode code point, preserving raw text."""
        page, next_offset = self._text_page(self.markdown_extent(identity), offset, limit)
        location = self.content_locations[identity]
        return {"category": "markdown", "identity": identity, "location": location, **page}, next_offset

    def definition(self, record, offset, limit):
        """Read only the extent supplied by a qualified registry definition."""
        location = record.get("context_location")
        if location is None:
            raise GraphAccessError("content-unavailable", "No defining context was retained; use the summary or ask the operator to rebuild the snapshot.")
        source = FileSelection(location["repository"], location["path"])
        if source not in self.files or source not in self.documents:
            raise GraphAccessError("content-unavailable", "The requested Markdown was not captured in this snapshot.")
        try:
            coordinates, _ = self._source_index(source)
            start, end = coordinates.span_offsets(location["span"])
        except (KeyError, ValueError, UnicodeError) as exc:
            raise GraphAccessError("invalid-snapshot", "A source location cannot be resolved in the captured text.") from exc
        return self._text_page((coordinates.text, start, end), offset, limit)

    @staticmethod
    def _text_page(extent, offset, limit):
        text, start, end = extent
        size = end - start
        if offset and offset >= size:
            raise GraphAccessError("invalid-cursor", "The Markdown continuation is outside this captured section.")
        stop = min(offset + limit, size)
        return {"text": text[start + offset:start + stop],
                "offset": offset, "total_characters": size}, stop if stop < size else None
