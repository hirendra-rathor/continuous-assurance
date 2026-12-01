"""Assemble bounded, complete units of selected knowledge and direct context.

One computation charges identity, definition and adjacency inspection against a
shared budget. Pages contain whole units; projection may measure a page in its
own representation without querying another snapshot or opening a source file.
"""

from dataclasses import dataclass, field, replace
import json

from ..diagnostics import diagnostic
from .cache import QueryEvaluation
from .context_validation import validate_context_page
from .index import endpoints, predicate
from .models import GraphAccessError, GraphQueryResult
from .pagination import encode_cursor
from .presentation import node_summary
from .result_graph import core_connection
from .traversal import QueryWork, accepts


class _IncompleteUnit(Exception):
    """The work/availability evidence explains why this unit cannot be emitted."""


@dataclass
class ContextUnit:
    nodes: dict = field(default_factory=dict)
    predicates: dict = field(default_factory=dict)
    evidence: dict = field(default_factory=dict)
    provenance: dict = field(default_factory=dict)

    def include(self, other):
        for identity, node in other.nodes.items():
            if identity not in self.nodes or "content" in node:
                self.nodes[identity] = node
        for name in ("predicates", "evidence", "provenance"):
            getattr(self, name).update(getattr(other, name))


class ContextAssembly:
    def __init__(self, index, registry, work, include_provenance):
        self.index, self.registry, self.work = index, registry, work
        self.include_provenance = include_provenance
        self.loaded = {}

    def node(self, identity):
        if not self.work.spend() or not self.work.admit(identity):
            raise _IncompleteUnit
        return self.index.require_node(identity)

    def definition(self, identity):
        key = ("predicate", identity)
        if key not in self.loaded:
            if not self.work.spend():
                raise _IncompleteUnit
            try:
                self.loaded[key] = self.registry.focused("predicate", identity, None)
            except GraphAccessError as exc:
                if exc.code != "scope-unavailable":
                    raise GraphAccessError("invalid-snapshot", f"No predicate definition interprets {identity}.") from exc
                raise GraphAccessError(exc.code, str(exc), exc.diagnostics) from exc
        return self.loaded[key]

    def unit(self, identities=(), record=None):
        unit, full = ContextUnit(), set()

        def add_node(identity, *, content):
            if identity in full or (not content and identity in unit.nodes):
                return
            value = self.node(identity)
            if content:
                full.add(identity)
                unit.nodes[identity] = value
                if self.include_provenance:
                    unit.provenance[identity] = value["location"]
                if value["node_kind"] == "facet":
                    for child in self.index.facet_aspects.get(identity, ()):
                        add_node(child, content=True)
            elif identity not in unit.nodes:
                unit.nodes[identity] = node_summary(value)
            if value["node_kind"] == "aspect":
                add_node(value["owner"], content=False)
                owner = unit.nodes[value["owner"]]
                if owner["node_kind"] != "facet":
                    raise GraphAccessError("invalid-snapshot", "An Aspect must have a Facet owner.")

        for identity in identities:
            add_node(identity, content=True)
        evidence = set()
        if record is not None:
            for identity in endpoints(record):
                add_node(identity, content=True)
            name = predicate(record)
            if name is not None:
                unit.predicates[name] = self.definition(name)
            if record["category"] == "relationship-claim":
                claim = record["claim"]
                evidence.update(claim["evidence"])
                if self.include_provenance:
                    unit.provenance[claim["id"]] = claim["location"]
        for identity in full:
            evidence.update(unit.nodes[identity].get("evidence", ()))
        for identity in sorted(evidence):
            source = self.node(identity)
            if source["node_kind"] != "source-reference":
                raise GraphAccessError("invalid-snapshot", "Declared evidence must identify a Source Reference.")
            unit.evidence[identity] = source
            if self.include_provenance:
                unit.provenance[identity] = source["location"]
        return unit


def _subjects(index, query):
    records, kinds = [], set()
    for position, identity in enumerate(query.identities):
        try:
            record = index.record(identity)
            kind = record["node"]["node_kind"] if record["category"] == "node" else record["category"]
            if kind not in {"aspect", "relationship-claim"}:
                raise GraphAccessError("invalid-selection", "Context identities must select Aspects or Relationship Claims.")
            if not any(index.matches(node, query.selection.to_payload()) for node in
                       ([identity] if kind == "aspect" else endpoints(record))):
                if any(index.matches(node, query.selection.to_payload(), available_only=False) for node in
                       ([identity] if kind == "aspect" else endpoints(record))):
                    raise GraphAccessError("scope-unavailable", "A context identity participates in this scope only through unavailable Perspectives.")
                raise GraphAccessError("invalid-selection", "A context identity does not belong to the selected scope.")
        except GraphAccessError as exc:
            exc.argument = f"/identities/{position}"
            raise
        records.append(record)
        kinds.add(kind)
    if len(kinds) != 1:
        raise GraphAccessError("invalid-selection", "Select Aspects or Relationship Claims, not both in one request.", argument="/identities")
    claims = kinds == {"relationship-claim"}
    supplied = [name for name in ("direction", "categories", "predicates") if getattr(query, name) is not None]
    if claims and supplied:
        raise GraphAccessError("invalid-query", "Explicitly selected claims do not accept connection filters.",
                               argument="/" + supplied[0])
    return claims, records


