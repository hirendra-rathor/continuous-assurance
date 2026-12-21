# Corpus MCP Server Design

Apply the [Graph Access architecture](../../../product/design/architecture-specification.md#graph-access)
and the [stdio exchange](../../../contracts/continuous-assurance/corpus-mcp.md#workspace-stdio-process)
to assistant-owned connections. The server retains authorized workspace captures.
Graph Access executes queries. The adapter selects, converts and validates response fields.

## Workspace Process

1. **Start without a project.** Use one project-independent registration.
   Validate every advertised schema before initialization. Use the official
   Python MCP SDK for stdio, reserve stdout for protocol frames and send logs
   to stderr. Release all captures on EOF. Create no listener or detached worker.
2. **Verify worktree membership.** Apply the [registered model checks](../../../src/continuous_assurance/model_workspace/design.md#registered-model-reads)
   before selecting a model. Only the user's private registry can authorize
   access for a connected assistant.
3. **Bound the lookup.** Parse at most 64 KiB of local config. Use literal
   paths and decode only Git-supported escapes in quoted values. Includes,
   expansions and uncertain syntax leave backlinks unverified. For a separate
   Git directory without a verifiable backlink, a bounded probe of the source
   `.git` pointer can explain `corpus.workspace-layout-unsupported`.
   For a non-Git source or unrecognized worktree, return
   `corpus.workspace-unassociated` with CLI recovery guidance.
4. **Share admission checks.** Use the [recorded reader's bounded inspection](../../../src/continuous_assurance/corpus_runtime/design/recorded-reader.md#assistant-graph-inspection)
   for the selected pair, including layout, model identity, modeler revision,
   recorded evidence and readable scopes. Agents can use `ca modeler workspace inspect`
   and must never reproduce the checks. Reject malformed selections. Return
   status even if an admitted model has no readable graph.
   Distinguish `locally-verified`, `author-reported`
   and `inspection-only` evidence. An imported claim alone confers no qualification.
5. **Confine reads.** Pin authorized roots. Refuse symlink traversal at each
   descriptor-relative open, retain safe relative link evidence and confine
   nested model links to their resource root. Denied files and changed roots
   cannot supply content. Trust installed tooling and the launch-selected
   modeler separately. Never run Git subprocesses during bounded capture.
   Configuration and worktree references can lead outside the roots.
   Reject conflicting repository URLs when local Git metadata permits
   comparison. Otherwise leave the association unverified without blocking
   content. Leave checkout freshness and maintenance eligibility unverified.
6. **Limit concurrent captures.** Reserve one of 16 slots per connection
   before capture. Release the reservation when the worker finishes, even
   after cancellation. Keep reads and closes of other workspaces responsive.
7. **Recheck authorization.** Verify the registry entry, worktree membership
   and pinned directory identities immediately before retaining a capture and
   before each read, as shown in the [stdio lifecycle](stdio-lifecycle.mmd).
   Discard a pending capture if its binding changes. Reject stale or foreign
   handles with `snapshot-mismatch`. Closing a workspace invalidates its
   snapshot and cursors. Reopening captures current files independently.

## Adapter Execution And Projection

The adapter MUST respect the [MCP contract and validation boundaries](../../../contracts/continuous-assurance/corpus-mcp-query.md#contract-and-validation-boundaries).
Run schema preparation, queries, conversion, validation and serialization in a
worker thread. Publish schemas and descriptions without acquiring a snapshot
or reinterpreting queries.

The `graph_query` description must explain how to get a snapshot using the
tools available to that client. Stdio clients open the workspace first and
can inspect status even when the model has no readable snapshot. Clients
with a preselected workspace can call `corpus_snapshot()` directly.

Both adapters share query, result and recovery text. Only stdio exposes
`open_workspace`. For [snapshot mismatch](../../../contracts/continuous-assurance/corpus-mcp-query.md#completion-and-recovery),
distinguish reopening a stdio workspace from retrieving the active snapshot
of a preselected workspace.

Keep presentation work proportional to each bounded Graph Access result.

1. **Validate once per layer.** Check successful pages against schema,
   knowledge and topology rules before constructing the response. At dispatch
   validate only the wrapper. Return detached mutable fields in the common envelope.
2. **Definitions and search.** The registry projector MUST accept only a
   bounded definition without access to snapshots, source readers or graph
   traversal. The search projector MUST convert a validated match without
   lookups, text processing or knowledge interpretation metadata. Preserve
   ownership, original excerpt offsets and repository/path citations. The
   adapter MUST NOT infer node or Facet totals from a page. Use both totals
   from Graph Access.
3. **Connections.** Endpoint filters MUST pass through to Graph Access.
   The projector MUST NOT reclassify endpoints or filter returned pages. Preserve
   `connection_scope` on every page, including empty and incomplete results.
4. **Reports.** Leave population selection, aggregation and absence decisions
   to Graph Access. Preserve scalar rows, `report_scope`, `denominators` and
   `measurement_complete` without rescanning. Reject absence rows and known
   denominators on incomplete measurements. Use Facet IDs for authored reading.
   Do not infer applicability or disposition from prose.
5. **File evidence.** Follow the [file evidence presentation rules](../../../contracts/continuous-assurance/corpus-mcp-query.md#file-evidence-presentation).
   Leave file binding and consumer selection to Graph Access. Reuse match,
   support, endpoint and knowledge checks without resolving another identity
   or reading a source file.

## Retained Queries

1. **Keep one capture.** Obtain results and interpretation metadata from
   the same retained handle. Keep the shared query interface transport-neutral
   and usable without metadata. Adapters own field selection and conversion.
2. **Size complete units.** Measure projected candidates under the
   [context page bounds](../../../contracts/continuous-assurance/corpus-mcp-query.md#focused-content-with-context)
   without another query or source read. Reuse Graph Access checks for full
   endpoint content, predicate definitions, evidence and requested provenance
   after projection.

## Verification Without Repeated Compilation

Use controlled query results for adapter response and rejection tests. Shared
runtime tests cover admission, preparation and filesystem boundaries. Keep
compiler rules in the compiler suite.

1. **Discovery.** Check each adapter's startup guidance against its advertised
   workspace tools and required snapshot arguments.
2. **Capture lifetime.** The stdio suite MUST use a small model with prior
   real policy validation. The server MUST prepare each readable capture
   exactly once and serve queries without rerunning policies or reparsing.
   Reopening a workspace can capture edits without changing earlier results.
   Closing one handle leaves other captures readable.
3. **Process isolation.** The suite MUST qualify startup rejection, protocol-only
   stdout, diagnostic stderr, EOF and independent captures across processes
   reading the same or different checkouts.
4. **File evidence.** The suite MUST reuse one stdio capture for file, graph
   and Markdown checks. For explicit local locators, cover both consumer
   kinds, original supports, revision qualification and incomplete retrieval.
   It MUST check matches, continuation, work cutoff, empty results and
   rejection of a changed request without another preparation.
5. **Graph and Markdown fidelity.** The suite MUST compare results with
   direct Graph Access for registry context, captured column order, focused
   knowledge, endpoint ownership and direction, summary support, evidence,
   reports, literal search, bounded paths and continuation after cache
   eviction. It MUST check raw text and separate metadata, expected kinds,
   paged Unicode text, foreign snapshots and foreign cursors.
6. **Client investigation.** The executable investigation MUST use returned
   identities and unchanged continuation arguments. Validate its calls and
   answers against advertised schemas. Size comparisons MUST identify the
   serialization and count MCP text once. Character and byte counts do not
   measure model tokens.
7. **Projection and packaging.** Cover nested knowledge, declared empty
   collections, coordinate omission, all definition categories and endpoint
   combinations, absent optional constraints, explicit false values and
   rejection without partial output. Server qualification MUST also cover
   import boundaries and the CLI. Run process and wheel checks sequentially,
   reusing the repository's shared wheel build.
