"""Capture an area's explanation files and retain their authored navigation.

The area directory and named shared views determine graph availability. Markdown
links supply display labels and reading context, never catalog membership.
"""

from functools import lru_cache
from pathlib import PurePosixPath
import posixpath
from threading import RLock
from urllib.parse import unquote, urlsplit

from continuous_assurance.repository_files import InputError, LocalFiles, AREA_REPOSITORY, checked_path
from continuous_assurance.source_markdown import parse_document
from continuous_assurance.source_models import CapturedFile, FileSelection
from continuous_assurance._tools.visualizers.mermaid.kinds import diagram_kind
from ..continuous_assurance.reading_markdown import plain_heading


SHARED_GRAPHS = ("artifact-topology", "facet-traceability")
SHARED_FILES = {f"../{name}.{suffix}" for name in SHARED_GRAPHS for suffix in ("md", "mmd")}
SHARED_FILES.update({"../README.md", "../discovery-and-review.md"})


class ExplanationGraphError(ValueError):
    """The requested area or explanation cannot be read within its package."""


def fault(code, message):
    return {"code": code, "message": str(message)}


class AreaExplanations:
    def __init__(self, root, area_id, package, shared_profile):
        self.root = root
        self.area_id = area_id
        self.prefix = package + "/"
        self.shared_files = SHARED_FILES | ({f"../{shared_profile}"} if shared_profile else set())
        self._captured = {}
        self._parsed = lru_cache(maxsize=8)(parse_document)
        self._lock = RLock()

    def repository_path(self, path):
        if path in self.shared_files:
            return path.removeprefix("../")
        checked_path(path)
        return self.prefix + path

    def read(self, path):
        """Retain successful reads; failed acquisition remains retryable."""
        with self._lock:
            if path in self._captured:
                return self._captured[path]
            try:
                selected = self.repository_path(path)
                # Each uncached read is an independent acquisition. Failed
                # attempts must not consume another request's capture budget.
                resolved, content, _ = LocalFiles(AREA_REPOSITORY, self.root).read(selected)
                if path in self.shared_files and resolved != selected:
                    raise ExplanationGraphError("Shared explanations must not redirect through symbolic links.")
                if path not in self.shared_files and not resolved.startswith(self.prefix):
                    raise ExplanationGraphError("The explanation resolves outside its Semantic Area.")
                content.decode("utf-8")
            except (InputError, UnicodeError) as exc:
                raise ExplanationGraphError(str(exc)) from exc
            captured = CapturedFile(FileSelection(AREA_REPOSITORY, selected), content)
            self._captured[path] = captured
            return captured

    def markdown(self, path):
        if PurePosixPath(path).suffix != ".md":
            raise ExplanationGraphError("Supporting explanations must be Markdown files.")
        return self._parsed(self.read(path))

    def resolve_path(self, base, target):
        """Resolve a repository path; the caller selects an allowed owning area."""
        try:
            parsed = urlsplit(target)
            if parsed.scheme or parsed.netloc or parsed.query:
                return None
            path = unquote(parsed.path)
            if path.startswith("/"):
                return None
            base = self.repository_path(base)
            path = posixpath.normpath(posixpath.join(posixpath.dirname(base), path)) if path else base
            checked_path(path)
            return path, unquote(parsed.fragment)
        except (ValueError, InputError):
            return None

    def catalog(self):
        directory = self.root / self.prefix / "explanations"
        graphs, diagnostics, paths = [], [], []
        if directory.exists() or directory.is_symlink():
            try:
                if not directory.is_dir():
                    raise ValueError("The explanations path is not a directory.")
                directory.resolve(strict=True).relative_to((self.root / self.prefix).resolve(strict=True))
                # Do not enumerate a directory that redirects discovery to another package.
                (self.root / self.prefix).resolve(strict=True).relative_to(self.root)
                paths = sorted(directory.rglob("*.mmd"))
            except (OSError, ValueError, RuntimeError) as exc:
                diagnostics.append(fault("design-explorer.graph-catalog-unavailable", exc))
        for path in paths:
            relative = path.relative_to(self.root / self.prefix).as_posix()
            identity = PurePosixPath(relative).relative_to("explanations").with_suffix("").as_posix()
            graphs.append(self._graph(identity, relative))
        for name in SHARED_GRAPHS:
            relative = f"../{name}.mmd"
            path = self.root / self.repository_path(relative)
            if path.exists() or path.is_symlink():
                # A parent-relative ID cannot collide with a local graph,
                # including one nested beneath the explanations directory.
                graphs.append(self._graph(f"../{name}", relative))
        common = {"../artifact-topology": (0, "Artifact topology"),
                  "../facet-traceability": (1, "Cross-Perspective Facets"),
                  "facet-traceability": (2, "Facet traceability"),
                  "aspect-traceability": (3, "Aspect traceability")}
        for item in graphs:
            item["group"] = "overview" if item["id"] in common else "area-specific"
            if item["id"] in common:
                item["label"] = common[item["id"]][1]
        index_path = "explanations/main.md"
        index = self.root / self.prefix / index_path
        if not diagnostics and (index.exists() or index.is_symlink()):
            try:
                self._describe(graphs, self.markdown(index_path), index_path)
            except (ExplanationGraphError, ValueError) as exc:
                diagnostics.append(fault("design-explorer.graph-index-unavailable", exc))
        graphs.sort(key=lambda item: (common.get(item["id"], (4,))[0], item["label"].casefold(), item["id"]))
        return graphs, diagnostics

    def _graph(self, identity, relative):
        item = {"id": identity, "path": relative,
                "label": PurePosixPath(relative).stem.replace("-", " ").replace("_", " ").capitalize(),
                "question": "", "basis": [], "diagnostics": []}
        try:
            text = self.read(relative).content.decode("utf-8")
            item["kind"] = diagram_kind(text)
            item["question"] = next((line.split(":", 1)[1].strip() for line in text.splitlines()
                                     if line.startswith("%% Question:")), "")
        except ExplanationGraphError as exc:
            item["kind"] = "unknown"
            item["diagnostics"].append(fault("design-explorer.graph-source-unavailable", exc))
        return item

    def _describe(self, graphs, document, base):
        by_path = {self.repository_path(item["path"]): item for item in graphs}
        links = [f for f in document["facts"] if f["kind"] == "link"]
        described = set()

        def cell_links(cell):
            def position(value):
                return value["line"], value["column"]
            start, end = position(cell["span"]["start"]), position(cell["span"]["end"])
            return [link for link in links
                    if start <= position(link["span"]["start"])
                    and position(link["span"]["end"]) <= end]

        for table in (f for f in document["facts"] if f["kind"] == "table"):
            for row in table["rows"]:
                cells = row["cells"]
                if len(cells) < 2:
                    continue
                # A view row names its graph in the first cell. Reading-route
                # prose and links in other cells cannot redefine that graph.
                for link in cell_links(cells[0]):
                    resolved = self.resolve_path(base, link["target"])
                    if not resolved or resolved[0] not in by_path or resolved[0] in described:
                        continue
                    item = by_path[resolved[0]]
                    described.add(resolved[0])
                    item["label"] = plain_heading(link["label"]) or item["label"]
                    item["question"] = plain_heading(cells[1]["text"])
                    item["basis"] = [{"label": plain_heading(other["label"]), "target": other["target"], "base": base}
                                     for cell in cells[2:] for other in cell_links(cell)]
