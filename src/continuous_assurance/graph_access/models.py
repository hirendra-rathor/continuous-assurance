"""Public Python requests and detached results for the graph query exchange."""

from copy import deepcopy
from dataclasses import asdict, dataclass, field

from continuous_assurance.contract_validation.schema_uris import schema_id
from ..source_models import FileSelection

QUERY_SCHEMA = schema_id("graph-query")
RESULT_SCHEMA = schema_id("graph-result")


@dataclass(frozen=True)
class EvidenceFileSelection:
    """A modeled source file; revision qualifies the request without certifying evidence."""

    repository: str
    path: str
    revision: str | None = None

    def to_payload(self):
        return {key: value for key, value in asdict(self).items() if value is not None}


@dataclass(frozen=True)
class GraphSelection:
    repository: str | None = None
    system: str | None = None
    area: str | None = None
    perspective: str | None = None
    facet_kind: str | None = None
    facet: str | None = None
    aspect_kind: str | None = None
    aspect: str | None = None
    node_kind: str | None = None

    def to_payload(self):
        return {key: value for key, value in asdict(self).items() if value is not None}


@dataclass(frozen=True)
class GraphQuery:
    snapshot_id: str
    operation: str
    selection: GraphSelection = field(default_factory=GraphSelection)
    identity: str | None = None
    target: str | None = None
    direction: str | None = None
    categories: tuple[str, ...] | None = None
    predicates: tuple[str, ...] | None = None
    max_depth: int = 3
    max_work: int = 10000
    limit: int = 50
    content_limit: int = 65536
    markdown_limit: int = 200000
    support_limit: int = 200
    source: FileSelection | None = None
    cursor: str | None = None
    registry_category: str | None = None
    registry_id: str | None = None
    detail: str | None = None
    text: str | None = None
    excerpt_limit: int | None = None
    identities: tuple[str, ...] | None = None
    include_provenance: bool | None = None
    max_response_bytes: int | None = None
    search_fields: tuple[str | dict, ...] | None = None
    source_perspective: str | None = None
    target_perspective: str | None = None
    report_kind: str | None = None
    source_files: tuple[EvidenceFileSelection, ...] | None = None

    def __post_init__(self):
        # Context preserves filter omission through serialization and replace.
        # Only Aspect mode applies defaults; selected claims reject filters.
        if self.operation == "context":
            defaults = {"include_provenance": False, "max_response_bytes": 65536}
        elif self.operation == "file-evidence":
            defaults = {}
        else:
            defaults = {"direction": "outgoing", "categories":
                        ("relationship-claim", "content-reference", "structural"), "predicates": ()}
        for name, value in defaults.items():
            if getattr(self, name) is None:
                object.__setattr__(self, name, value)

    def to_payload(self):
        value = asdict(self)
        value.update(schema=QUERY_SCHEMA, selection=self.selection.to_payload())
        for name in ("identities", "categories", "predicates"):
            if getattr(self, name) is not None:
                value[name] = list(getattr(self, name))
        if isinstance(self.search_fields, tuple):
            value["search_fields"] = list(value["search_fields"])
        if self.source_files is not None:
            value["source_files"] = [source.to_payload() for source in self.source_files]
        if self.operation == "search" and self.excerpt_limit is None:
            value["excerpt_limit"] = 400
        if self.operation == "search" and self.search_fields is None:
            value["search_fields"] = ["title", "heading", "markdown"]
        return {key: item for key, item in value.items() if item is not None}


@dataclass(frozen=True)
class GraphQueryResult:
    snapshot_id: str
    operation: str
    selection: dict
    records: tuple[dict, ...]
    perspectives: tuple[str, ...]
    unavailable_perspectives: tuple[str, ...]
    diagnostics: tuple[dict, ...]
    complete: bool
    truncated: bool
    limit_reasons: tuple[str, ...]
    next_cursor: str | None
    nodes: dict = field(default_factory=dict)
    offset: int | None = None
    total_records: int | None = None
    requested_identities: tuple[str, ...] | None = None
    predicates: dict | None = None
    evidence: dict | None = None
    provenance: dict | None = None
    search_fields: tuple[str | dict, ...] | None = None
    total_facets: int | None = None
    connection_scope: dict | None = None
    report_scope: dict | None = None
    denominators: dict | None = None
    measurement_complete: bool | None = None
    source_files: tuple[dict, ...] | None = None

    def __post_init__(self):
        for name in ("selection", "records", "diagnostics", "nodes", "predicates", "evidence", "provenance", "search_fields", "connection_scope", "report_scope", "denominators", "source_files"):
            object.__setattr__(self, name, deepcopy(getattr(self, name)))

    def to_payload(self):
        result = asdict(self)
        if self.source_files is None:
            del result["source_files"]
        else:
            result["source_files"] = list(result["source_files"])
        for name in ("requested_identities", "predicates", "evidence", "provenance", "search_fields", "connection_scope", "report_scope", "denominators", "measurement_complete"):
            if result[name] is None:
                del result[name]
        if self.requested_identities is not None:
            result["requested_identities"] = list(self.requested_identities)
        if self.search_fields is not None:
            result["search_fields"] = list(result["search_fields"])
        if self.operation != "search":
            del result["total_facets"]
        for name in ("records", "perspectives", "unavailable_perspectives", "diagnostics", "limit_reasons"):
            result[name] = list(result[name])
        if self.offset is None:
            del result["offset"], result["total_records"]
        else:
            result["returned_count"] = len(self.records)
        return {"schema": RESULT_SCHEMA,
                **result, "has_more": self.next_cursor is not None}


class GraphAccessError(ValueError):
    """A rejected boundary or query, identified by a stable query error code."""

    def __init__(self, code: str, message: str, diagnostics=(), *, argument=None):
        super().__init__(message)
        self.code = code
        self.diagnostics = tuple(deepcopy(diagnostics))
        # Adapters use argument to identify the rejected client field; the
        # shared exchange retains its code/message/diagnostics shape.
        self.argument = argument

    def to_payload(self):
        return {"code": self.code, "message": str(self),
                "diagnostics": deepcopy(list(self.diagnostics))}
