# Corpus MCP Server Exchange

The Corpus MCP Server exposes connection-owned workspace captures to an MCP client. Its
[design](../../apps/corpus-mcp/design/main.md) owns the runtime and deployment
requirements.

The [MCP contract](corpus-mcp-query.md) governs retained selection context,
compact query presentation, advertised schemas, and recovery errors. The
following requirements define stdio startup, queries, and captured reading.

## Workspace Stdio Process

`python -m corpus_mcp.stdio --tooling-root PATH` starts without selecting a
workspace. Optional `--modeler-root PATH` selects a trusted installed modeler.
The installed `ca mcp serve` supplies the tooling root.

`open_workspace(source_root)` takes an absolute Git worktree root. The user's
[private clone registry](model-workspace.md#clone-registry-and-private-state)
authorizes a connected assistant to read any registered clone's model. The
server verifies that the supplied path is the main worktree or a linked worktree
of the registered clone and captures its selected model. An unregistered clone
or a source outside Git returns `scope-unavailable` with
`corpus.workspace-unassociated`. The [workspace lifecycle schema](schemas/mcp-workspace.schema.yaml)
defines the workspace handle, status, and `close_workspace(workspace_id)` acknowledgment.

`corpus_status(workspace_id)` returns [workspace status](schemas/workspace-service-status.schema.yaml),
including captured progress, diagnostics, and a snapshot ID when readable content
exists. `corpus_snapshot(snapshot_id)` returns the shared
[snapshot description](schemas/snapshot-description.schema.yaml) with context and
status. Both identifiers are required. Unknown, closed, revoked, and foreign
handles return `snapshot-mismatch`. The client can open several independent
captures and reopen a model to capture edits. Closing a workspace releases its
snapshot and invalidates continuations. Closing the connection releases all its captures.

Bounded reading validates recorded evidence and compilation without executing Git
or producer policies. Status explicitly leaves current checkout freshness unknown
and maintenance unavailable. Historical qualification is retained when its
association checks pass; readable inspection scopes carry their limitations.
The server rechecks the association, worktree membership, and directory identities before retaining a capture and before serving a later read. A removed or replaced binding retires the affected handle.

## Queries And Captured Reading

- MCP `graph_query(request)` validates complete client arguments against
  [mcp-graph-query](schemas/mcp-graph-query.schema.yaml) before decoding. Callers may omit `schema`
  and fields with `GraphQuery` defaults; supplied values
  remain subject to the shared contract. MCP projects the bounded result
  into the adopted [MCP representation](corpus-mcp-query.md#purpose-and-applicability):
  flat node records and named typed content. Generated repository/path citations
  accompany explicit provenance, full definition context, and actionable
  diagnostics, without source coordinates. Full Aspect records retain evidence,
  including empty lists.
  Discovery uses navigation summaries by default. `detail: full` on `select`
  or `containment` retrieves multiple structured nodes within the shared bounds;
  `lookup` always supplies full detail. The adapters neither filter an oversized
  internal result nor reattach captured inventories. MCP rejects `document` and
  the file-path `source` argument; `content` requires semantic focus. Direct Graph Access
  retains file navigation.
- MCP registry discovery accepts optional `registry_category` and
  `selection.area`; category plus `registry_id` retrieves one definition.
  `detail: full` also pages unchanged captured definition context using
  `markdown_limit`. The result conforms to the registry family and success
  envelope in [mcp-graph-result](schemas/mcp-graph-result.schema.yaml), with
  authored meanings, owning Facet Kind identities for Aspect Kinds, directed
  endpoint pairs, optional constraints, and `nodes: {}`. Only full definition
  context includes a source citation. It omits internal schema markers and coordinate
  spans while preserving completion, diagnostics, limits, and continuation.
  The adapter validates each projected success. The advertised result schema
  covers every adopted family. Registry errors use the structured MCP recovery
  representation below.
- MCP `read_facet(snapshot_id, facet_id, cursor?)` and
  `read_aspect(snapshot_id, aspect_id, cursor?)` call the shared `markdown`
  operation with the corresponding node-kind selection. Both accept canonical
  corpus identities, verify the expected kind, and use the shared default of
  200,000 Unicode code points per page.
  Each MCP success returns authored Markdown in `content[0].text`, followed
  by `Corpus read metadata: ` and JSON in `content[1].text`. The structured
  response includes the identical Markdown in `text`, alongside snapshot ID,
  identity, character offset and total, completion, and next cursor. Its
  [read result schema](schemas/graph-result.schema.yaml#/$defs/markdownReadResult)
  lets clients that consume structured results receive the authored content.
  Concatenate one representation of each page's text in order, preserving
  whitespace and line endings. Continue with the unchanged snapshot and
  identity. An incomplete result requires the returned cursor.
  Missing identities, wrong kinds, unavailable scopes, and invalid or retired
  continuations preserve Graph Access classifications and add MCP recovery guidance.

## Query Errors

- A graph rejection returns `{error: <graph error>}`. MCP sets `isError` and
  retains the error in text and structured content.
  MCP adds `recovery: {action, message}` and, where applicable, an `argument`
  JSON Pointer into the tool arguments. `graph_query` converts diagnostic locations
  to repository/path citations; direct Graph Access retains original diagnostics.
  A projection failure returns `query-failed` with a concise operator-facing
  explanation, without returning a partially projected or raw core result.
