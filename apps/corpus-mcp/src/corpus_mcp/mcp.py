"""Read-only MCP tools backed by the process-owned workspace."""

from functools import partial
import json
import logging

from mcp.server.mcpserver import MCPServer
from mcp.types import CallToolResult, TextContent, ToolAnnotations
from anyio.to_thread import run_sync

from continuous_assurance.graph_access import GraphAccessError
from continuous_assurance.graph_access.request_errors import schema_error
from continuous_assurance.contract_validation.schemas import schema_validator
from continuous_assurance.repository_files import software_release
from .mcp_projection import project_graph_error, project_graph_result, validate_graph_result
from .mcp_contracts import described_tools, input_validator, output_validator
from .mcp_guidance import GRAPH_QUERY_DESCRIPTION


async def run_in_threadpool(function, *args, **kwargs):
    return await run_sync(partial(function, *args, **kwargs))


def _response(payload, *, error=False):
    return CallToolResult(is_error=error,
        content=[TextContent(type="text", text=json.dumps(payload))], structured_content=payload)


def _graph_response(service, request):
    try:
        try:
            options = {}
            if request.get("operation") == "context":
                options["measure"] = lambda payload, context: len(
                    json.dumps(project_graph_result(payload, context)).encode("utf-8"))
            payload, context = service.query_with_context(request, **options)
            result = project_graph_result(payload, context)
            validate_graph_result(result, tooling_root=service.config.tooling_root)
        except GraphAccessError as exc:
            return _error_response(service, exc)
        return _response(result)
    except (KeyError, TypeError, ValueError, RecursionError):
        logging.getLogger(__name__).exception("MCP graph response projection failed")
        error = GraphAccessError("query-failed",
            "The captured result could not be represented by the MCP adapter; contact the server operator.")
        return _response(project_graph_error(error), error=True)


def _error_response(service, error, **options):
    payload = project_graph_error(error, **options)
    if payload["error"]["message"] != str(error):
        logging.getLogger(__name__).error("MCP query rejected: %s: %s", error.code, error, exc_info=error)
    validator = schema_validator(service.config.tooling_root, "mcp-graph-result", definition="failure")
    if next(validator.iter_errors(payload), None) is not None:
        raise ValueError("The projected error violates the MCP response contract.")
    return _response(payload, error=True)


def _failed_response():
    return _response(project_graph_error(GraphAccessError("query-failed", "Invalid service response")), error=True)


class _ContractMCPServer(MCPServer):
    """Apply the advertised contracts before SDK conversion and after dispatch."""

    def __init__(self, service, **options):
        super().__init__("corpus-mcp", version=software_release(), **options)
        self.service = service

    async def list_tools(self):
        return await run_in_threadpool(described_tools, self.service.config.tooling_root, await super().list_tools())

    def _preflight(self, tool, arguments):
        validator = input_validator(self.service.config.tooling_root, tool)
        error = next(validator.iter_errors(arguments), None)
        if error is not None:
            return _error_response(self.service, schema_error(error), prefix="")
        return None

    def _finish(self, name, result):
        if (not isinstance(result, CallToolResult) or result.structured_content is None
                or bool(result.is_error) != (set(result.structured_content) == {"error"})):
            raise ValueError("The tool response violates its advertised output contract.")
        # _graph_response validates successful graph pages together with their
        # knowledge and topology invariants before constructing the response.
        if name != "graph_query" or result.is_error:
            validator = output_validator(self.service.config.tooling_root, name)
            if next(validator.iter_errors(result.structured_content), None) is not None:
                raise ValueError("The tool response violates its advertised output contract.")
        return result

    async def call_tool(self, name, arguments, context=None):
        tool = next((tool for tool in await super().list_tools() if tool.name == name), None)
        if tool is None:
            return await super().call_tool(name, arguments, context)
        try:
            rejected = await run_in_threadpool(self._preflight, tool, arguments)
            result = rejected if rejected is not None else await super().call_tool(name, arguments, context)
            return await run_in_threadpool(self._finish, name, result)
        except Exception:
            logging.getLogger(__name__).exception("MCP tool response failed: %s", name)
            return await run_in_threadpool(_failed_response)


def _read_response(service, snapshot_id, identity, kind, cursor):
    request = {"snapshot_id": snapshot_id, "operation": "markdown", "identity": identity,
               "selection": {"node_kind": kind}}
    if cursor is not None:
        request["cursor"] = cursor
    try:
        payload = service.query(request)
        record = payload["records"][0]
        metadata = {"snapshot_id": payload["snapshot_id"],
                    **{key: record[key] for key in ("identity", "offset", "total_characters")},
                    "complete": payload["complete"], "next_cursor": payload["next_cursor"]}
        return CallToolResult(content=[TextContent(type="text", text=record["text"]),
            TextContent(type="text", text="Corpus read metadata: " + json.dumps(metadata))], structured_content={**metadata, "text": record["text"]})
    except GraphAccessError as exc:
        return _error_response(service, exc, prefix="", identity_parameter=f"{kind}_id")


