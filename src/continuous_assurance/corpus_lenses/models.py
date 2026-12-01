"""Requests and detached answers for reusable, one-hop corpus lenses."""

from dataclasses import asdict, dataclass

from continuous_assurance.contract_validation.schema_uris import schema_id

from ..graph_access import GraphAccessError, GraphQueryResult

QUERY_SCHEMA = schema_id("lens-query")
RESULT_SCHEMA = schema_id("lens-result")


class LensError(GraphAccessError):
    """A rejected lens policy or request with a stable diagnostic code."""


@dataclass(frozen=True)
class LensDefinition:
    id: str
    title: str
    direction: str
    categories: tuple[str, ...]
    predicates: tuple[str, ...]

    def to_payload(self):
        return {**asdict(self), "categories": list(self.categories), "predicates": list(self.predicates)}


@dataclass(frozen=True)
class LensQuery:
    snapshot_id: str
    focus: str
    lens_id: str
    aggregate: bool = False
    max_work: int = 10000
    limit: int = 50
    support_limit: int = 200
    cursor: str | None = None

    def to_payload(self):
        return {"schema": QUERY_SCHEMA,
                **{key: value for key, value in asdict(self).items() if value is not None}}


@dataclass(frozen=True)
class LensEvaluation:
    lens: LensDefinition
    focus: str
    state: str
    missing_predicates: tuple[str, ...]
    graph: GraphQueryResult
    next_cursor: str | None = None

    @property
    def scope_complete(self):
        """Whether evaluation covered its scope, independent of remaining pages."""
        return (self.graph.complete or self.graph.next_cursor is not None) and not (
            self.graph.truncated or self.graph.unavailable_perspectives or self.graph.diagnostics)

    def to_payload(self):
        graph = self.graph.to_payload()
        # Lens coverage composes several queries; its public envelope does not
        # expose progress counters or scope metadata for an individual computation.
        for name in ("schema", "operation", "selection", "offset", "returned_count", "total_records"):
            graph.pop(name)
        graph.pop("connection_scope", None)
        return {**graph, "schema": RESULT_SCHEMA,
                "lens": self.lens.to_payload(), "focus": self.focus,
                "state": self.state, "missing_predicates": list(self.missing_predicates),
                "next_cursor": self.next_cursor, "has_more": self.next_cursor is not None}
