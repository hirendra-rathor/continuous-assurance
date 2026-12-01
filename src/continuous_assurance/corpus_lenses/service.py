"""Evaluate reviewed questions through public Graph Access queries only."""

from dataclasses import replace
from pathlib import Path

from ..contract_validation.schemas import schema_validator
from ..diagnostics import canonical_json, ordered_diagnostics
from ..graph_access import GraphQuery, GraphSelection
from .continuation import decode, encode
from .models import LensError, LensEvaluation, LensQuery
from .policy import load_policy


def _collect(access, query):
    records = []
    while True:
        result = access.query(query)
        records.extend(result.records)
        if result.next_cursor is None:
            return records, result
        query = replace(query, cursor=result.next_cursor)


def _eligible(node, predicate, direction):
    side = "target" if direction == "incoming" else "source"
    kind = node["node_kind"]
    if "endpoint_pairs" in predicate:
        return any(pair[side + "_kind"] == kind for pair in predicate["endpoint_pairs"])
    if kind not in predicate[side + "_kinds"]:
        return False
    refinements = predicate.get(f"{side}_{kind}_kinds")
    return not refinements or node.get(kind + "_kind") in refinements


def _coverage(result, prerequisites):
    """An incomplete prerequisite cannot produce an exhaustive lens answer."""
    inputs = [result, *prerequisites]
    reasons = tuple(sorted({reason for item in inputs for reason in item.limit_reasons}))
    return replace(result,
        complete=all(item.complete for item in inputs),
        truncated=bool(reasons), limit_reasons=reasons,
        perspectives=tuple(sorted({p for item in inputs for p in item.perspectives})),
        unavailable_perspectives=tuple(sorted({p for item in inputs for p in item.unavailable_perspectives})),
        diagnostics=tuple(ordered_diagnostics([d for item in inputs for d in item.diagnostics])))


class LensService:
    """Keep policy and contract definitions fixed for one Graph Access lifetime.

    The service stores no corpus inventory or graph index. Work bounds apply to
    each constituent graph query; the bounded policy fixes the query count.
    """

    def __init__(self, access, *, tooling_root: Path, policy_path: Path | None = None):
        self.access = access
        self._definitions = load_policy(tooling_root, policy_path)
        self._validator = schema_validator(tooling_root, "lens-query")
        records, self._registry_coverage = _collect(access, GraphQuery(
            access.snapshot_id, "registry", registry_category="predicate", limit=200, max_work=50000))
        self._predicates = {r["definition"]["id"]: r["definition"] for r in records}
        self._areas = {area["id"].removeprefix("area:")
                       for area in access.describe()["provenance"]["areas"]}

    @property
    def definitions(self):
        return self._definitions

    def _nodes(self, node, max_work):
        if node["node_kind"] == "aspect":
            return [node], []
        selection = GraphSelection(perspective=node["id"]) if node["node_kind"] == "perspective" else GraphSelection(facet=node["id"])
        records, coverage = _collect(self.access, GraphQuery(self.access.snapshot_id,
            "select", selection=selection, max_work=max_work, limit=200))
        return [node, *(r["node"] for r in records if r["node"]["node_kind"] in {"facet", "aspect"})], [coverage]

    def catalog(self, focus: str, *, max_work: int = 10000):
        """Return an evaluated first page for each question, including omissions."""
        return tuple(self.evaluate(LensQuery(self.access.snapshot_id, focus, definition.id, limit=1, max_work=max_work))
                     for definition in self.definitions)

    def evaluate(self, query: LensQuery) -> LensEvaluation:
        try:
            if not isinstance(query, LensQuery):
                raise ValueError("Use a LensQuery request.")
            payload = query.to_payload()
            canonical_json(payload)
            error = next(self._validator.iter_errors(payload), None)
            if error:
                raise ValueError(error.message)
        except (ValueError, TypeError, RecursionError) as exc:
            raise LensError("invalid-lens-query", str(exc)) from exc
        definition = next((item for item in self.definitions if item.id == query.lens_id), None)
        if definition is None:
            raise LensError("unknown-lens", f"Unknown lens: {query.lens_id}.")
        cursor = decode(query, definition)
        lookup = self.access.query(GraphQuery(query.snapshot_id, "lookup", identity=query.focus))
        record = lookup.records[0]
        if record["category"] != "node" or record["node"]["node_kind"] not in {"perspective", "facet", "aspect"}:
            raise LensError("invalid-lens-query", "Select a Perspective, Facet, or Aspect for a lens.")
        registered = [p for p in definition.predicates if p in self._predicates]
        missing = tuple(p for p in definition.predicates
                        if p not in self._predicates and
                        (":" not in p or p.split(":", 1)[0] in self._areas)
                        ) if self._registry_coverage.complete else ()
        prerequisites = [lookup, self._registry_coverage]
        state = "unsupported"
        predicates = []
        if registered:
            nodes, coverage = self._nodes(record["node"], query.max_work)
            prerequisites.extend(coverage)
            predicates = [p for p in registered if any(_eligible(n, self._predicates[p], definition.direction) for n in nodes)]
            state = "inapplicable"
        if predicates:
            result = self.access.query(GraphQuery(query.snapshot_id,
                "summaries" if query.aggregate else "connections", identity=query.focus,
                direction=definition.direction, categories=definition.categories,
                predicates=tuple(predicates), max_work=query.max_work, limit=query.limit,
                support_limit=query.support_limit, cursor=cursor))
            state = "matched" if result.records else "empty"
        else:
            if cursor:
                raise LensError("invalid-cursor", "This selection has no continuation.")
            result = replace(lookup, records=())
        result = _coverage(result, prerequisites)
        if not result.records and not result.complete:
            state = "incomplete"
        return LensEvaluation(definition, query.focus, state, missing, result,
                              encode(query, definition, result.next_cursor))