def _snapshot_response(service, snapshot_id):
    try:
        return _response(service.describe(snapshot_id))
    except GraphAccessError as exc:
        return _error_response(service, exc, prefix="")


def _status_response(service):
    return _response(service.status())


def create_mcp(service):
    mcp = _ContractMCPServer(service, instructions=(
        "Call corpus_snapshot first and retain its snapshot_id, selection_context and provenance for the investigation. "
        "selection_context identifies the selected workspace and "
        "supplies repository_ids for graph selection. "
        "Read model_status on corpus_snapshot or corpus_status and disclose incomplete coverage, unverified working files, and checkout changes when using the model. If no snapshot is available, use corpus_status for the reason. "
        "Use graph_query to discover identities, inspect structured knowledge, connections, and provenance. "
        "Use read_facet or read_aspect with a discovered identity to read the authored Markdown explanation. "
        "Their content[0].text is unchanged authored Markdown; content[1].text labels the identity and continuation metadata. "
        "structuredContent includes the same authored Markdown in text and the paging metadata. "
        "Follow next_cursor with the unchanged query. Disclose incomplete results and unsupported steps. "
        "A snapshot-mismatch requires restarting the investigation; do not mix revisions. "
        "select and containment return navigation summaries; use lookup or detail=full for structured knowledge. "
        "Use context with discovered Aspect or claim identities for complete focused content and its direct support. "
        "content records contain base64 bytes. For stdio, start a new process to capture further model edits. Snapshot IDs and cursors belong only to their creating process. Reload is not an MCP tool."))
    read_only = ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False)

    @mcp.tool(annotations=read_only)
    async def read_facet(snapshot_id: str, facet_id: str, cursor: str | None = None) -> CallToolResult:
        """Read a Facet's complete captured Markdown file, including all Aspects and Relationships.

        Use a canonical Facet identity from graph discovery. Returns authored text
        without rewriting links in content[0].text. content[1].text labels identity
        and continuation metadata. structuredContent.text contains the same Markdown.
        Pages contain up to 200000 Unicode code points. If complete is false,
        repeat with the same snapshot_id, facet_id and next_cursor as cursor;
        concatenate only the first text blocks. Wrong identity kinds are rejected.
        """
        return await run_in_threadpool(_read_response, service, snapshot_id, facet_id, "facet", cursor)

    @mcp.tool(annotations=read_only)
    async def read_aspect(snapshot_id: str, aspect_id: str, cursor: str | None = None) -> CallToolResult:
        """Read an Aspect's H2 and nested content, stopping before the next H2 or at EOF.

        Use a canonical Aspect identity from graph discovery. The result includes
        local evidence, excludes neighboring Aspects and a separate Relationships
        section, and preserves authored links without expanding them. Pages contain
        up to 200000 Unicode code points. If complete is false, repeat with the same
        snapshot_id, aspect_id and next_cursor as cursor; concatenate only the first
        text blocks. content[0].text contains authored Markdown; content[1].text
        labels identity and continuation metadata. structuredContent includes the same
        Markdown in text and the paging metadata.
        """
        return await run_in_threadpool(_read_response, service, snapshot_id, aspect_id, "aspect", cursor)

    @mcp.tool(annotations=read_only)
    async def corpus_status() -> CallToolResult:
        """Read captured progress, limitations, checkout comparison, and local verification status. Imported passing records are author-reported claims."""
        return await run_in_threadpool(_status_response, service)

    @mcp.tool(annotations=read_only)
    async def corpus_snapshot(snapshot_id: str | None = None) -> CallToolResult:
        """Describe the active snapshot, or require a previously selected snapshot_id.

        selection_context supplies workspace paths, model identities and repository_ids.
        Use those IDs in graph_query selection.repository. model_status describes
        recorded progress and current checkout differences. Qualification requires
        independent local verification; reported_validation contains an unverified
        claim by the model author. Qualification separates historical validation
        from current preparation and model storage. Reading never runs policies.
        Reuse captured revisions, analyzed source revision, software and area releases,
        scope availability and build ID across queries. Source Reference lookup supplies
        declared evidence revisions; those differ from corpus and source commits.
        """
        return await run_in_threadpool(_snapshot_response, service, snapshot_id)

    @mcp.tool(annotations=read_only, description=GRAPH_QUERY_DESCRIPTION)
    async def graph_query(request: dict) -> CallToolResult:
        return await run_in_threadpool(_graph_response, service, request)
    return mcp
