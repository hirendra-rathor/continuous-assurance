"""MCP tool surface for registered, connection-owned workspace captures."""

from contextlib import asynccontextmanager

from mcp.server.mcpserver import Context
from mcp.types import CallToolResult, ToolAnnotations

from continuous_assurance.graph_access import GraphAccessError
from .mcp import (_ContractMCPServer, _response, _error_response, _graph_response,
                  _read_response, _snapshot_response, _status_response, run_in_threadpool)
from .mcp_guidance import SESSION_GRAPH_QUERY_DESCRIPTION


def create_session_mcp(sessions):
    @asynccontextmanager
    async def lifespan(server):
        connection = object()
        try:
            yield connection
        finally:
            sessions.disconnect(connection)

    server = _ContractMCPServer(sessions, lifespan=lifespan, instructions=(
        "Call open_workspace with the absolute Git worktree root. The server verifies the worktree and "
        "captures the model registered for its clone in your CA profile. "
        "Use the returned workspace_id for status and snapshot_id for graph queries and authored Markdown. "
        "Disclose model_status diagnostics, incomplete coverage and unverified checkout freshness. "
        "Keep selection_context, recorded qualification and provenance with the investigation. "
        "Close a workspace when finished; open again to capture edits. Handles and cursors belong to this "
        "connection and require the registered binding used at capture. Do not mix snapshots. "
        "Use graph_query to discover identities before read_facet or read_aspect. Their first text block is "
        "authored Markdown. structuredContent includes that Markdown in text and the paging metadata. Follow next_cursor "
        "with the unchanged query. Capturing does not run fresh producer validation or create a model."))
    annotations = ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False)

    async def perform(operation):
        try:
            return await operation()
        except GraphAccessError as exc:
            return _error_response(sessions, exc, prefix="")

    @server.tool(annotations=annotations)
    async def open_workspace(source_root: str, ctx: Context) -> CallToolResult:
        """Open the model registered for an absolute Git worktree in this user's CA profile.

        Returns a workspace handle and status. A readable capture includes a snapshot
        handle. One connection can read models for several registered clones.
        """
        async def operation():
            return _response(await sessions.open(ctx, source_root))
        return await perform(operation)

    @server.tool(annotations=annotations)
    async def close_workspace(workspace_id: str, ctx: Context) -> CallToolResult:
        """Release this connection's capture and invalidate its snapshot and cursors."""
        async def operation():
            return _response(await sessions.close(ctx, workspace_id))
        return await perform(operation)

    @server.tool(annotations=annotations)
    async def corpus_status(workspace_id: str, ctx: Context) -> CallToolResult:
        """Read retained progress, qualification and capture limitations for one workspace."""
        async def operation():
            return await run_in_threadpool(_status_response, await sessions.select(ctx, workspace_id=workspace_id))
        return await perform(operation)

    @server.tool(annotations=annotations)
    async def corpus_snapshot(snapshot_id: str, ctx: Context) -> CallToolResult:
        """Describe a retained snapshot, including repository selectors, provenance and coverage."""
        async def operation():
            return await run_in_threadpool(_snapshot_response, await sessions.select(ctx, snapshot_id=snapshot_id), snapshot_id)
        return await perform(operation)

    @server.tool(annotations=annotations, description=SESSION_GRAPH_QUERY_DESCRIPTION)
    async def graph_query(request: dict, ctx: Context) -> CallToolResult:
        async def operation():
            return await run_in_threadpool(_graph_response, await sessions.select(ctx, snapshot_id=request.get("snapshot_id")), request)
        return await perform(operation)

    @server.tool(annotations=annotations)
    async def read_facet(snapshot_id: str, facet_id: str, ctx: Context, cursor: str | None = None) -> CallToolResult:
        """Read captured Facet Markdown. Repeat with the unchanged identity and returned cursor until complete."""
        async def operation():
            return await run_in_threadpool(_read_response, await sessions.select(ctx, snapshot_id=snapshot_id), snapshot_id, facet_id, "facet", cursor)
        return await perform(operation)

    @server.tool(annotations=annotations)
    async def read_aspect(snapshot_id: str, aspect_id: str, ctx: Context, cursor: str | None = None) -> CallToolResult:
        """Read captured Aspect Markdown. Repeat with the unchanged identity and returned cursor until complete."""
        async def operation():
            return await run_in_threadpool(_read_response, await sessions.select(ctx, snapshot_id=snapshot_id), snapshot_id, aspect_id, "aspect", cursor)
        return await perform(operation)

    return server
