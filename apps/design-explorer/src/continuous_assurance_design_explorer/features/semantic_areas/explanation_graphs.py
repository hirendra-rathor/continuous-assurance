"""Present reusable explanation graphs through the shared Mermaid canvas.

This adapter supplies area-scoped navigation and safe supporting articles. It
does not interpret graph arrows as registered predicates or corpus claims.
"""

from copy import deepcopy
from functools import lru_cache
from pathlib import PurePosixPath
from threading import RLock
from urllib.parse import urlencode, quote
import xml.etree.ElementTree as ET

from continuous_assurance._tools.visualizers.mermaid.adapter import adapt_diagram
from continuous_assurance._tools.visualizers.mermaid.svg_adapter import render_mermaid_source
from continuous_assurance._tools.visualizers.mermaid.errors import MermaidRenderError
from continuous_assurance.source_markdown.parser import ParseLimit
from ..continuous_assurance.reading_content import safe_external
from ..continuous_assurance.reading_markdown import ArticleRenderError, heading_anchors, plain_heading, render_article
from ..continuous_assurance.rendering import render_sanitized_text
from .explanation_sources import AreaExplanations, ExplanationGraphError, fault


class ExplanationGraphs:
    def __init__(self, config, *, mmdc=None):
        self.config, self.mmdc = config, mmdc
        self._areas, self._catalogs = {}, {}
        self._building = {}
        self._adapt = lru_cache(maxsize=32)(self._adapt_graph)
        self._lock = RLock()

    def _area(self, area_id):
        selected = next((area for area in self.config.definition_catalog.sources.areas if area.id == area_id), None)
        if selected is None:
            raise ExplanationGraphError("The selected Semantic Area is unavailable.")
        with self._lock:
            if area_id not in self._areas:
                self._areas[area_id] = AreaExplanations(
                    self.config.semantic_area_root, area_id, str(PurePosixPath(selected.manifest.path).parent),
                    selected.definition.get("shared_profile", {}).get("path"),
                )
            return self._areas[area_id]

    @staticmethod
    def href(area_id, graph_id=None, document=None, fragment=""):
        query = {"view": "graphs"}
        if graph_id:
            query["graph"] = graph_id
        if document:
            query["document"] = document
        return f"/semantic-areas/{area_id}/?{urlencode(query)}" + ("#" + quote(fragment) if fragment else "")

    def catalog(self, area_id):
        area = self._area(area_id)
        with self._lock:
            if area_id in self._catalogs:
                return deepcopy(self._catalogs[area_id])
            graphs, diagnostics = area.catalog()
            self._building[area_id] = graphs
            try:
                for graph in graphs:
                    graph["href"] = self.href(area_id, graph["id"])
                    basis_links = []
                    for basis in graph["basis"]:
                        link = self._link(area, graph["id"], basis["base"], basis["target"], basis["label"], graphs)
                        if link:
                            basis_links.append(link)
                        else:
                            graph["diagnostics"].append(self._unavailable_link(basis["target"]))
                    graph["basis"] = basis_links
            finally:
                del self._building[area_id]
            metadata = self.config.definition_catalog.describe(area_id)
            result = {"area_id": area_id, "version": metadata["version"],
                      "graphs": graphs, "diagnostics": diagnostics}
            if not diagnostics and not any(item["diagnostics"] for item in graphs):
                self._catalogs[area_id] = result
            return deepcopy(result)

    def _graphs_for_links(self, area_id):
        with self._lock:
            # Reciprocal basis links need only the discovered IDs and paths,
            # not a recursive rebuild of the catalog currently being completed.
            if area_id in self._building:
                return self._building[area_id]
            return self.catalog(area_id)["graphs"]

    def diagram(self, area_id, graph_id):
        area = self._area(area_id)
        graphs = self.catalog(area_id)["graphs"]
        graph = next((item for item in graphs if item["id"] == graph_id), None)
        if graph is None:
            raise ExplanationGraphError("The selected graph is not in this area's explanations directory.")
        result = {**graph, "area_id": area_id, "diagram": None, "source": "", "node_links": []}
        try:
            source = area.read(graph["path"]).content.decode("utf-8")
            result["source"] = source
            diagram, targets = self._adapt(area, graph["path"], source, graph["label"], graph["kind"])
            result["diagram"] = deepcopy(diagram)
            result["diagnostics"] = list(graph["diagnostics"])
            for node_id, target, label in targets:
                link = self._link(area, graph_id, graph["path"], target, label, graphs)
                if link:
                    result["node_links"].append({"node_id": node_id, **link})
                else:
                    result["diagnostics"].append(self._unavailable_link(target))
        except (ExplanationGraphError, MermaidRenderError) as exc:
            result["diagnostics"] = [fault("design-explorer.graph-unavailable", exc)]
        return result

    def _adapt_graph(self, area, path, source, label, kind):
        svg = render_mermaid_source(source, self.mmdc, self.config.content_roots)
        diagram = adapt_diagram(source=source, rendered_svg=svg, repo_path=area.repository_path(path),
                                label=label, kind=kind)
        by_dom = {node["dom_id"]: node["id"] for node in diagram["graph"]["nodes"]}
        targets = []
        for anchor in ET.fromstring(svg).iter():
            if anchor.tag.rsplit("}", 1)[-1] != "a":
                continue
            target = anchor.get("href") or anchor.get("{http://www.w3.org/1999/xlink}href")
            node = next((child for child in anchor.iter() if child.get("id") in by_dom), None)
            if node is not None and target:
                targets.append((by_dom[node.get("id")], target, node.get("title") or "Read explanation"))
        return diagram, tuple(targets)

    @staticmethod
    def _unavailable_link(target):
        return fault("design-explorer.explanation-link-unavailable", f"This link is unavailable: {target}")

    def _link(self, area, graph_id, base, target, label, graphs):
        if safe_external(target):
            return {"label": label, "href": target}
        resolved = area.resolve_path(base, target)
        if not resolved:
            return None
        repository_path, fragment = resolved
        path = f"../{repository_path}"
        shared = path in area.shared_files
        if not shared:
            owner = next((source.id for source in self.config.definition_catalog.sources.areas
                          if repository_path.startswith(str(PurePosixPath(source.manifest.path).parent) + "/")), None)
            if owner is None:
                return None
            if owner != area.area_id:
                area = self._area(owner)
                graph_id = None
                graphs = None
            path = repository_path.removeprefix(area.prefix)
        suffix = PurePosixPath(path).suffix
        identity = None
        if suffix == ".mmd":
            if shared:
                identity = PurePosixPath(path).with_suffix("").as_posix()
            elif path.startswith("explanations/"):
                identity = PurePosixPath(path).relative_to("explanations").with_suffix("").as_posix()
            else:
                return None
            if graphs is None:
                graphs = self._graphs_for_links(area.area_id)
            if not any(item["id"] == identity and item["path"] == path for item in graphs):
                return None
        elif suffix != ".md":
            return None
        # Read now so symlinks and missing targets never become misleading links.
        try:
            area.read(path)
        except ExplanationGraphError:
            return None
        if identity:
            return {"label": label, "href": self.href(area.area_id, identity)}
        return {"label": label, "href": self.href(area.area_id, graph_id, path, fragment)}

    def document(self, area_id, path, graph_id=None):
        area = self._area(area_id)
        fallback_label = PurePosixPath(path).name
        try:
            document = area.markdown(path)
        except ParseLimit as exc:
            return {"area_id": area_id, "path": path, "label": fallback_label,
                    "html": render_sanitized_text(area.read(path).content.decode("utf-8")), "anchors": {},
                    "diagnostics": [fault("design-explorer.explanation-render-unavailable", exc)]}
        headings = [f for f in document["facts"] if f["kind"] == "heading"]
        diagnostics = []
        graphs = self.catalog(area_id)["graphs"]

        def resolve(target):
            link = self._link(area, graph_id, path, target, target, graphs)
            if link:
                return link["href"]
            diagnostics.append(self._unavailable_link(target))
            return None

        try:
            html, matched, mismatch = render_article(document["text"], headings, resolve)
        except (ArticleRenderError, ParseLimit) as exc:
            html, matched, mismatch = render_sanitized_text(document["text"]), set(), False
            diagnostics.append(fault("design-explorer.explanation-render-unavailable", exc))
        if mismatch:
            diagnostics.append(fault("design-explorer.explanation-anchor-unavailable", "Some headings could not be anchored."))
        return {"area_id": area_id, "path": path,
                "label": (plain_heading(headings[0]["text"]) if headings else "") or fallback_label,
                "html": html, "anchors": {slug: f"line-{line}" for slug, line in heading_anchors(headings).items() if line in matched},
                "diagnostics": diagnostics}