def _compute(index, registry, query):
    claims, subjects = _subjects(index, query)
    query = replace(query, direction=query.direction or "both",
                    categories=query.categories if query.categories is not None else
                               ("relationship-claim", "content-reference"),
                    predicates=query.predicates or ())
    work = QueryWork(query.max_work, index)
    assembly = ContextAssembly(index, registry, work, query.include_provenance)
    root, records, units = ContextUnit(), [], []
    if not claims:
        try:
            root = assembly.unit(sorted(query.identities))
        except _IncompleteUnit:
            work.diagnostics["context-selection"] = [diagnostic(
                "corpus.context-selection-incomplete",
                "Selected Aspect content and evidence could not be assembled; no selected content is returned.")]
            return root, records, units, QueryEvaluation.capture(records, work)

    def candidates():
        if claims:
            yield from sorted(subjects, key=index.order_key)
        else:
            seen = set()
            for identity in sorted(query.identities):
                for record, _, _ in index.neighbors(identity, query.direction):
                    if not work.spend():
                        return
                    key = index.connection_key(record)
                    if key not in seen and accepts(record, query):
                        seen.add(key)
                        yield record

    for record in candidates():
        if claims and not work.spend():
            break
        try:
            unit = assembly.unit(record=record)
        except _IncompleteUnit:
            if work.reasons:
                break
            continue
        records.append(record)
        units.append(unit)
    ordered = sorted(zip(records, units, strict=True), key=lambda pair: index.order_key(pair[0]))
    records = tuple(record for record, _ in ordered)
    units = tuple(unit for _, unit in ordered)
    return root, records, units, QueryEvaluation.capture(records, work)


def context_query(index, registry, query, payload, offset, explain, measure=None):
    """Page whole context units; an optional consumer measure returns JSON bytes.

    Replaying the finite computation keeps cursors stateless and cannot extend
    its work budget. A consumer measure must preserve all supplied knowledge and
    measure its serialized result, including the envelope and continuation.
    """
    root, records, units, evaluation = _compute(index, registry, query)
    total = len(records)
    if offset and offset >= total:
        raise GraphAccessError("invalid-cursor", "The continuation is outside this query's bounded result.")

    def page(stop):
        combined = ContextUnit()
        combined.include(root)
        for unit in units[offset:stop]:
            combined.include(unit)
        next_cursor = encode_cursor(payload, stop) if stop < total else None
        complete = not (next_cursor or evaluation.incomplete)
        page_records = tuple(explain(record) for record in records[offset:stop])
        support = dict(nodes=dict(sorted(combined.nodes.items())),
                       requested_identities=tuple(query.identities),
                       predicates=dict(sorted(combined.predicates.items())),
                       evidence=dict(sorted(combined.evidence.items())))
        if query.include_provenance:
            support["provenance"] = dict(sorted(combined.provenance.items()))
        try:
            validate_context_page({"records": page_records, "complete": complete, **support},
                                  connection=core_connection, predicate_category="category")
        except (KeyError, TypeError, ValueError) as exc:
            raise GraphAccessError("invalid-snapshot", "The returned context page has inconsistent knowledge or support.") from exc
        return GraphQueryResult(
            query.snapshot_id, "context", payload["selection"],
            page_records,
            evaluation.perspectives, evaluation.unavailable, evaluation.diagnostics,
            complete, bool(evaluation.reasons), evaluation.reasons, next_cursor,
            offset=offset, total_records=None if evaluation.incomplete else total,
            **support)

    if measure is None:
        measure = lambda result: len(json.dumps(result.to_payload()).encode("utf-8"))
    stop = min(offset + query.limit, total)
    candidate = page(stop)
    if measure(candidate) <= query.max_response_bytes:
        return candidate
    # The terminal envelope can be smaller because it has no cursor. Check it
    # above before searching prefixes, which all carry continuation metadata.
    low, high, best = offset + 1, stop - 1, None
    while low <= high:
        middle = (low + high) // 2
        candidate = page(middle)
        if measure(candidate) <= query.max_response_bytes:
            best, low = candidate, middle + 1
        else:
            high = middle - 1
    if best is not None:
        return best
    identity = query.identities[0]
    if offset < total and measure(page(offset)) <= query.max_response_bytes:
        record = records[offset]
        identity = record.get("claim", {}).get("id", endpoints(record)[0])
    raise GraphAccessError("response-too-large",
        f"Context for {identity} cannot fit without omitting content; narrow identities or raise max_response_bytes.",
        [diagnostic("corpus.context-response-too-large", "This context unit cannot fit in the response byte bound.", subject=identity)],
        argument="/max_response_bytes")
