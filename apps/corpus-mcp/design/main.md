# Corpus MCP Server Design

This normative design specializes the product's
[Graph Access architecture](../../../product/design/architecture-specification.md#graph-access).
It defines assistant-owned stdio MCP consumption of authorized workspaces.
Requirements apply to the delivered implementation; this document alone does
not establish that a capability is implemented.

The [MCP exchange](../../../contracts/continuous-assurance/corpus-mcp-query.md)
defines compact presentation, discovery schemas, and actionable errors. The
adapter selects, converts, and validates response fields. `WorkspaceService`
retains the workspace snapshot and delegates query execution to Graph Access.

## Workspace Process

The assistant launches one project-independent `ca mcp serve` registration.
The installed CLI supplies its tooling resources; the standalone launcher requires
`--tooling-root`. A trusted launch may select an installed `--modeler-root`.
Startup validates all advertised schemas before accepting initialization. It does
not read a project or select a model. The official Python MCP SDK owns the stdio
connection. Protocol frames use stdout; logs use stderr. EOF releases every
capture. The server creates no listener or detached worker.

`open_workspace(source_root)` selects an absolute Git worktree root. The user's
private CA registry authorizes reads of the model recorded for each registered
clone from any assistant connected under that user. The session manager verifies
the candidate from the registered Git common directory. A main worktree matches
its own `.git` directory or the local `core.worktree` backlink of a separate
Git directory, as used by submodules. For a linked worktree, the common directory's worktree
record identifies the worktree and its Git pointers must lead back to that record
and common directory. Stale candidates are skipped, and multiple verified
registrations return `corpus.workspace-ambiguous` before model selection.
For a separate Git directory with no verifiable backlink, a bounded probe of
the source’s `.git` pointer distinguishes `corpus.workspace-layout-unsupported`.
This probe supplies diagnostic context. Model access requires the registered
metadata to identify the source. Local config parsing is bounded to 64 KiB
and uses literal paths, decoding only Git-supported escapes in quoted values.
Configuration includes, path expansions, and syntax whose interpretation cannot
be established by the bounded parser leave the backlink unverified.
An unrecognized worktree or non-Git source returns
`corpus.workspace-unassociated` with CLI recovery guidance.

The shared `capture_selected` operation validates the source/model pair, layout,
model identity, modeler revision, recorded evidence, and readable compilation
scopes. Agent Tools exposes it through `ca modeler workspace inspect`; an agent
must not reproduce this validation. Authorized directory identities are pinned
for acquisition. Descriptor-relative reads refuse symlink traversal at every
open and retain safe relative link evidence. Nested model links cannot escape
the model's resource root. A changed root or denied file cannot supply content.
Installed tooling and a launch-selected modeler are separate trusted resources.

Bounded capture does not run Git subprocesses, whose configuration and worktree
references can read outside the roots. It compares declared repository URLs with
safely read local Git metadata when comparable identities exist, rejecting a
mismatch. Otherwise it labels the repository association as unverified.
Unavailable Git metadata and syntax the bounded reader cannot interpret also
leave the association unverified; they do not prevent reading model content.
Current checkout freshness and maintenance eligibility remain unverified.
Locally verified qualification remains historical evidence. A passing claim
without a private local receipt is exposed as author-reported evidence with no
qualification. Status distinguishes `locally-verified`, `author-reported`, and
`inspection-only`; author-reported baselines do not establish maintenance
eligibility. Local provenance does not establish current checkout freshness.
Compilation does not run producer policies or establish a new validation pass. Malformed selection rejects the open operation; an admitted model with unusable content can return status without a graph.

The open result contains a workspace handle and status. Readable content also
has a snapshot handle. A connection retains at most 16 independent captures.
Queries use the existing Graph Access and projection contracts. Opening again
captures current files without mutating earlier snapshots. `close_workspace`
invalidates that workspace's snapshot and cursors. The session manager rechecks the private registry entry,
worktree membership, and pinned directory identities immediately before retaining
a capture and before serving a read. A changed binding discards a pending
capture. A stale handle returns `snapshot-mismatch` and the caller can reopen
to read the current selection. Handles from other connections are rejected.

The server reserves a slot before starting capture and releases the reservation
when the worker finishes, including after cancellation. While capture runs, the
connection can still read and close its other workspaces.

The [stdio lifecycle](stdio-lifecycle.mmd) shows when each check occurs.

## Adapter Execution And Projection

The adapter in `mcp._ContractMCPServer` MUST follow the
[MCP contract and validation boundaries](../../../contracts/continuous-assurance/corpus-mcp-query.md#contract-and-validation-boundaries).
Its schema preparation, query execution, conversion, validation, and response
serialization run in a worker thread, outside the event loop. The adapter
publishes schemas and tool descriptions without acquiring snapshots or
reinterpreting query semantics.

The `graph_query` description must explain how to get a snapshot using the
tools available to that client. Stdio clients open the workspace first and
can inspect status even when the model has no readable snapshot. Clients
with a preselected workspace can call `corpus_snapshot()` directly. Both
use the same query, result and recovery guidance.

Successful graph pages receive schema, knowledge, and topology validation in
`mcp_projection.validate_graph_result` before response construction. The dispatch
check validates the response wrapper without repeating that schema traversal.

`registry_presentation.project_registry_record` MUST accept only a bounded core
definition record. It has no snapshot, source reader, or graph traversal capability.
`search_presentation.project_search_record` MUST likewise convert a validated
match without lookup, text processing, or knowledge interpretation metadata.
It preserves ownership and original excerpt offsets and projects repository/path
citations from the core location. Graph Access owns both search totals; the
adapter MUST NOT count a page to infer the complete number of nodes or Facets.
Both projectors return detached mutable fields; the common projector owns the
result envelope and its validation. These boundaries keep presentation work
proportional to the result already returned by Graph Access.
Connection endpoint filters MUST pass through to Graph Access. The MCP projector
retains its `connection_scope` on every connection page, including empty and
incomplete results; it MUST NOT reclassify endpoints or filter a returned page.
Report requests likewise delegate population selection, connection aggregation,
and absence decisions to Graph Access. The projector retains scalar report rows,
`report_scope`, `denominators`, and `measurement_complete` without another scan.
Its result schema rejects absence rows and known denominators on incomplete
measurements. Report Facet IDs lead to existing authored reading. The server
does not classify prose into applicability or disposition states.

File evidence requests delegate all file binding and consumer selection to Graph
Access. The projector retains requested source files and revision qualification,
projects the full Source Reference as typed knowledge, and flattens the original
grounding edge or claim. It derives declaration citations from the returned
locations. Shared match/support checks and ordinary endpoint and knowledge checks
validate the page without resolving another identity or reading a source file.

## Retained Queries

`SnapshotQueries.query_with_context` acquires one retained access handle and returns
the core query result together with `GraphAccess.knowledge_context` metadata.
Both values describe the same retained capture. This internal operation is
transport-neutral: adapters own field selection and representation conversion. `SnapshotQueries.query` remains
the shared result interface for callers that do not need interpretation metadata.

For a context query, the adapter also supplies a page-size callback that projects
the candidate page and measures its serialized JSON. Graph Access uses that
measurement to page complete units. `SnapshotQueries` obtains each candidate's
interpretation metadata from the same retained handle; the callback performs no
new query or source access. Graph Access validates full endpoint content and the
coverage of predicate definitions, evidence, and requested provenance before
returning a page. MCP reuses those checks after the ordinary field projection.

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
   kinds, original supports, revision qualification, incomplete retrieval,
   matches, continuation, work cutoff, empty results and rejection of a
   changed request without another preparation.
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
