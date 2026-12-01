"""Present shared lens and connection results without a private corpus model."""

from copy import deepcopy

from continuous_assurance.contract_validation.schemas import SchemaConfigurationError
from continuous_assurance.corpus_lenses import LensError, LensQuery, LensService
from continuous_assurance.diagnostics import ordered_diagnostics
from continuous_assurance.graph_access import GraphAccessError, GraphQuery
from .reading_content import page_href
from .reading_queries import READER_MAX_WORK, label


CONNECTED_ROUTES = {
    "/api/design-explorer/continuous-assurance/connected-model": "connected-model",
    "/api/design-explorer/continuous-assurance/facet-connection": "facet-connection",
}


class ConnectedViews:
    def __init__(self, reader, tooling_root):
        self.reader = reader
        try:
            self.service = LensService(reader.queries.access, tooling_root=tooling_root)
        except (GraphAccessError, SchemaConfigurationError):
            # A presentation policy failure cannot withdraw validated articles.
            self.service = None

    def href(self, focus, **selection):
        view = "connected-model" if "lens_id" in selection else "facet-connection"
        return page_href(view, self.reader.id, focus_id=focus, **selection)

    def actions(self, focus):
        try:
            if self.service is None:
                raise LensError("invalid-lens-policy", "Lens policy unavailable.")
            evaluations = self.service.catalog(focus, max_work=READER_MAX_WORK)
        except (GraphAccessError, SchemaConfigurationError):
            return [], [{"code": "reader.lenses-unavailable", "severity": "warning", "owner": "reader",
                         "message": "Questions could not be evaluated for this selection. Connections remain available. Reload retries the lens service; restart Design Explorer after editing tooling resources."}]
        actions = []
        for evaluation in evaluations:
            action = {"id": evaluation.lens.id, "title": evaluation.lens.title,
                      "state": evaluation.state, "complete": evaluation.scope_complete,
                      "missing_predicates": list(evaluation.missing_predicates)}
            if evaluation.state == "matched":
                action["href"] = self.href(focus, lens_id=evaluation.lens.id)
            actions.append(action)
        return actions, []

    def decorate(self, page, focus):
        page["lenses"], page["lens_diagnostics"] = self.actions(focus)
        page["connections_href"] = self.href(focus)

    def page(self, view, params):
        focus = params["focus_id"]
        node = self.reader.queries.node(focus)
        if node["node_kind"] not in {"perspective", "facet", "aspect"}:
            raise GraphAccessError("invalid-selection", "Select a Perspective, Facet, or Aspect for connections.")
        perspective = focus if node["node_kind"] == "perspective" else node["owner"]
        if node["node_kind"] == "aspect":
            perspective = self.reader.queries.node(perspective)["owner"]
        page = self.reader._base(view, focus, label(node), perspective)
        page["focus"] = self.reader.reference(node)
        page["predicate_labels"] = self.reader.queries.predicate_labels
        self.decorate(page, focus)
        aggregate = params.get("aggregate", "false") == "true"
        bounds = {"max_work": READER_MAX_WORK, **{field: int(params.get(field, default))
                  for field, default in {"limit": 50, "support_limit": 200}.items()}}
        page["connection_options"] = {"aggregate": aggregate}
        if view == "connected-model":
            if self.service is None:
                raise LensError("invalid-lens-policy", "Lens policy unavailable; open Connections or Reload to retry. Restart Design Explorer after editing tooling resources.")
            query = LensQuery(self.reader.id, focus, params["lens_id"], aggregate=aggregate,
                             cursor=params.get("cursor"), **bounds)
            result = self.service.evaluate(query).to_payload()
            page["lens_result"] = result
        else:
            category = params.get("category", "all")
            categories = {"all": ("relationship-claim", "content-reference", "structural"),
                          "references": ("content-reference",), "claims": ("relationship-claim",)}[category]
            result = self.reader.queries.access.query(GraphQuery(self.reader.id,
                "summaries" if aggregate else "connections", identity=focus,
                categories=categories, direction=params.get("direction", "both"),
                cursor=params.get("cursor"), **bounds)).to_payload()
            page["connection_result"] = result
            page["connection_options"].update(direction=params.get("direction", "both"), category=category)
        page["endpoints"], page["evidence"], diagnostics = self.references(result["records"])
        page["complete"] = result["complete"] and not diagnostics
        page["diagnostics"] = ordered_diagnostics([*result["diagnostics"], *diagnostics])
        return deepcopy(page)

    def references(self, records):
        endpoints, evidence = set(), set()
        pending = list(records)
        while pending:
            record = pending.pop()
            value = record if record["category"] == "derived" else record.get("claim", record.get("edge", record.get("reference")))
            endpoints.update((value["source"], value["target"]))
            evidence.update(value.get("evidence", []))
            pending.extend(record.get("supports", []))
        resolved_evidence, diagnostics = self.reader.queries.evidence(evidence)
        return ([self.reader.reference(self.reader.queries.node(key)) for key in sorted(endpoints)],
                resolved_evidence, diagnostics)
