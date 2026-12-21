# Corpus MCP Server Design

The [Graph Access architecture](../../../product/design/architecture-specification.md#graph-access)
and the [stdio exchange](../../../contracts/continuous-assurance/corpus-mcp.md#workspace-stdio-process)
govern assistant-owned connections. The server retains authorized workspace
captures. Graph Access executes queries. The adapter selects, converts and
validates response fields.

## Workspace Process

1. **Project-independent startup.** The MCP plugin MUST supply one server
   registration. The assistant MUST use that registration to launch the server
   across projects. The server MUST validate every advertised schema before
   initialization without reading a project or selecting a model. It MUST use
   the official Python MCP SDK for stdio, reserve stdout for protocol frames
   and send logs to stderr. It MUST release all captures on EOF and MUST NOT
   create a listener or detached worker.
2. **Worktree membership.** Only the user's private registry can authorize
   access for a connected assistant. The server MUST apply the
   [registered model checks](../../../src/continuous_assurance/model_workspace/design.md#registered-model-reads)
   before selecting a model.
3. **Bounded lookup.** The server MUST parse at most 64 KiB of local config.
   Paths are literal, with only Git-supported escapes decoded in quoted values.
   Includes, expansions and uncertain syntax leave backlinks unverified. For a
   separate Git directory without a verifiable backlink, a bounded probe of the
   source `.git` pointer can explain `corpus.workspace-layout-unsupported`. For
   a non-Git source or unrecognized worktree, the server MUST return
   `corpus.workspace-unassociated` with CLI recovery guidance.
4. **Shared admission checks.** The server MUST use the
   [recorded reader's bounded inspection](../../../src/continuous_assurance/corpus_runtime/design/recorded-reader.md#assistant-graph-inspection)
   to check the selected pair, layout, model identity, modeler revision,
   recorded evidence and readable scopes. Agents can use
   `ca modeler workspace inspect` and MUST NOT reproduce the checks. The server
   MUST reject malformed selections and return status for admitted models even
   without a readable graph. Status distinguishes `locally-verified`,
   `author-reported` and `inspection-only` evidence. An imported claim alone
   confers no qualification.
5. **Read boundaries.** The reader MUST pin authorized roots, refuse symlink
   traversal at each descriptor-relative open, retain safe relative link
   evidence and confine nested model links to their resource root. Denied files
   and changed roots cannot supply content. Installed tooling and the
   launch-selected modeler are separately trusted. Bounded capture MUST NOT run
   Git subprocesses because configuration and worktree references can lead
   outside the roots. The reader MUST reject conflicting repository URLs when
   local Git metadata permits comparison. Otherwise the association remains
   unverified without blocking content. Checkout freshness and maintenance
   eligibility remain unverified.
6. **Capture limit.** A connection supports at most 16 captures, including opens
   in progress. The server MUST reserve a slot before capture and release the
   reservation when the worker finishes, even after cancellation. Reads and
   closes of other workspaces MUST remain responsive.
7. **Authorization lifetime.** The server MUST recheck the registry entry,
   worktree membership and pinned directory identities immediately before
   retaining a capture and before each read, as shown in the
   [stdio lifecycle](stdio-lifecycle.mmd). It MUST discard a pending capture if
   its binding changes and reject stale or foreign handles with
   `snapshot-mismatch`. Closing a workspace invalidates its snapshot and
   cursors. Reopening captures current files independently.

## Adapter Execution And Projection

The adapter MUST respect the [MCP contract and validation boundaries](../../../contracts/continuous-assurance/corpus-mcp-query.md#contract-and-validation-boundaries).
Schema preparation, queries, conversion, validation and serialization MUST run
in a worker thread. Publishing schemas and descriptions MUST NOT acquire a
snapshot or reinterpret queries.

The `graph_query` description must explain how to get a snapshot using the
tools available to that client. Stdio clients open the workspace first and
can inspect status even when the model has no readable snapshot. Clients
with a preselected workspace can call `corpus_snapshot()` directly.

Both adapters share query, result and recovery text. The operating contract
MUST distinguish the two [snapshot mismatch](../../../contracts/continuous-assurance/corpus-mcp-query.md#completion-and-recovery)
procedures. Only stdio exposes `open_workspace` to reopen the worktree.
Clients with a preselected workspace retrieve its active snapshot instead.

Presentation work MUST remain proportional to the bounded Graph Access result.

1. **Validation once per layer.** The adapter MUST validate each successful
   graph page once against schema, knowledge and topology rules before
   constructing the response. At dispatch it MUST check only the response
   wrapper. The common envelope MUST contain detached copies of mutable fields.
2. **Definitions and search.** The registry projector MUST accept only a bounded
   definition without access to snapshots, source readers or graph traversal.
   The search projector MUST convert a validated match without lookups, text
   processing or knowledge interpretation metadata. It preserves ownership,
   original excerpt offsets and repository/path citations. The adapter MUST use
   the node and Facet totals from Graph Access and MUST NOT
   infer them from a page.
3. **Connections.** Endpoint filters MUST pass through to Graph Access. The
   projector MUST preserve `connection_scope` on every page, including empty and
   incomplete results. It MUST NOT reclassify endpoints or
   filter returned pages.
4. **Reports.** Graph Access owns population selection, aggregation and absence
   decisions. The adapter MUST preserve scalar rows, `report_scope`,
   `denominators` and `measurement_complete` without rescanning. It MUST reject
   absence rows and known denominators on incomplete measurements. Facet IDs
   identify the authored content. The adapter MUST NOT infer applicability or
   disposition from prose.
5. **File evidence.** The adapter MUST follow the [file evidence presentation rules](../../../contracts/continuous-assurance/corpus-mcp-query.md#file-evidence-presentation).
   Graph Access owns file binding and consumer selection. The adapter MUST reuse
   match, support, endpoint and knowledge checks without resolving another
   identity or reading a source file.

## Retained Queries

1. **Capture consistency.** Results and interpretation metadata MUST come from
   the same retained handle. The shared query interface MUST remain
   transport-neutral and usable without metadata. Adapters own field
   selection and conversion.
2. **Complete units.** The adapter MUST measure projected candidates under the
   [context page bounds](../../../contracts/continuous-assurance/corpus-mcp-query.md#focused-content-with-context)
   without another query or source read. After projection it MUST reuse Graph
   Access checks for full endpoint content, predicate definitions, evidence and
   requested provenance.

## Verification Without Repeated Compilation

Tests of adapter response shaping and rejection MUST use controlled query
results. The shared runtime suite owns admission, preparation and filesystem
checks. The compiler suite owns compiler-rule coverage. Adapter tests MUST NOT
duplicate those compiler checks.

1. **Discovery.** Tests MUST check each adapter's startup guidance against its
   advertised workspace tools and required snapshot arguments.
2. **Capture lifetime.** The stdio suite MUST use a small model with prior
   real policy validation. The server MUST prepare each readable capture
   exactly once and serve queries without rerunning policies or reparsing.
   Reopening a workspace can capture edits without changing earlier results.
   Closing one handle leaves other captures readable.
3. **Process isolation.** The suite MUST qualify startup rejection, protocol-only
   stdout, diagnostic stderr, EOF and independent captures across processes
   reading the same or different checkouts.
4. **File evidence.** The suite MUST reuse one stdio capture for file, graph and
   Markdown checks. Coverage for explicit local locators MUST include both
   consumer kinds, original supports, revision qualification and incomplete
   retrieval. The suite MUST check matches, continuation, work cutoff, empty
   results and rejection of a changed request without another preparation.
5. **Graph and Markdown fidelity.** The suite MUST compare results with
   direct Graph Access for registry context, captured column order, focused
   knowledge, endpoint ownership and direction, summary support, evidence,
   reports, literal search, bounded paths and continuation after cache
   eviction. It MUST check raw text and separate metadata, expected kinds,
   paged Unicode text, foreign snapshots and foreign cursors.
6. **Client investigation.** The executable investigation MUST use returned
   identities and unchanged continuation arguments. The stdio suite MUST
   validate each call and answer in the investigation against the advertised
   schemas. Size comparisons MUST identify the serialization and count MCP
   text once. Character and byte counts do not measure model tokens.
7. **Projection and packaging.** Projection tests MUST cover nested knowledge,
   declared empty collections, coordinate omission, all definition categories
   and endpoint combinations, absent optional constraints, explicit false values
   and rejection without partial output. Server qualification MUST also cover
   import boundaries and the CLI. Process and wheel checks MUST run
   sequentially. Wheel checks reuse the repository's shared build.
