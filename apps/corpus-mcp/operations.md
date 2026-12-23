# Query The Selected Model

1. **Open the model.** Follow the [stdio selection procedure](stdio-operations.md#select-and-inspect-a-model).
   Call `open_workspace` before `corpus_snapshot`. If the workspace has no
   snapshot ID, use `corpus_status(workspace_id)` to diagnose the problem.
2. **Keep the evidence together.** Retain the snapshot ID, selection context,
   recorded validation, preparation provenance and available scope for the
   investigation. Use `selection_context.repository_ids` for graph selectors.
3. **Start over after edits or expiration.** Reopen the workspace to capture
   edits or recover from `snapshot-mismatch`. Restart the investigation with the
   new snapshot ID. Keep earlier answers separate and discard the old cursors.

## Discover Records And Follow Their Evidence

`graph_query` returns compact discovery records for `select` and `containment`.
Use `lookup` for one complete record, or `detail: full` on discovery for bounded
retrieval of several detailed nodes. Continue with the unchanged request and
`next_cursor`.
Record pages include a zero-based `offset`, `returned_count`, and `total_records`.
The total is null when computation or scope is incomplete, even after the last
available page. Summary groups can span pages; their support counters describe
progress within a group. Text and byte reads use their own character or byte
offsets and totals instead of outer record counters.
MCP nodes have flat identity, label, classification, and ownership fields. Full
content uses named typed values, lists, tables, and objects, retaining authored
qualifications and evidence. Generated repository/path citations appear on
explicit provenance, focused full definition context, and actionable diagnostics.
Direct Graph Access retains detailed source locations.
Connection, dependency, path, summary, and claim-lookup results include a `nodes`
dictionary keyed by canonical ID. It supplies endpoint labels and classification,
with the owning Facet identity, label, and dictionary entry for each Aspect.
Graph Access builds it from the returned page and retained graph metadata;
operations without graph records return `nodes: {}`. Stored `source` and `target`
remain unchanged during incoming traversal. Path `directions` describe traversal,
and neither order establishes temporal sequence. `summaries` groups connections
at their containing Facets and preserves bounded support; it does not generate
prose. Follow a support claim with `lookup` on the same snapshot, then follow its
evidence IDs. Completion flags describe query bounds, not knowledge sufficiency.
The [MCP contract](../../contracts/continuous-assurance/corpus-mcp-query.md)
defines published tool schemas and structured errors. Each error provides a
stable code, concise explanation, supported recovery action, and an argument
address where applicable. Tool descriptions retain response guidance for hosts
that do not expose output schemas to the model.

To narrow a `connections` query, supply `source_perspective` and/or
`target_perspective` from discovered Perspective IDs. These constrain the stored
source and target; incoming traversal does not swap them. Omit a selector to
leave that endpoint unrestricted. The filters combine with categories and
predicates before pagination; a nonempty predicate filter excludes content
references. Read the returned `connection_scope` to identify the effective
question, including on an empty page. An empty page establishes no matching
connections in that scope only when `complete` is true. Unavailable selectors are errors; unknown
membership or exhausted work remains visible as incompleteness. Preserve all
filters when following `next_cursor`.

### Interpret Empty Or Incomplete Results

Keep each submitted request beside its response and the snapshot context. This
preserves the question even when no records identify its focus or path target.
Use the [completion contract](../../contracts/continuous-assurance/corpus-mcp-query.md#completion-and-recovery)
to interpret the result before drawing a conclusion:

1. If the call is rejected, follow its structured recovery guidance. In particular,
   `scope-unavailable` requires inspecting `corpus_snapshot` or `corpus_status`
   and choosing an available scope or asking the operator to resolve preparation.
   A rejection is not a successful no-match result.
2. If `has_more` is true, retain the page and follow `next_cursor` with the same
   arguments. `truncated` can also be true; those pages contain only what the
   bounded computation discovered. Its final page remains incomplete. Increasing
   `limit` cannot extend the computation.
3. If the final page is incomplete, retain `limit_reasons`, unavailable
   Perspectives, and diagnostics. A missing cursor or zero returned records
   supplies no absence conclusion. Preserve validation findings too, including
   those carried by a complete query; use the returned completion fields rather
   than treating every diagnostic as a query gap.
4. If the query completes with no records across its pages, report no matches
   within that request's scope and restrictions. Preserve any returned
   `connection_scope` or `report_scope`. For reports, also apply the measurement
   rules below; completion does not establish whether the modeled knowledge is
   sufficient.

For an empty path query with `max-depth`, first check whether its connection
categories and predicates express the question. Discover and read predicate
meanings through `registry`, then start a new request with the intended filters.
A complete empty result from that narrower request does not settle the original
broader search. Nonempty predicate filters exclude Content References, and
`selection.perspective` constrains the focus rather than fencing every traversed
node. Endpoint Perspective selectors apply to connections and their reports,
not paths.

Choose `max_depth` for the number of edges the investigation needs to explore,
within the supported 1–8 range. If that depth cuts off eligible paths, retain the
limitation or increase the bound and restart without a cursor. For `max-work`,
narrow the focus or filters, or raise `max_work` within 1–50,000 and restart.
Filtered candidates still consume work, so narrower filters need not eliminate
the cutoff. For lexical queries, use the kind and field selection procedure in
[Search For Knowledge](#search-for-knowledge); a complete literal miss does not
establish that no relevant knowledge exists.

### Measure Inventories And Inspect Missing Connections

Request `operation: report` with `report_kind: kinds` and an ordinary selection
to see which node, Facet, and Aspect kinds have retained instances. To count
connections by category and predicate, use `report_kind: connections` with the
same focus and filters as an ordinary connection query. Preserve `report_scope`
and `denominators` when recording the result. Occurrences, distinct Aspect pairs,
and distinct owning-Facet pairs answer different questions; repeated pointers
or claims can increase occurrences without adding another pair.

Use `report_kind: unconnected-facets` with a Perspective or Facet focus to find
Facets with zero matches across the selected filters. Several categories form
one union; run separate queries for absence in each category. Require
`measurement_complete: true` before interpreting an absence, and consume every
page. Incomplete measurements withhold absence rows and use null denominators;
an empty response under those conditions supplies no coverage conclusion.

Replace the report operation with `connections` and remove `report_kind` to
inspect its supports under the same filters. Follow an absent `facet_id` with
`read_facet` to read authored applicability or outstanding work. Counts cannot
decide whether a relationship ought to exist. Composition and responsibility
views require an appropriate declared predicate and authored claims; choose
that predicate explicitly for existing `summaries` after reading its definition.

### Read Governing Definitions

Use `operation: registry` to discover definitions, optionally with
`registry_category` and `selection.area`. Supply category plus `registry_id` for
one definition; add `detail: full` for captured definition context. Registry
records contain authored meanings and directed predicate endpoint pairs. Full
context also includes its defining repository/path citation. Aspect Kind records
include their canonical owning `facet_kind`.
Their compact response omits coordinate spans and has `nodes: {}`.
Read full context from `records[0].context.text` and follow `next_cursor` under
the unchanged request; `markdown_limit` bounds its Unicode text pages. Definitions
remain discoverable without instances and do not establish corpus availability.
Direct Graph Access registry queries retain the full internal records and locations.

### Search For Knowledge

Use `graph_query` with `operation: search` and `text` to discover identities from
a phrase. Matches retain their original excerpts, field names, selected available
Perspectives, and semantic identities. `excerpt_limit` bounds each excerpt;
`max_work` bounds the scan. Continue with the unchanged request to page that same
bounded computation, then read the matching knowledge before interpreting it.

When broad searches mostly match repeated qualifications, discover the relevant
Aspect Kind and its `fields` inventory through registry. Supply that kind in
`selection.aspect_kind` and use, for example,
`search_fields: [{"content_field": "failures"}]`. The search scans that field's raw
body, including nested sections, and reports `field: content` with the field name.
Its heading and sibling fields are excluded. Full lookup and reading still supply
qualifications and evidence needed to interpret the passage. Omit `search_fields`
to search title, heading, then Markdown; the response echoes this effective order.

Read `total_records` as matching nodes and `total_facets` as distinct Facets across
those matches. A Facet and several of its Aspects can contribute multiple nodes
but only one Facet. Both totals remain null when work or scope is incomplete.
`excerpt_offset` locates the passage within the original searched field, and
`citation` identifies its captured repository and path.

### Read Authored Markdown

To read authored explanations, use `read_facet(snapshot_id, facet_id)` or
`read_aspect(snapshot_id, aspect_id)` with a canonical identity from discovery.
A Facet read includes its title, all Aspects, and Relationships. An Aspect read
includes its H2, nested content, and local evidence, stopping before the next
H2 or at EOF.
The tools return unchanged Markdown in `content[0].text`. `content[1].text`
contains labeled identity and continuation metadata. `structuredContent` includes
the same authored Markdown in `text` alongside the paging metadata. Most documents fit the 200,000-character
default page. When `complete` is false, repeat the same call with `cursor` set
to `next_cursor`, concatenating only the first text blocks. Each chunk is valid
Unicode; Markdown blocks and CRLF line endings may cross page boundaries.

The shared `content` operation returns captured declaration bytes as base64.
MCP accepts `content` only with semantic focus and rejects the `document`
operation and `source` path argument.

## Runnable Investigation Example

This demo uses Design Graph, a Continuous Assurance tool created by Hirendra Rathor.

The
[MCP investigation example](../../contracts/continuous-assurance/examples/mcp-investigation.py)
follows a question such as “When does this queue admit a job?” Save the linked script or use its
copy in the checkout. Activate the [environment with MCP support](../../docs/user/install-toolkit.md),
then give the script the registered source worktree and a search phrase from its model.

```sh
python /path/to/mcp-investigation.py \
  --source-root /path/to/modeled-source \
  --tooling-root "$(ca resources)" \
  --text admission
```

The example uses the current Python environment and accepts an optional
`--modeler-root` override. It writes a JSON report to stdout and closes its server
process after the investigation. The report contains the snapshot description
and each complete MCP arguments object and
answer. Every graph call has the form `{"request": {...}}`; snapshot and reading
tools retain their own signatures. These recorded calls use server-returned
IDs and cursors, so they can be repeated while that snapshot remains available.

The example reports populated kinds, discovers Facet Kinds and actual Aspects,
then performs bounded literal search for a Facet. It follows one matching Facet to a contained Aspect,
discovers that Aspect Kind's field inventory, and demonstrates a search restricted
to its first declared field. That field choice illustrates the API; select fields
for their meaning when investigating a scenario. Search exchanges retain node
and distinct Facet totals and the matched passage's offset and citation.

The example reads the selected Aspect and retrieves incident authored claims
with complete endpoint knowledge, conditions, declared evidence, and provenance.
It follows one claim, derives both Perspective IDs from the returned endpoint
ownership, and queries incoming connections for that pair. It then reports
connections for the pair and finds Facets with no matches for the selected
category and predicate. When an absent Facet is returned, it reads that Facet's
authored text. It retrieves summaries using the chosen claim's predicate before
inspecting incoming paths from the claim's target to its source. These
observations do not assign applicability or expected edges.
Each continuation changes only `cursor`, retains earlier pages, and preserves
diagnostics, bounds, and unavailable scopes. A rejected call stops the example
with its structured recovery response; it never silently switches snapshots.

Read the returned claims and conditions to establish which rules apply. A search match
identifies text worth examining. When a query finds no evidence for the question, report the
limit of the captured scope. Structural dependencies describe how bodies of model knowledge
relate. Use authored claims and their source evidence to explain the order of operations in the
modeled system.
