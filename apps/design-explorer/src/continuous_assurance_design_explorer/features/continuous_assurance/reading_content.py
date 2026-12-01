"""Render captured reading content and resolve snapshot-scoped navigation handles.

Graph Access supplies syntax, identities, and bytes. This adapter performs only
presentation: it never decodes declarations or interprets relationship meaning.
"""

from dataclasses import dataclass
from pathlib import PurePosixPath
from threading import RLock
import json
import posixpath
from urllib.parse import unquote, urlencode, urlsplit
from uuid import uuid4

from continuous_assurance.source_models import FileSelection
from continuous_assurance.source_markdown.parser import ParseLimit
from continuous_assurance.graph_access import GraphAccessError, GraphSelection
from continuous_assurance._tools.visualizers.mermaid.svg_adapter import adapt_render_only_svg, render_mermaid_source
from continuous_assurance._tools.visualizers.mermaid.errors import MermaidRenderError
from .rendering import render_sanitized_text
from .reading_markdown import ArticleRenderError, article_labels, heading_anchors, plain_heading, render_article


def page_href(view, snapshot_id, **selection):
    return f"/continuous-assurance/{view}/?" + urlencode({"snapshot_id": snapshot_id, **selection})


def safe_external(target):
    if any(ord(c) < 32 or ord(c) == 127 for c in target):
        return False
    try:
        parsed = urlsplit(target)
        return parsed.scheme.lower() in {"http", "https", "mailto"} and not parsed.username and not parsed.password
    except ValueError:
        return False


@dataclass(frozen=True)
class ContentHandle:
    perspective: str
    source: FileSelection
    # A fact ID selects one captured Mermaid fence. None selects the whole file.
    fact: str | None = None


