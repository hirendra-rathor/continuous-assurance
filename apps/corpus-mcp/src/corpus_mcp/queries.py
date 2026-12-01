"""Decode queries and execute them against one retained access handle.

The workspace service supplies the handle; projection remains in MCP.
"""

from dataclasses import fields

from continuous_assurance.graph_access import EvidenceFileSelection, GraphAccessError, GraphQuery, GraphSelection
from continuous_assurance.graph_access.models import QUERY_SCHEMA
from continuous_assurance.source_models import FileSelection


def decode_query(value):
    """Apply Python query defaults; Graph Access validates the resulting exchange."""
    try:
        request = dict(value) if isinstance(value, dict) else None
        if request is None:
            raise ValueError("Expected a query object.")
        if request.pop("schema", QUERY_SCHEMA) != QUERY_SCHEMA:
            raise ValueError("Unsupported graph query schema.")
        if set(request) - {item.name for item in fields(GraphQuery)}:
            raise ValueError("Unknown graph query field.")
        if any(name in request and request[name] is None for name in
               ("direction", "categories", "predicates", "identities", "include_provenance", "max_response_bytes", "search_fields",
                "source_perspective", "target_perspective")):
            raise ValueError("Query filters and context options cannot be null.")
        # JSON Schema integers include integral JSON numbers such as 5.0.
        # Graph Access uses Python integers; leave all other values for rejection.
        for name in ("limit", "max_work", "max_depth", "content_limit", "markdown_limit",
                     "support_limit", "excerpt_limit", "max_response_bytes"):
            value = request.get(name)
            if isinstance(value, float) and value.is_integer():
                request[name] = int(value)
        request["selection"] = GraphSelection(**request.get("selection", {}))
        if "source" in request:
            request["source"] = FileSelection(**request["source"])
        if "source_files" in request:
            if not isinstance(request["source_files"], list) or any(
                not isinstance(source, dict) or any(field in source and source[field] is None
                                                    for field in ("repository", "path", "revision"))
                for source in request["source_files"]
            ):
                raise ValueError("Source files require a list of file selections with non-null fields when supplied.")
            request["source_files"] = tuple(EvidenceFileSelection(**source) for source in request["source_files"])
        return GraphQuery(**request)
    except (TypeError, ValueError) as exc:
        raise GraphAccessError("invalid-query", str(exc)) from exc


class SnapshotQueries:
    def query(self, payload):
        query = decode_query(payload)
        return self._access(query.snapshot_id).graph.query(query).to_payload()

    def query_with_context(self, payload, *, measure=None):
        """Return core records and interpretation metadata from one access handle.

        Consumer byte measurement is accepted only for the context operation.
        """
        query = decode_query(payload)
        access = self._access(query.snapshot_id)
        graph = access.graph
        if measure is None:
            result = graph.query(query)
        else:
            result = graph.query(query, measure=lambda page: measure(
                page.to_payload(), graph.knowledge_context(page)))
        return result.to_payload(), graph.knowledge_context(result)
