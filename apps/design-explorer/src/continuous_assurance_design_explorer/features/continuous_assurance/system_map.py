"""Discover captured map subjects and claims with canonical endpoint ownership.

The map adapts captured nodes and claims. It does not derive Perspective
dependencies from claims or interpret corpus Markdown.
"""

from copy import deepcopy
from functools import cached_property
from threading import Lock

from continuous_assurance.semantic_areas.service import resolve_definition
from continuous_assurance.graph_access import GraphAccessError, GraphQuery, GraphSelection
from continuous_assurance.diagnostics import ordered_diagnostics
from ...navigation import semantic_area_order
from ...labels import structural_label
from .reading_content import safe_external
from .reading_queries import READER_MAX_WORK, source_order

MAP_ROUTE = "/api/design-explorer/continuous-assurance/system-map"


def classification_fields(aspect):
    """Expose scalar and list choices declared by the governing profile."""
    return [{"name": field["name"], "label": structural_label(field["label"]), "values": field["values"]}
            for field in aspect.get("fields", ())
            if field["type"] in {"string", "strings"} and field.get("values")]


class SystemMap:
    def __init__(self, reader, definitions):
        self.reader = reader
        self.definitions = definitions
        self._overview_lock = Lock()

    @cached_property
    def fields_by_release(self):
        fields = {}
        for area in self.definitions["definitions"]:
            for kind in area["facet_kinds"]:
                for aspect in kind["aspects"]:
                    choices = classification_fields(aspect)
                    if choices:
                        fields[area["id"], area["version"], aspect["id"]] = choices
        return fields

    def facet_kind(self, kind, perspective):
        aspects = []
        for aspect in kind["aspects"]:
            entry = {"id": aspect["id"], "label": structural_label(aspect["label"]), "required": aspect["required"]}
            fields = self.fields_by_release.get((perspective["area_id"], perspective["version"], aspect["id"]))
            if fields:
                entry["classification_fields"] = fields
            aspects.append(entry)
        return {"id": kind["id"], "perspective": perspective["id"], "label": kind["label"],
                "source_location": kind["location"], "aspects": aspects}

    def node(self, identity, node=None, *, fields=()):
        node = node if node is not None else self.reader.queries.node(identity)
        kind = node["node_kind"]
        if kind not in {"perspective", "facet", "aspect"}:
            raise GraphAccessError("invalid-selection", "Select a Perspective, Facet, or Aspect for the map.")
        value = {**self.reader.reference(node), "node_kind": kind,
                 "source_location": node["location"]}
        if kind == "perspective":
            content = node["content"]
            value.update(area_id=content["semantic_area"], version=content["version"],
                         dependencies=content["depends_on"], system=content["system"])
        else:
            value.update(owner=node["owner"], **{kind + "_kind": node[kind + "_kind"]})
        if fields:
            # Inventory pages return summaries. Only classified Aspects need their content.
            content = (node if "content" in node else self.reader.queries.node(identity))["content"]
            classifications = {}
            for field in fields:
                encoded = content.get(field["name"], {})
                authored = encoded.get("_items", [encoded.get("_text")])
                labels = [option for option in field["values"] if option in authored]
                if labels:
                    classifications[field["name"]] = labels
            if classifications:
                value["classifications"] = classifications
        return value

    def discover(self, page, include):
        """Exhaust query continuations before reporting inventory counts.

        Query safety limits and unavailable scopes remain explicit. The browser
        never treats a partial discovery as an empty or complete inventory.
        """
        claims, kinds, discovery = {}, [], []
        for scope in self.reader.availability:
            if not scope["available"]:
                continue
            identity = scope["perspective"]
            perspective = self.node(identity)
            include(identity)
            definition, definition_errors = resolve_definition(
                self.definitions, perspective["area_id"], version=perspective["version"])
            if definition is not None:
                kinds.extend(self.facet_kind(kind, perspective) for kind in definition["facet_kinds"])
            coverage = []
            for kind in ("facet", "aspect"):
                records, result = self.reader.queries.collect("select",
                    selection=GraphSelection(perspective=identity, node_kind=kind))
                coverage.append(result)
                for record in sorted(records, key=lambda r: source_order(r["node"])):
                    include(record["node"]["id"], record["node"])
            records, relationships = self.reader.queries.collect("connections", identity=identity,
                direction="both", categories=("relationship-claim",))
            for record in records:
                claim = record["claim"]
                claims[claim["id"]] = claim
                include(claim["source"])
                include(claim["target"])
            results = [*coverage, relationships]
            discovery.append({"perspective": identity,
                "inventory_complete": all(result.complete for result in coverage),
                "relationships_complete": relationships.complete,
                "definitions_complete": definition is not None,
                "limit_reasons": sorted({reason for result in results for reason in result.limit_reasons}),
                "unavailable_perspectives": sorted({p for result in results for p in result.unavailable_perspectives}),
                "diagnostics": ordered_diagnostics([d for result in results for d in result.diagnostics]
                    + definition_errors)})
        page.update(facet_kinds=kinds, claims=list(claims.values()), discovery=discovery,
                    predicate_labels=self.reader.queries.predicate_labels)

    def page(self, params):
        if params.get("operation", "overview") == "overview":
            # One immutable inventory per snapshot, also shared by concurrent
            # requests. Failed builds are not cached and can be retried.
            with self._overview_lock:
                overview = self.overview
            return deepcopy(overview)
        return deepcopy(self._page(params))

    @cached_property
    def overview(self):
        return self._page({"operation": "overview"})

    def _page(self, params):
        operation = params.get("operation", "overview")
        page = {"kind": "continuous-assurance-map",
                "snapshot_id": self.reader.id, "operation": operation,
                "area_order": list(semantic_area_order()),
                "provenance": self.reader.provenance, "nodes": [],
                "availability": self.reader.availability if operation == "overview" else []}
        nodes, order = {}, {}

        def include(identity, record=None):
            if identity not in nodes:
                record = record if record is not None else self.reader.queries.node(identity)
                fields = ()
                if record["node_kind"] in {"aspect", "facet"}:
                    include(record["owner"])
                    if record["node_kind"] == "aspect":
                        perspective = nodes[nodes[record["owner"]]["owner"]]
                        fields = self.fields_by_release.get((perspective["area_id"], perspective["version"],
                                                             record["aspect_kind"]), ())
                nodes[identity] = self.node(identity, record, fields=fields)
                order[identity] = source_order(record)

        if operation == "overview":
            self.discover(page, include)
            claims = page["claims"]
        else:
            focus = params["focus_id"]
            include(focus)
            if operation == "children" and nodes[focus]["node_kind"] == "aspect":
                raise GraphAccessError("invalid-selection", "An Aspect has no map children.")
            query = GraphQuery(self.reader.id,
                {"focus": "lookup", "children": "containment", "neighbors": "connections"}[operation],
                identity=focus, direction=params.get("direction", "both") if operation == "neighbors" else "outgoing",
                categories=("relationship-claim",), limit=int(params.get("limit", 20)),
                max_work=READER_MAX_WORK, cursor=params.get("cursor"))
            result = self.reader.queries.access.query(query).to_payload()
            claims = []
            for record in result["records"]:
                if record["category"] == "node":
                    include(record["node"]["id"], record["node"])
                else:
                    claims.append(record["claim"])
                    include(record["claim"]["source"])
                    include(record["claim"]["target"])
            page.update(focus_id=focus, result=result)
        if claims:
            sources, diagnostics = self.reader.queries.evidence(key for claim in claims for key in claim.get("evidence", ()))
            page["evidence"] = []
            for source in sources:
                reference = {"id": source["id"], **source["content"]}
                item = {"reference": reference}
                uri = reference.get("uri")
                if uri and safe_external(uri):
                    item["href"] = uri
                page["evidence"].append(item)
            if diagnostics:
                page["evidence_diagnostics"] = diagnostics
        # Claims can discover another Perspective's endpoints before its own
        # inventory pass. Arrival order must not replace authored source order.
        page["nodes"] = sorted(nodes.values(), key=lambda node: order[node["id"]])
        return page
