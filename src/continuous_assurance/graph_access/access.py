"""A read-only query boundary over one qualified immutable snapshot."""

from pathlib import Path
from copy import deepcopy

from ..contract_validation.schemas import schema_validator
from ..corpus_snapshots import CorpusSnapshot
from ..source_models import FileSelection
from ..diagnostics import canonical_json, diagnostic
from .cache import QueryCache, QueryEvaluation
from .content import CapturedContent
from .index import GraphIndex, endpoints
from .knowledge import KnowledgeIndex
from .models import EvidenceFileSelection, GraphAccessError, GraphQuery, GraphQueryResult, GraphSelection
from .pagination import binding, decode_cursor, encode_cursor, record_page, record_position
from .summaries import summarize
from .traversal import QueryWork, connections, walk
from .presentation import describe_snapshot, node_summary
from .registry import RegistryIndex
from .selection import selected_nodes
from .search import search, match_record, validate_search_fields
from .result_graph import core_connection, graph_nodes
from .request_errors import schema_error
from .context import context_query
from .reporting import connection_scope, report
from .file_evidence import FileEvidenceIndex
from .file_evidence_query import file_evidence, validate_source_files, validate_file_evidence


class GraphAccess:
    """Index one snapshot; return bounded, detached answers without corpus I/O."""

    def __init__(self, snapshot: CorpusSnapshot, *, tooling_root: Path):
        if not isinstance(snapshot, CorpusSnapshot):
            raise GraphAccessError("invalid-snapshot", "Graph Access requires a qualified CorpusSnapshot.")
        self._snapshot = snapshot
        self._validator = schema_validator(tooling_root, "graph-query")
        self._index = GraphIndex(self._snapshot)
        self._file_evidence = FileEvidenceIndex(self._index, tooling_root=tooling_root)
        self._description = describe_snapshot(snapshot, self._index)
        self._content = CapturedContent(self._snapshot, nodes=self._index.nodes.values())
        self._knowledge = KnowledgeIndex(snapshot.definitions, self._content.documents.values())
        self._registry = RegistryIndex(self._index.registry_records, snapshot.inputs["areas"])
        self._results = QueryCache()

    @property
    def snapshot_id(self) -> str:
        return self._snapshot.id

    def describe(self) -> dict:
        """Return reusable capture provenance and scope without build inventories."""
        return deepcopy(self._description)

    def knowledge_context(self, result: GraphQueryResult) -> dict:
        """Interpret only this query page, using the same retained generation."""
        if not isinstance(result, GraphQueryResult) or result.snapshot_id != self.snapshot_id:
            raise GraphAccessError("snapshot-mismatch", "Knowledge context requires a result from this snapshot.")
        records = result.records
        if result.operation == "context":
            records = tuple({"category": "node", "node": node} for node in result.nodes.values())
        return self._knowledge.for_records(records)

    def _request(self, query):
        try:
            if not isinstance(query, GraphQuery) or not isinstance(query.selection, GraphSelection):
                raise TypeError("Use GraphQuery and GraphSelection request values.")
            if query.source is not None and not isinstance(query.source, FileSelection):
                raise TypeError("Use FileSelection for a captured source.")
            if query.source_files is not None and (
                not isinstance(query.source_files, (tuple, list)) or
                not all(isinstance(source, EvidenceFileSelection) for source in query.source_files)
            ):
                raise TypeError("Use EvidenceFileSelection for modeled source files.")
            if any(
                type(getattr(query, name)) is not int
                for name in ("max_depth", "max_work", "limit", "content_limit", "markdown_limit", "support_limit")
            ):
                raise TypeError("Use GraphQuery with integer bounds.")
            if query.excerpt_limit is not None and type(query.excerpt_limit) is not int:
                raise TypeError("Use an integer excerpt limit.")
            if query.max_response_bytes is not None and type(query.max_response_bytes) is not int:
                raise TypeError("Use an integer response byte bound.")
            if query.include_provenance is not None and type(query.include_provenance) is not bool:
                raise TypeError("Use a boolean provenance option.")
            if query.text is not None:
                query.text.encode("utf-8")
            payload = query.to_payload()
            canonical_json(payload)
            error = next(self._validator.iter_errors(payload), None)
        except (TypeError, ValueError, AttributeError, RecursionError) as exc:
            raise GraphAccessError("invalid-query", "The query must use the graph request contract.") from exc
        if error is not None:
            raise schema_error(error) from error
        if query.snapshot_id != self.snapshot_id:
            raise GraphAccessError("snapshot-mismatch", "The query identifies a different captured snapshot.")
        if not self._index.availability:
            message = "The snapshot supplies no Perspective availability evidence for browsing."
            raise GraphAccessError("scope-unavailable", message,
                                   [diagnostic("corpus.graph-scope-unavailable", message)])
        for predicate in query.predicates or ():
            if ("predicate", predicate) not in self._index.registries:
                raise GraphAccessError("invalid-selection", f"Unknown predicate: {predicate}.", argument="/predicates")
        if query.operation == "registry":
            self._registry.validate_selection(payload["selection"])
        else:
            self._index.validate_selection(payload["selection"])
        if query.operation == "connections" or (query.operation == "report" and query.report_kind != "kinds"):
            self._index.validate_endpoint_perspectives(query)
        if query.operation == "search":
            validate_search_fields(query, self._knowledge.fields)
        if query.operation == "file-evidence":
            validate_source_files(self._index, query.source_files)
        return payload, decode_cursor(payload)

    def _focus(self, query, selection):
        identity = query.identity
        if identity is None:
            identity = next((selection[key] for key in ("aspect", "facet", "perspective", "system", "area", "repository")
                             if key in selection), None)
        if identity is None:
            raise GraphAccessError("invalid-selection", "This operation requires an identity or a concrete focus selection.")
        argument = "/identity" if query.identity is not None else "/selection/" + next(
            key for key in ("aspect", "facet", "perspective", "system", "area", "repository") if key in selection)
        try:
            record = self._index.record(identity)
        except GraphAccessError as exc:
            exc.argument = argument
            raise
        if query.operation == "report" and query.report_kind == "unconnected-facets":
            if record["category"] != "node" or record["node"]["node_kind"] not in {"perspective", "facet"}:
                raise GraphAccessError("invalid-selection", "Unconnected Facets require a Perspective or Facet focus.",
                                       argument=argument)
        if query.operation == "markdown":
            if record["category"] != "node" or record["node"]["node_kind"] not in {"facet", "aspect"}:
                raise GraphAccessError("invalid-selection", "Markdown reading requires a Facet or Aspect identity.", argument=argument)
            expected, actual = selection.get("node_kind"), record["node"]["node_kind"]
            if expected in {"facet", "aspect"} and expected != actual:
                raise GraphAccessError("invalid-selection",
                    f"Markdown reading expected a {expected.title()} identity; {identity} has kind {actual!r}.", argument=argument)
        nodes = [identity] if record["category"] == "node" else list(endpoints(record))
        if not any(self._index.matches(node, selection) for node in nodes):
            if any(self._index.matches(node, selection, available_only=False) for node in nodes):
                raise GraphAccessError("scope-unavailable", "The focus belongs to this selection only through unavailable Perspectives.", argument=argument)
            raise GraphAccessError("invalid-selection", "The focus does not belong to the requested selection.", argument=argument)
        return identity, record

    def _explain(self, record, *, summary=False):
        # GraphQueryResult makes the single defensive copy at the public boundary.
        record = dict(record)
        if summary and record["category"] == "node":
            record["node"] = node_summary(record["node"])
        if record["category"] == "content-reference":
            record["context"] = self._content.excerpt(record["reference"]["location"])
        for field in ("connections", "supports"):
            if field in record:
                record[field] = [self._explain(item) for item in record[field]]
        return record

    def _execute(self, query, selection, offset=0):
        index = self._index
        work = QueryWork(query.max_work, index)
        records, content_next = [], None
        denominators = None
        if query.operation == "report":
            focus = None
            if query.report_kind != "kinds":
                focus, record = self._focus(query, selection)
                if record["category"] != "node":
                    raise GraphAccessError("invalid-selection", "Connection reports require a node focus.",
                                           argument="/identity")
                work.admit(focus)
            records, denominators = report(index, focus, query, selection, work)
        elif query.operation == "registry":
            # Registries describe the captured contracts, including predicates
            # with no instances. They do not certify availability of corpus units.
            records = self._registry.query(query, selection, work)
            if query.detail == "full":
                context, content_next = self._content.definition(records[0]["definition"], offset, query.markdown_limit)
                records[0] = {**records[0], "context": context}
        elif query.operation == "select":
            records = [{"category": "node", "node": index.nodes[identity]}
                       for identity in selected_nodes(index, selection, work) if work.admit(identity)]
        elif query.operation == "search":
            records = search(index, self._content, query, selection, work)
        elif query.operation == "file-evidence":
            records = file_evidence(self._file_evidence, index, query.source_files, selection, work)
        elif query.operation in {"content", "document"} and query.source is not None:
            # Supporting files have no graph identity. An explicit available
            # Perspective supplies the context in which the consumer opens one.
            perspective = selection.get("perspective")
            if not perspective:
                raise GraphAccessError("invalid-selection", "Supporting content requires an available Perspective selection.")
            work.admit(perspective)
            capture = self._content.files.get(query.source)
            files = index.availability[perspective]["scope"]["files"]
            if capture is not None and not (
                query.source.binding() in files or capture.roles == {"supporting"}
            ):
                raise GraphAccessError("scope-unavailable", "The captured file is outside this Perspective's content scope.")
            if query.operation == "document":
                records = self._content.document(query.source, work)
            else:
                item, content_next = self._content.read(query.source, None, offset, query.content_limit)
                records.append(item)
        else:
            focus, record = self._focus(query, selection)
            for identity in ([focus] if record["category"] == "node" else endpoints(record)):
                work.admit(identity)
            if query.operation == "lookup":
                records = [record]
            elif query.operation == "markdown":
                item, content_next = self._content.markdown(focus, offset, query.markdown_limit)
                records = [item]
            elif query.operation in {"content", "document", "provenance"}:
                value = record.get("node", record.get("claim"))
                location = value["location"]
                if query.operation == "document":
                    records = self._content.document(FileSelection(location["repository"], location["path"]), work)
                elif query.operation == "content":
                    source = FileSelection(location["repository"], location["path"])
                    item, content_next = self._content.read(source, location, offset, query.content_limit)
                    records = [item]
                else:
                    records = [{"category": "provenance", "identity": focus,
                                "location": location, "evidence": value.get("evidence", [])}]
            else:
                if record["category"] != "node":
                    raise GraphAccessError("invalid-selection", "Traversal requires a node identity.")
                if query.operation == "containment":
                    kind = index.nodes[focus]["node_kind"]
                    if kind not in {"perspective", "facet", "aspect"}:
                        raise GraphAccessError("invalid-selection", "Containment uses Perspective, Facet, or Aspect ownership.")
                    children = index.children.get(focus, set())
                    candidates = children if query.direction == "outgoing" else {index.nodes[focus].get("owner")}
                    if query.direction == "both":
                        candidates = set(candidates) | children
                    for identity in sorted(candidates - {None}):
                        if not work.spend():
                            break
                        if work.admit(identity):
                            records.append({"category": "node", "node": index.nodes[identity]})
                elif query.operation in {"connections", "summaries"}:
                    records = connections(index, focus, query, work)
                    if query.operation == "summaries":
                        records = summarize(index, records)
                else:
                    if query.operation == "paths":
                        if query.target is None:
                            raise GraphAccessError("invalid-selection", "Paths require a target identity.")
                        try:
                            index.require_node(query.target)
                        except GraphAccessError as exc:
                            exc.argument = "/target"
                            raise
                        work.admit(query.target)
                    elif index.nodes[focus]["node_kind"] not in {"perspective", "semantic-area"}:
                        raise GraphAccessError("invalid-selection", "Dependencies start at a Perspective or Semantic Area.")
                    records = walk(index, focus, query, work, dependencies=query.operation == "dependencies")
        if len(records) > 1 and query.operation not in {"document", "report"}:
            records.sort(key=index.order_key)
        return QueryEvaluation.capture(records, work, summaries=query.operation == "summaries",
                                       search=query.operation == "search", denominators=denominators), content_next

    def query(self, query: GraphQuery, *, measure=None) -> GraphQueryResult:
        """Return one bounded page; consumer byte measurement is context-only."""
        payload, offset = self._request(query)
        if measure is not None and query.operation != "context":
            raise GraphAccessError("invalid-query", "Consumer byte measurement requires the context operation.",
                                   argument="/operation")
        selection = payload["selection"]
        if query.operation == "context":
            return context_query(self._index, self._registry, query, payload, offset,
                                 self._explain, measure)
        page_position = None
        if query.operation in {"content", "markdown"} or (query.operation == "registry" and query.detail == "full"):
            evaluation, next_offset = self._execute(query, selection, offset)
            records = evaluation.records
        else:
            # Detail and excerpt size change presentation, not the computation.
            # Cursor validation above still binds both to the complete request.
            key = binding({name: value for name, value in payload.items() if name not in {"detail", "excerpt_limit"}})
            evaluation = self._results.get(key)
            if evaluation is None:
                evaluation, _ = self._execute(query, selection)
                self._results.put(key, evaluation)
            records, next_offset = record_page(evaluation, offset, query.limit, query.support_limit)
            page_position = record_position(evaluation, offset)
        next_cursor = None if next_offset is None else encode_cursor(payload, next_offset)
        if query.operation == "search":
            records = (match_record(record, self._index, self._content, selection, payload["excerpt_limit"])
                       for record in records)
        summary = query.operation in {"select", "containment"} and query.detail != "full"
        records = tuple(self._explain(record, summary=summary) for record in records)
        if query.operation == "file-evidence":
            try:
                validate_file_evidence(records, payload["source_files"], connection=core_connection,
                                       reference=lambda node: (node["id"], node["content"]))
            except (KeyError, TypeError, ValueError) as exc:
                raise GraphAccessError("invalid-snapshot", "The file evidence page has inconsistent support.") from exc
        scope, report_scope = None, None
        if query.operation == "connections" or (query.operation == "report" and query.report_kind != "kinds"):
            focus, _ = self._focus(query, selection)
            scope = connection_scope(query, focus)
        if query.operation == "report":
            report_scope = {"report_kind": query.report_kind, **(scope or {})}
        return GraphQueryResult(
            self.snapshot_id, query.operation, selection, records,
            evaluation.perspectives, evaluation.unavailable,
            evaluation.diagnostics, not (next_cursor or evaluation.incomplete),
            bool(evaluation.reasons), evaluation.reasons, next_cursor,
            nodes=graph_nodes(self._index, records),
            offset=page_position,
            total_records=(len(evaluation.records) if page_position is not None and not evaluation.incomplete else None),
            search_fields=tuple(payload["search_fields"]) if query.operation == "search" else None,
            total_facets=evaluation.total_facets,
            connection_scope=scope if query.operation == "connections" else None,
            report_scope=report_scope, denominators=evaluation.denominators,
            measurement_complete=not evaluation.incomplete if query.operation == "report" else None,
            source_files=tuple(payload["source_files"]) if query.operation == "file-evidence" else None,
        )
