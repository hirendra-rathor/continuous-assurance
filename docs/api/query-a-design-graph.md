# Querying A Captured Corpus

`continuous_assurance.graph_access` provides the shared in-process query service
for Design Explorer and other consumers. Construct `GraphAccess` once for a retained
`CorpusSnapshot`, then send `GraphQuery` requests. The service holds an indexed
projection of the captured graph; each answer contains detached records that a
consumer may render without gaining access to the mutable index.

Prepare the [repository environment](../../DEVELOPMENT.md#prepare-the-environment)
and a `SourceSelection` and `tooling_root` using the
[compilation guide](read-and-compile-system-models.md). Replace the illustrative identities
below with identities declared by that selected corpus. If `build.snapshot` is
null, inspect the build report and resolve its unavailable prerequisites before
constructing Graph Access.

```python
from continuous_assurance.corpus_snapshots import build_corpus
from continuous_assurance.graph_access import GraphAccess, GraphQuery, GraphSelection

build = build_corpus(selection, tooling_root=tooling_root)
if build.snapshot is not None:
    graph = GraphAccess(build.snapshot, tooling_root=tooling_root)
    answer = graph.query(GraphQuery(
        snapshot_id=graph.snapshot_id,
        operation="select",
        selection=GraphSelection(
            system="model:system",
            area="area:architecture",
            node_kind="facet",
        ),
    ))
    payload = answer.to_payload()
```

The shared builder owns capture, compilation, validation, and qualification.
`GraphAccess` accepts the immutable `CorpusSnapshot` from that build result,
builds indices, and retains the snapshot. Import a serialized build through
`CorpusBuildResult.from_payload` before constructing query access; that boundary
checks its schemas, captured bytes, locations, and association with the report.
`GraphAccess` loads the installed query schema at construction. Queries read only
the retained data, including explanations and supporting file bytes. Editing a
corpus file, committing a new revision, or mutating a previous answer cannot
change that instance's answers.

Read `graph.describe()` once for snapshot and build identities, captured corpus
revisions, local tooling provenance, selected Semantic Area releases, and
available or unavailable Perspectives. Retain that description during an
investigation. Graph and lens answers carry the snapshot ID and answer-specific
scope and limits; they do not carry the snapshot's captured file inventory.
Build and validation reports retain the complete input bindings and execution
evidence. A captured corpus commit is distinct from a Source Reference's declared
evidence revision, which remains available through lookup. Snapshot IDs identify runtime captures; they do not replace source commit provenance.
For stdio MCP, [open the workspace](../../apps/corpus-mcp/stdio-operations.md#select-and-inspect-a-model)
and pass the returned `status.snapshot_id` to `corpus_snapshot` to retrieve the
description and workspace qualification. Only the adapter with a preselected
workspace accepts `corpus_snapshot()` without an ID. MCP projects query
results into compact records under the
[server exchange](../../contracts/continuous-assurance/corpus-mcp.md), without
adding a captured file inventory.

Discovery (`select` and `containment`) returns navigation records with identity,
classification, ownership, labels, authored headings, and source locations.
Listing Aspects does not retrieve their structured content. Use `lookup` for a
complete selected node or claim, or `detail="full"` on a selection or containment
query when a view needs several detailed nodes. Full retrieval retains the same
record and work bounds and supports pagination; changing `detail` requires a
new query without an old cursor. Registry queries also accept `detail`, as
described below. Other operations reject it.

## Finding Model Evidence For A Source File

Use a modeled Repository identity and an exact repository-relative source path:

```python
from dataclasses import replace
from continuous_assurance.graph_access import EvidenceFileSelection

request = GraphQuery(
    graph.snapshot_id,
    "file-evidence",
    source_files=(EvidenceFileSelection("repo:queue-source", "src/worker.py"),),
    selection=GraphSelection(perspective="perspective:architecture"),
    limit=50,
)
page = graph.query(request)
while True:
    for match in page.records:
        print(match["consumer_id"], match["evidence_pointer"], match["source_reference"])
    if page.next_cursor is None:
        break
    page = graph.query(replace(request, cursor=page.next_cursor))
```

Each match preserves an authored Aspect grounding edge or a Relationship Claim
and its evidence-list position. Use `lookup` or `context` on the returned
consumer identity to read the modeled meaning before assessing impact. The
response's `source_files` retains the requested files even when no matches exist.
Paths preserve case and Unicode; ranges in the Source Reference remain evidence
details and do not restrict file matching.

Lookup supports explicit `local-files` Source References. URI references yield
unsupported-evidence diagnostics when they could affect the answer. It uses only
the retained snapshot, so source files need not exist on disk. Supplying an
optional full commit ID in `EvidenceFileSelection.revision` records the intended
source revision with status `unverified`; it does not filter candidates or prove
that the model describes those bytes. Without a revision the status is
`not-requested`.

Retain all pages and inspect `complete`, `truncated`, unavailable Perspectives,
and diagnostics. A final page can remain incomplete after a work cutoff or an
unresolved evidence use. Even a complete empty result establishes only that the
selected snapshot has no matching authored evidence use; it does not establish
absence of semantic impact. Exact file bindings are inspected before unresolved
locators. Lookup diagnostics retain 20 located examples and counts of omitted
problems; narrow the selection when those counts are nonzero.
The [file lookup contract](../../contracts/continuous-assurance/corpus-interfaces.md#file-evidence-lookup)
defines request bounds, ordering, and diagnostic meanings.

## Discovering Knowledge By Text

Use `search` when a scenario phrase is known but its corpus identity is not:

```python
request = GraphQuery(
    graph.snapshot_id,
    "search",
    text="queued batch",
    selection=GraphSelection(node_kind="aspect"),
    limit=20,
    excerpt_limit=160,
)
page = graph.query(request)
```

Search returns one `match` per node in canonical identity order. Each record
identifies its node, readable label, selected available Perspectives, source
location, matched field, and original excerpt. Follow its identity with lookup,
graph navigation, or Facet/Aspect Markdown reading. A Facet and its Aspects may
each match because they are independently addressable. `total_records` counts
these matching nodes; `total_facets` counts their distinct Facets. A match's
`facet_id` is its own Facet identity, its owning Facet for an Aspect, or null for
other kinds. Those other kinds do not contribute to the Facet count. Totals
describe all pages of the bounded search and are both null while computation or
scope remains incomplete, including on the last page.

The Corpus MCP Server accepts the same search through MCP `graph_query`.
MCP preserves the match and completion fields and adds a repository/path
`citation` from the core location, omitting its parser span. Its
`nodes` dictionary is empty because matches carry their own identities and labels.

Matching uses NFC, case folding, and whitespace collapse before literal
substring comparison. The default order is title, heading, then prepared Markdown.
Set `search_fields=("heading", "title")` to change the inspected fields and their
precedence. The response echoes the effective list. For a declared field, use
`search_fields=({"content_field": "failures"},)` together with an
`aspect_kind` selection obtained from the registry. The core registry's
`field_types` inventory (`fields` in MCP) supplies valid top-level names. Search
includes that field's raw body and nested sections, excluding its heading and sibling fields. An absent optional
field contributes no text; an undeclared name is rejected. Search does not join
fields, interpret regex, or search unrelated captured files.
The [shared exchange](../../contracts/continuous-assurance/corpus-interfaces.md#lexical-discovery)
defines normalization, original-text mapping, and failure behavior.

`text` accepts 1–512 code points with non-whitespace content. `excerpt_limit`
defaults to 400 and accepts 1–2,000 original code points. An excerpt begins at
the match; a short limit may show only part of the phrase. It contains no
inserted ellipsis or paraphrase. `excerpt_offset` counts original Unicode code
points within the searched field. For named content fields, the body begins
after the heading's line ending and retains leading blank lines.
`excerpt_complete` is true only for the entire matched field, so read the owning
knowledge before interpreting qualifications.

`max_work` charges each candidate, including filtered candidates, and every
inspected chunk of at most 4,096 original code points. Concrete Aspect, Facet,
Perspective, system, area, or repository selectors use indexed membership to
narrow the candidate inventory; kind-only and unrestricted queries scan all
nodes. Remaining filters still charge rejected candidates. `limit` bounds page size.
Continue with the unchanged request and returned cursor; pages expose the same
bounded computation, including after cache eviction. `truncated` with
`max-work` means the computation stopped. Narrow the selection or increase the
supported work bound and start without a cursor to inspect more text. Empty
results retain availability and computation limits and do not establish that
the corpus contains no relevant knowledge.

## Reading Authored Markdown

Use the `markdown` operation with a discovered Facet or Aspect identity. A Facet
returns its complete captured file; an Aspect returns its H2 and all nested
content up to the next document-level H2 or EOF. Its local evidence is included;
a following Relationships section and neighboring Aspects remain separate.
Links, whitespace, line endings, code blocks, and Mermaid source are unchanged.
Preparation retains these extents separately from declaration locations, so
queries do not parse Markdown or read the checkout.

```python
from dataclasses import replace

request = GraphQuery(
    graph.snapshot_id,
    "markdown",
    identity="perspective:architecture:decision/queue-capacity:choice",
)
chunks = []
while True:
    page = graph.query(request)
    chunks.append(page.records[0]["text"])
    if page.next_cursor is None:
        break
    request = replace(request, cursor=page.next_cursor)
authored_markdown = "".join(chunks)
```

The default `markdown_limit` of 200,000 Unicode code points fits ordinary corpus
documents, including Facets larger than the 65,536-byte `content` default.
The shared query accepts limits from 1 to 1,000,000. Every page is valid Unicode,
though a Markdown block or CRLF pair can cross pages. Concatenate only `text`
without adding separators. `offset` and `total_characters` locate each chunk
within the selected extent; `location` identifies that extent for citation.
An incomplete page has `complete: false` and `next_cursor`. Keep the identity,
snapshot, operation, selection, and bounds unchanged when continuing.

The Corpus MCP Server exposes this query through the generic MCP `graph_query`.
For readable MCP output, use `read_facet(snapshot_id, facet_id, cursor?)` or
`read_aspect(snapshot_id, aspect_id, cursor?)`. They check the expected identity
kind and return unchanged authored Markdown in `content[0].text`.
`content[1].text` contains labeled snapshot, identity, and continuation metadata;
`structuredContent` includes the same Markdown in `text` alongside those metadata fields.
The tools use the shared default page size. They add no graph relationships and
do not expand links. Direct Graph Access retains captured-byte `content`
reads and syntax-fact `document` reads. MCP accepts `content` with semantic focus
and rejects `document` and file-path selection.

## Reading Connections And Explanations

`registry` returns captured definitions, including predicates without instances.
Use `registry_category="predicate"` for their authored meanings and directed
endpoint constraints. Add `registry_id` to retrieve one known definition, or
`selection=GraphSelection(area="area:architecture")` to discover definitions
owned by that captured area. The area filter excludes universal definitions;
registry queries accept no other selection axis or corpus `identity`.
Discovery uses the common record and work bounds. Registry records preserve
the compiler's `registryRecord` exchange and do not establish corpus availability.

For more context, request `detail="full"` with both `registry_category` and
`registry_id`. Read `records[0]["context"]["text"]` and follow `next_cursor`
without changing the request. The context contains the retained defining section
or declaration, with Unicode offsets and the same `markdown_limit` as Markdown
reads. An unknown ID, incompatible category or area, and missing retained context
produce distinct errors; none returns an invented explanation or reads live
files. Conversational policy belongs in the separate
[corpus lens service](predefined-graph-queries.md).

Select a concrete identity for lookup, containment, connections, connection-based
reports, paths, content, or provenance. A concrete selection can supply the focus
when `identity` is omitted. Connections from a Perspective or Facet include
connections incident on its owned descendants; path traversal starts at the
selected node itself.

Use `context` when an investigation needs complete focused knowledge and its
direct support together. Select 1–20 discovered Aspects, or 1–20 Relationship
Claims, through `identities`:

```python
request = GraphQuery(
    graph.snapshot_id,
    "context",
    identities=("perspective:architecture:decision/queue-capacity:choice",),
    include_provenance=True,
    max_response_bytes=65536,
)
page = graph.query(request)
```

Aspect context defaults to both directions and authored claims plus typed content
references. Its `nodes` dictionary includes complete selected and endpoint
content; `predicates` and `evidence` contain the distinct supporting definitions
and full Source References. Selecting claims returns only those claims and
rejects connection filters. An actual Facet endpoint includes its owned Aspects.
Context does not follow further relationships from endpoints or slice authored
fields. Use `read_aspect` or `read_facet` in MCP for unchanged captured Markdown.

Follow the ordinary cursor loop below, preserving all request options. Each
context page repeats any selected content and support needed to interpret it.
`limit` counts connections, `max_work` also charges support assembly, and
`max_response_bytes` bounds serialized JSON including its envelope. A
`response-too-large` rejection means the complete selected content or one
connection with its support cannot fit; narrow the IDs or raise the bound and
restart. Work or availability gaps remain visible in the completion metadata.
Each page replays the bounded context computation. When consuming the complete
result, keep `limit=50` or increase it up to 200 to reduce repeated assembly and
shared content; a smaller limit reduces returned connections without reducing
that computation. The byte bound still applies to each page.

```python
from dataclasses import replace

request = GraphQuery(
    graph.snapshot_id,
    "connections",
    identity="perspective:architecture:subsystem/queue",
    direction="incoming",
    source_perspective="perspective:architecture",
    target_perspective="perspective:architecture",
    categories=("relationship-claim", "content-reference"),
    limit=20,
)
page = graph.query(request)
while page.next_cursor is not None:
    # Retain earlier records when accumulating a view across pages.
    request = replace(request, cursor=page.next_cursor)
    page = graph.query(request)
```

This request selects incoming connections whose stored source and target both
belong to the Architecture Perspective. Use different Perspective IDs to select
cross-Perspective connections, or omit either selector to leave that endpoint
unrestricted. These filters apply to `connections` and to `report` with
`report_kind="connections"` or `report_kind="unconnected-facets"`. They combine
with the focus, category, and predicate filters before measurement or pagination.
A nonempty predicate filter excludes content references because they have no
predicate.
Incoming traversal does not swap the selectors. To inspect the reverse authored
pair, swap their values and choose the corresponding focus.

For a `connections` query, read `page.connection_scope` for the resolved focus and
effective filters, even when no records match. An empty page establishes no
matching connections only when `complete` is true. An unavailable selected Perspective is an error;
uncertain membership or a work limit leaves an incomplete result with an unknown
total. Continue with unchanged selectors and the returned cursor. Pagination
does not extend the original work budget, including work spent on rejected
candidates.

Every connection retains its stored source and target. Incoming traversal never
creates an inverse claim. A `relationship-claim` includes the authored identity,
predicate, conditions, optional context, evidence, and location. A
`content-reference` includes its content pointer, location, and captured source
excerpt as `context`; it has no invented predicate or claim identity. Structural
connections retain their compiler-defined predicate and origin.

The result's `nodes` dictionary supplies compact metadata for every returned
endpoint and the owning Facets of Aspect endpoints. Use `nodes[identity].label`
for an endpoint name, and an Aspect's `owner` to find its Facet's label. Entries
retain classification and source locations; labels fall back to the canonical
ID when no heading or string title exists. Paths, dependency edges, claim
lookup, and rollup supports use the same dictionary. Only the current page's
endpoints and necessary owners are resolved from the retained index. Discovery,
node lookup, registry, content, provenance, and report results carry `nodes: {}`
without performing that resolution. Graph reachability and the order of a
returned path do not establish temporal execution order.
For `dependencies`, include `structural` in `categories` and leave `predicates`
empty or include `depends-on`. Incompatible filters raise `invalid-query`.

`summaries` groups Aspect connections by their containing Facets and retains the
underlying records in `supports`. Those records use `category: derived`.
Authored whole-Facet claims remain `relationship-claim` records. Summary counts
describe the returned bounded support set; check completeness before treating a
count as exhaustive.
`support_limit` caps nested supports across a page (default 200, maximum 2,000).
A large summary continues through `next_cursor`; its `support_offset` and
`total_supports` identify the chunk within the bounded group. Accumulate
supports for the same Facet pair, connection category, and predicate. The
top-level `limit` still caps the number of records on the page.

`content` with a node or claim identity returns the bytes of its captured source
span. With `source=FileSelection(...)`, it returns a captured file and requires
an available Perspective selection. A semantic file must belong to that
Perspective's validation closure, even if it was also selected as supporting
content. Files captured solely as `supporting` may be opened in any available
Perspective; they do not establish semantic scope. Identity-based content reads
also cover Semantic Area manifests directly from their retained bytes.
Content records use base64, byte offsets, and a total byte count, so binary files
and UTF-8 characters split across pages survive concatenation. `provenance`
returns the identity's location and evidence references without opening content.

## Reporting Inventories And Missing Connections

Use `operation="report"` with a required `report_kind` to measure retained graph
facts before retrieving their supporting records:

| `report_kind` | Request and result |
| --- | --- |
| `kinds` | Supply ordinary node `selection`, without `identity`, to count populated node, Facet, and Aspect kinds. Use `registry` to discover definitions without instances. |
| `connections` | Supply the same focus and filters as a connection query. Counts distinguish occurrences, directed Aspect pairs, and directed owning-Facet pairs, with exclusions for endpoints that cannot participate in each pair measure. |
| `unconnected-facets` | Focus on a Perspective or Facet to find Facets with zero matches across the combined connection filters. Several categories form one union; query them separately to measure absence in each category. |

For example, count connections within the Architecture Perspective:

```python
request = GraphQuery(
    graph.snapshot_id,
    "report",
    report_kind="connections",
    identity="perspective:architecture",
    source_perspective="perspective:architecture",
    target_perspective="perspective:architecture",
    direction="outgoing",
    categories=("relationship-claim", "content-reference"),
)
page = graph.query(request)
```

Retain `page.report_scope`, `page.selection`, and `page.denominators` with the
rows. Repeated pointers or claims can increase occurrences without adding a
distinct pair. Kind families can overlap; adding their counts does not yield a
total population. The [report contract](../../contracts/continuous-assurance/corpus-interfaces.md#inventory-and-connection-reports)
defines the counting units and denominators.

Follow the earlier cursor loop to collect every page, preserving the mode and
filters. `page.measurement_complete` describes the measurement across all pages,
so it can be true while `page.complete` is false and another page remains.
If measurement is incomplete, count rows are lower bounds, denominators and
`total_records` are null, and no absence rows are returned. Completeness applies
to the whole report: a relevant scope or identity gap suppresses every absence
row, including Facets whose own connections were fully inspected. Narrow the
focus or endpoint filters to isolate the population of interest; for a work
cutoff, narrow the query or increase `max_work` and restart without a cursor.

Retrieve supports with `connections` under the same filters, removing
`report_kind` and any report cursor. For instances behind kind counts, use
`select` with the same selection. Follow an absent `facet_id` through `markdown`
or MCP `read_facet` to inspect authored applicability, exclusions, or outstanding
work. Counts and measured absence do not decide whether a relationship should
exist or assign a disposition from prose.

## Handling Availability And Bounds

Use `document` with a node identity or a captured file selection to retrieve
heading, link, and code facts for its Markdown file. Each `document-fact` record
retains the normalized fact's ID, heading ancestry, and source span. This gives
readers an outline and ordinary navigation targets without another semantic
parser. Facts remain in authored order across pages; `limit` bounds returned
facts and `max_work` bounds inspected syntax facts. Read the matching text through
`content`. Missing normalized Markdown returns `content-unavailable`, including
binary files whose bytes remain readable. File selections obey the same
Perspective availability and capture-role checks as content reads.

An explicit `corpus:` link also carries `target_identity` when its canonical
destination is available and unambiguous. Root-relative addresses resolve within
the declaring system context. Ordinary relative links retain only their authored
target; neither resolution creates a Content Reference or Relationship Claim.

`GraphAccessError.code` distinguishes rejected queries from successful empty
answers. A request naming an unavailable Perspective fails with
`scope-unavailable`. An unrestricted selection or reverse-impact traversal may
reach unavailable Perspectives; it omits their records and reports their IDs
and diagnostics. Independently validated scopes remain queryable when the
whole compilation is partial. Snapshot consistency validation does not certify
publication or rerun semantic policies.
Uncited Source References remain accessible through Perspectives declared in
their captured context. Missing or ambiguous endpoints and nodes with no
derivable scope produce explanatory diagnostics and make a result incomplete
when they can participate in the requested selection. An unowned repository
does not affect an Aspect selection or a selection of one known Perspective;
it remains disclosed by broad repository or unrestricted selections.
Omitted Perspective availability evidence never grants browsing access.

Check `complete`, `truncated`, `limit_reasons`, `unavailable_perspectives`, and
`next_cursor` together. Pagination limits emitted records, nested supports,
content bytes, or Markdown code points;
traversal limits bound inspected candidates and path depth. A final page is
complete only when the bounded search exhausted its candidates and encountered
no unavailable scopes. Accumulating earlier pages remains the caller's job.
`has_more` and `truncated` can both be true; consuming the last available page
of that computation still leaves `complete: false` and `total_records: null`.
Retain diagnostics even on complete results: available Perspectives can carry
validation findings that do not make the query incomplete.
Completed graph computations are reused within a bounded instance cache.
Eviction can require recomputation, but a continuation still addresses the
same result with the same work bound. Content pages read retained byte ranges.
To explore beyond a traversal limit, narrow the query or raise a bound within
the contract's ceilings, then start a new query.

The [exchange contract](../../contracts/continuous-assurance/corpus-interfaces.md#graph-query-exchange)
defines operation semantics, limits, ordering, and error codes. The
[design index](../../src/continuous_assurance/graph_access/design/index.md) connects
the implementation and verification views.