class ReadingContent:
    def __init__(self, queries, *, definitions=(), mmdc=None, content_roots=()):
        self.queries, self.mmdc = queries, mmdc
        self.content_roots = content_roots
        self.aspect_fields = {
            aspect["id"]: aspect["fields"]
            for area in definitions for facet in area["facet_kinds"] for aspect in facet["aspects"]
        }
        self.handles, self.identities = {}, {}
        self._facet_paths = None
        self._lock = RLock()

    def handle(self, value):
        with self._lock:
            if value not in self.identities:
                identity = str(uuid4())
                self.identities[value] = identity
                self.handles[identity] = value
            return self.identities[value]

    def target(self, identity):
        try:
            with self._lock:
                return self.handles[identity]
        except KeyError as exc:
            raise GraphAccessError("identity-not-found", "This document or diagram handle is not part of the active reader.") from exc

    def _facets(self):
        with self._lock:
            if self._facet_paths is not None:
                return self._facet_paths
        records, _ = self.queries.collect("select", selection=GraphSelection(node_kind="facet"))
        paths = {(r["node"]["location"]["repository"], r["node"]["location"]["path"]): r["node"] for r in records}
        with self._lock:
            if self._facet_paths is None:
                self._facet_paths = paths
            return self._facet_paths

    def metadata(self, source, perspective):
        records, result = self.queries.collect("document", source=source,
            selection=GraphSelection(perspective=perspective))
        if not result.complete:
            raise GraphAccessError("content-unavailable", "Document metadata exceeded the bounded query; its outline cannot be rendered completely.")
        return [{**r["fact"], **({"target_identity": r["target_identity"]} if "target_identity" in r else {})} for r in records]

    def link(self, target, source, perspective):
        if safe_external(target):
            return target
        if any(ord(c) < 32 or ord(c) == 127 for c in target):
            raise GraphAccessError("invalid-selection", "The link contains control characters.")
        try:
            parsed = urlsplit(target)
        except ValueError as exc:
            raise GraphAccessError("invalid-selection", "The link destination is malformed.") from exc
        if parsed.scheme or parsed.netloc or parsed.query or "\\" in target:
            raise GraphAccessError("invalid-selection", "The link destination is not supported by the reader.")
        path = unquote(parsed.path)
        if path.startswith("/"):
            raise GraphAccessError("invalid-selection", "Local links must be relative to their captured document.")
        path = posixpath.normpath(posixpath.join(str(PurePosixPath(source.path).parent), path)) if path else source.path
        if path == ".." or path.startswith("../") or "\\" in path:
            raise GraphAccessError("invalid-selection", "The link leaves the captured repository.")
        destination = FileSelection(source.repository, path)
        facet = self._facets().get((source.repository, path))
        owner = facet["owner"] if facet else perspective
        # A capture must be displayable, not merely present, before it gets a link.
        self.queries.check_text(destination, GraphSelection(perspective=owner))
        anchor = ""
        if parsed.fragment:
            fragment = unquote(parsed.fragment)
            facts = self.metadata(destination, owner)
            anchors = heading_anchors(facts)
            line = anchors.get(fragment)
            if line is None:
                raise GraphAccessError("content-unavailable", "The link's heading is not present in the captured document.")
            anchor = f"#line-{line}"
        if facet:
            return page_href("facet", self.queries.access.snapshot_id, facet_id=facet["id"]) + anchor
        view = "diagram" if path.endswith(".mmd") else "source-document"
        identity = self.handle(ContentHandle(owner, destination))
        parameter = "diagram_id" if view == "diagram" else "source_document_id"
        return page_href(view, self.queries.access.snapshot_id, **{parameter: identity}) + anchor

    def article(self, source, perspective, *, aspects=()):
        selection = GraphSelection(perspective=perspective)
        text = self.queries.text(source, selection)
        diagnostics, facts, links, diagrams = [], [], [], []
        if not source.path.endswith(".md"):
            return {"html": render_sanitized_text(text), "outline": [], "links": [], "diagrams": [], "diagnostics": []}
        try:
            facts = self.metadata(source, perspective)
        except GraphAccessError as exc:
            if exc.code != "content-unavailable":
                raise
            return {"html": render_sanitized_text(text), "outline": [], "links": [], "diagrams": [],
                    "diagnostics": [{"code": "reader.render-unavailable", "message": str(exc)}]}
        resolved, link_metadata = {}, {}
        for fact in facts:
            location = {**source.binding(), "span": fact["span"]}
            if fact["kind"] == "link":
                target = fact["target"]
                try:
                    if "target_identity" in fact:
                        node = self.queries.node(fact["target_identity"])
                        href = self.identity_link(node, perspective)
                        content = node.get("content", {})
                        if node["node_kind"] == "source-reference" and content.get("source") == "local-files":
                            link_metadata[target] = json.dumps({key: content[key]
                                for key in ("source", "repository", "path", "lines") if key in content})
                    else:
                        href = self.link(target, source, perspective)
                    resolved[target] = href
                    if href:
                        links.append({"label": fact["label"] or target, "target": target, "href": href, "source_location": location})
                except GraphAccessError as exc:
                    diagnostics.append({"code": "reader.link-unavailable", "message": f"{target}: {exc}", "source_location": location})
                    resolved[target] = None
            elif fact["kind"] == "code" and fact["info"].split()[:1] == ["mermaid"]:
                identity = self.handle(ContentHandle(perspective, source, fact["id"]))
                diagrams.append({"id": identity, "label": f"Diagram at line {fact['span']['start']['line']}",
                    "href": page_href("diagram", self.queries.access.snapshot_id, diagram_id=identity), "source_location": location})
        headings = [f for f in facts if f["kind"] == "heading"]
        labels, choices = article_labels(aspects, headings, self.aspect_fields)

        def image_link(target):
            try:
                return self.link(target, source, perspective)
            except GraphAccessError as exc:
                diagnostics.append({"code": "reader.link-unavailable", "message": f"{target}: {exc}"})
                return None

        try:
            html, matched, incomplete = render_article(text, headings, lambda target: resolved.get(target),
                labels=labels, choices=choices, link_metadata=link_metadata, image_resolver=image_link)
        except (ArticleRenderError, ParseLimit) as exc:
            diagnostics.append({"code": "reader.render-unavailable", "message": str(exc)})
            return {"html": render_sanitized_text(text), "outline": [], "links": [], "diagrams": [],
                    "diagnostics": diagnostics}
        if incomplete:
            diagnostics.append({"code": "reader.render-unavailable",
                "message": "Some captured headings could not be anchored; their article text remains available."})
        outline, ancestors = [], []
        for fact in headings:
            if not fact["document_level"]:
                continue
            while ancestors and ancestors[-1]["level"] >= fact["level"]:
                ancestors.pop()
            # Keep missing parents in the stack so their children cannot become
            # children of an earlier section or be promoted to a new root.
            if all(f["span"]["start"]["line"] in matched for f in [*ancestors, fact]):
                outline.append({"label": labels.get(fact["span"]["start"]["line"], plain_heading(fact["text"])), "level": fact["level"],
                    "anchor": f"line-{fact['span']['start']['line']}",
                    "source_location": {**source.binding(), "span": fact["span"]}})
            ancestors.append(fact)
        return {"html": html, "outline": outline, "links": links, "diagrams": diagrams, "diagnostics": diagnostics}

    def identity_link(self, node, perspective):
        kind = node["node_kind"]
        if kind == "aspect":
            return page_href("facet", self.queries.access.snapshot_id, facet_id=node["owner"]) + f"#line-{node['heading']['location']['span']['start']['line']}"
        if kind in {"facet", "perspective"}:
            return page_href(kind, self.queries.access.snapshot_id, **{kind + "_id": node["id"]})
        content = node.get("content", {})
        if kind == "source-reference" and content.get("source") == "local-files":
            return None
        uri = content.get("uri")
        if uri and safe_external(uri):
            return uri
        source = FileSelection(node["location"]["repository"], node["location"]["path"])
        self.queries.check_text(source, GraphSelection(perspective=perspective))
        handle = self.handle(ContentHandle(perspective, source))
        return page_href("source-document", self.queries.access.snapshot_id, source_document_id=handle)

    def diagram(self, handle):
        selection = GraphSelection(perspective=handle.perspective)
        if handle.fact is None:
            source = self.queries.text(handle.source, selection)
        else:
            fact = next((f for f in self.metadata(handle.source, handle.perspective) if f["id"] == handle.fact), None)
            if fact is None or fact["kind"] != "code" or fact["info"].split()[:1] != ["mermaid"]:
                raise GraphAccessError("content-unavailable", "The captured Mermaid block is unavailable.")
            source = fact["text"]
        try:
            svg = render_mermaid_source(source, self.mmdc, self.content_roots)
            rendering = adapt_render_only_svg(svg, source=source, repo_path=handle.source.path)
            return {"source": source, "svg": rendering["svg"], "diagnostics": []}
        except MermaidRenderError as exc:
            return {"source": source, "svg": None, "diagnostics": [
                {"code": "reader.diagram-unavailable", "message": str(exc)}]}
