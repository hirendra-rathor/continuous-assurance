"""Page-shaped corpus readers composed from shared snapshots and Graph Access."""

import logging
from copy import deepcopy
from collections import OrderedDict
from concurrent.futures import Future
from threading import RLock

from continuous_assurance.source_models import FileSelection
from continuous_assurance.graph_access import GraphAccess, GraphAccessError, GraphSelection
from continuous_assurance.diagnostics import ordered_diagnostics
from continuous_assurance.semantic_areas.service import resolve_definition
from ...labels import structural_label
from ...navigation import semantic_area_sort_key
from .reading_content import ReadingContent, page_href
from .reading_queries import ReadingQueries, label, source_order
from .connected import ConnectedViews
from .system_map import SystemMap


LOGGER = logging.getLogger(__name__)


READING_ROUTES = {
    "/api/design-explorer/continuous-assurance/perspective": ("perspective", "perspective_id"),
    "/api/design-explorer/continuous-assurance/facet": ("facet", "facet_id"),
    "/api/design-explorer/continuous-assurance/source-document": ("source_document", "source_document_id"),
    "/api/design-explorer/continuous-assurance/diagram": ("diagram", "diagram_id"),
}


class CorpusReader:
    """Retain query and presentation state only for the owning snapshot lifetime.

    The store deduplicates construction. Page composition runs outside the cache
    lock; concurrent requests for one page share a future. Content handles have
    their own short critical sections. No method reads the corpus checkout.
    """

    def __init__(self, snapshot, access=None, *, tooling_root, mmdc=None, workspace=None, content_roots=()):
        self.id = snapshot.id
        self._workspace = deepcopy(workspace)
        self._overview_lock, self._overview = RLock(), None
        access = access or GraphAccess(snapshot, tooling_root=tooling_root)
        if access.snapshot_id != snapshot.id:
            raise GraphAccessError("snapshot-mismatch", "Reader and Graph Access must use the same snapshot.")
        self.queries = ReadingQueries(access)
        self.definitions = snapshot.definitions
        self.content = ReadingContent(self.queries, definitions=snapshot.definitions["definitions"], mmdc=mmdc,
                                      content_roots=content_roots)
        description = access.describe()
        self.availability = description["perspectives"]
        self.provenance = description["provenance"]
        self._lock, self._pages, self._pending = RLock(), OrderedDict(), {}
        self.connected = ConnectedViews(self, tooling_root)
        self.system_map = SystemMap(self, snapshot.definitions)

    def reference(self, node):
        result = {"id": node["id"], "label": label(node)}
        if node["node_kind"] in {"perspective", "facet"}:
            kind = node["node_kind"]
            result["href"] = page_href(kind, self.id, **{kind + "_id": node["id"]})
        elif node["node_kind"] == "aspect":
            result["href"] = page_href("facet", self.id, facet_id=node["owner"]) + f"#line-{node['heading']['location']['span']['start']['line']}"
        return result

    def overview(self):
        # Navigation is immutable for this reader. Failures leave it retryable.
        with self._overview_lock:
            if self._overview is None:
                self._overview = self._build_overview()
            return deepcopy(self._overview)

    def _build_overview(self):
        result = []
        for scope in self.availability:
            if scope["available"]:
                node = self.queries.node(scope["perspective"])
                result.append({**self.reference(node), **self._publication_context(node)})
        return sorted(result, key=lambda item: semantic_area_sort_key(item["area_id"]))

    def _publication_context(self, node):
        values = node["content"]
        return {
            "system": self.reference(self.queries.node(values["system"])),
            "area_id": values["semantic_area"],
            "version": values["version"],
        }

    def _base(self, view, identity, title, perspective):
        node = self.queries.node(perspective)
        result = {
            "kind": "continuous-assurance-reading", "snapshot_id": self.id,
            "view": view, "id": identity, "label": title, "complete": True, "diagnostics": [],
            "context": {
                "perspective": self.reference(node), **self._publication_context(node),
                "provenance": self.provenance,
            },
        }
        if self._workspace is not None:
            result["workspace"] = deepcopy(self._workspace)
        try:
            result["navigation"] = self.overview()
        except Exception:
            LOGGER.exception("Could not compose navigation for snapshot %s", self.id)
            # Other available scopes must not prevent reading this page.
            result["navigation_diagnostics"] = [{
                "code": "reader.navigation-unavailable",
                "message": "Perspective navigation could not be loaded. Return to the overview and reload the model to retry.",
            }]
        return result

    def get(self, operation, identity):
        key = operation, identity
        with self._lock:
            value = self._pages.get(key)
            if value is not None:
                self._pages.move_to_end(key)
                pending, owner = None, False
            else:
                pending = self._pending.get(key)
                owner = pending is None
                if owner:
                    pending = Future()
                    self._pending[key] = pending
        if owner:
            try:
                value = getattr(self, "_" + operation)(identity)
                cacheable = operation != "diagram" or not value["diagram"]["diagnostics"]
            except BaseException as exc:
                with self._lock:
                    self._pending.pop(key, None)
                    pending.set_exception(exc if isinstance(exc, Exception) else
                        GraphAccessError("content-unavailable", "Page composition was interrupted; retry the request."))
                raise
            with self._lock:
                if cacheable:
                    self._pages[key] = value
                    if len(self._pages) > 32:
                        self._pages.popitem(last=False)
                self._pending.pop(key, None)
                pending.set_result(value)
        elif pending is not None:
            value = pending.result()
        return deepcopy(value)

    def _perspective(self, identity):
        node = self.queries.node(identity)
        if node["node_kind"] != "perspective":
            raise GraphAccessError("invalid-selection", "Select a Perspective for this page.")
        result = self._base("perspective", identity, label(node), identity)
        records, coverage = self.queries.collect("containment", identity=identity)
        aspects, aspect_coverage = self.queries.collect("select", selection=GraphSelection(perspective=identity, node_kind="aspect"))
        definition, definition_errors = resolve_definition(
            self.definitions, node["content"]["semantic_area"], version=node["content"]["version"])
        kinds = {kind["id"]: kind for kind in definition["facet_kinds"]} if definition else {}
        groups = {}
        for facet in sorted((r["node"] for r in records), key=source_order):
            kind = facet["facet_kind"]
            group = groups.setdefault(kind, {"id": kind,
                "label": kinds[kind]["label"] if kind in kinds else structural_label(kind.split(":", 1)[-1]), "facets": []})
            children = sorted((r["node"] for r in aspects if r["node"].get("owner") == facet["id"]), key=source_order)
            group["facets"].append({**self.reference(facet), "aspects": [self.reference(a) for a in children]})
        result["groups"] = [groups[kind] for kind in kinds if kind in groups] + [group for kind, group in groups.items() if kind not in kinds]
        result["complete"] = coverage.complete and aspect_coverage.complete and definition is not None
        result["diagnostics"] = ordered_diagnostics([*coverage.diagnostics, *aspect_coverage.diagnostics, *definition_errors])
        result["order"] = ("Defined Facet kinds follow definition order; undeclared kinds follow captured path order. "
                           "Facet files use captured path order; Aspects and nested sections use authored source position.")
        self.connected.decorate(result, identity)
        return result

    def _facet(self, identity):
        node = self.queries.node(identity)
        if node["node_kind"] != "facet":
            raise GraphAccessError("invalid-selection", "Select a Facet for this page.")
        result = self._base("facet", identity, label(node), node["owner"])
        result["facet_kind"] = node["facet_kind"]
        result["source_location"] = node["location"]
        source = FileSelection(node["location"]["repository"], node["location"]["path"])
        records, coverage = self.queries.collect("containment", identity=identity, detail="full")
        aspects = sorted((r["node"] for r in records), key=source_order)
        result["article"] = self.content.article(source, node["owner"], aspects=aspects)
        result["aspects"] = []
        for aspect in aspects:
            evidence = [self.queries.node(e) for e in aspect.get("evidence", [])]
            result["aspects"].append({**self.reference(aspect), "aspect_kind": aspect["aspect_kind"],
                "source_location": aspect["location"], "evidence": evidence})
        connections, connection_coverage = self.queries.collect("connections", identity=identity, direction="both",
            categories=("relationship-claim", "content-reference"))
        result["connections"] = connections
        result["endpoints"], result["evidence"], diagnostics = self.connected.references(connections)
        result["complete"] = coverage.complete and connection_coverage.complete and not diagnostics
        result["diagnostics"] = ordered_diagnostics([*coverage.diagnostics, *connection_coverage.diagnostics, *diagnostics])
        self.connected.decorate(result, identity)
        for aspect in result["aspects"]:
            aspect["connections_href"] = self.connected.href(aspect["id"])
        return result

    def _source_document(self, identity):
        handle = self.content.target(identity)
        result = self._base("source-document", identity, handle.source.path.rsplit("/", 1)[-1], handle.perspective)
        result["source_file"] = handle.source.binding()
        result["article"] = self.content.article(handle.source, handle.perspective)
        return result

    def _diagram(self, identity):
        handle = self.content.target(identity)
        result = self._base("diagram", identity, handle.source.path.rsplit("/", 1)[-1], handle.perspective)
        result["diagram"] = {**self.content.diagram(handle), "source_file": handle.source.binding()}
        return result
