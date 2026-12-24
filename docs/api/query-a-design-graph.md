# Query a Design Graph with Python

## Contents

1. **[Open a graph snapshot](#1-open-a-graph-snapshot)**
2. **[Find a decision and inspect its evidence](#2-find-a-decision-and-inspect-its-evidence)**
   - [2.1. Search the model and read each page](#21-search-the-model-and-read-each-page)
   - [2.2. Read the decision and its supporting claims](#22-read-the-decision-and-its-supporting-claims)
   - [2.3. Check completeness before drawing conclusions](#23-check-completeness-before-drawing-conclusions)
3. **[Choose the next operation](#3-choose-the-next-operation)**
   - [3.1. Refine a search](#31-refine-a-search)
   - [3.2. Interpret a context query](#32-interpret-a-context-query)
4. **[Check the original wording and source evidence](#4-check-the-original-wording-and-source-evidence)**
   - [4.1. Read authored Markdown](#41-read-authored-markdown)
   - [4.2. Find evidence for a source file](#42-find-evidence-for-a-source-file)
   - [4.3. Inspect captured files](#43-inspect-captured-files)
5. **[Explore relationships](#5-explore-relationships)**
   - [5.1. Follow connections](#51-follow-connections)
   - [5.2. Look up a definition](#52-look-up-a-definition)
   - [5.3. Measure connections and gaps](#53-measure-connections-and-gaps)
6. **[Use the graph from an MCP client](#6-use-the-graph-from-an-mcp-client)**

<a name="start-with-a-snapshot"></a>

## 1. Open a graph snapshot

Use the Python `GraphAccess` API to trace a design decision to the
evidence behind it. [Read a registered model or build a snapshot](read-and-compile-system-models.md)
to obtain `graph` and `tooling_root`. Each `GraphAccess` instance reads a fixed
snapshot, including the files captured for it. Reuse that instance to keep
the investigation consistent across queries, even if the checkout changes.
Prepare a new snapshot to examine a later revision.

- **Identify the scope.** Save `graph.describe()` with the results. It lists
  the snapshot, build, corpus revisions, tooling, Semantic Area releases and
  available Perspectives. When citing evidence, distinguish the snapshot
  ID from the model commit and the source revision cited by the author.
  Retain all three.
- **Retain the reports.** Each answer identifies its snapshot, scope and
  limits. The build and validation reports record the full inputs and
  execution evidence. Editing a returned record leaves the snapshot unchanged.

<a name="find-a-decision-and-inspect-its-evidence"></a>

## 2. Find a decision and inspect its evidence

The examples use one Python session to examine the decision to limit
[queue capacity](../../contracts/continuous-assurance/examples/corpus/model/architecture/decision/queue-capacity.md).
The first query searches for `bounded queue`. For a different system model,
substitute a phrase, Perspective and file path from that model.

To reproduce the results, [build a snapshot of the queue example](read-and-compile-system-models.md#use-the-queue-example).
Keep `graph`, `tooling_root` and the `pages` helper below in the same
Python session for the remaining queries.

### 2.1. Search the model and read each page

A query may return several pages. The `pages` helper retrieves each available
page by changing only the cursor. It reports diagnostics and identifies
results that remain incomplete after the last page.

```python
from dataclasses import replace
from continuous_assurance.graph_access import GraphQuery, GraphSelection

def pages(request):
    while True:
        page = graph.query(request)
        if page.diagnostics:
            print("Diagnostics", page.diagnostics)
        yield page
        if page.next_cursor is None:
            if not page.complete:
                print("Incomplete", page.limit_reasons, page.unavailable_perspectives)
            break
        request = replace(request, cursor=page.next_cursor)

search = GraphQuery(
    graph.snapshot_id, "search", text="bounded queue",
    selection=GraphSelection(node_kind="aspect"), limit=20, excerpt_limit=160,
)
matches = [record for page in pages(search) for record in page.records]
for match in matches:
    print(match["identity"], match["label"], match["excerpt"])
```

The search returns **Aspects**, each of which describes one part of a
subject. The document that groups a subject’s Aspects is its **Facet**.
Review the excerpts to identify the Aspect that describes the queue limit.
If the search returns no matches, check the scope and
[refine the search](#refine-a-search). In the queue model, the matching
Aspect is the **Choice** in the queue capacity decision.

### 2.2. Read the decision and its supporting claims

The next query uses the first match as its focus. Substitute the identity
of another match if its excerpt better describes the decision.

```python
if not matches:
    raise SystemExit("Choose a phrase from an available Perspective.")
focus_identity = matches[0]["identity"]
context = GraphQuery(
    graph.snapshot_id, "context", identities=(focus_identity,),
    include_provenance=True, max_response_bytes=65536,
)
for page in pages(context):
    print(page.nodes[focus_identity])
    print(page.records, page.predicates, page.evidence)
```

The selected node describes the decision. Read each connection in the
direction recorded by the author and check any conditions on the claim.
The Source References in `evidence` identify where to compare the claim
with the code at the cited revision.

To find tests intended to exercise the same behavior, use this
`focus_identity` with the [test-target query](predefined-graph-queries.md#42-check-which-tests-target-a-subject).

<a name="check-completeness-before-drawing-conclusions"></a>

### 2.3. Check completeness before drawing conclusions

An empty page can reflect a search limit or an unavailable Perspective.
Check both the scope and the work completed before concluding that the
snapshot contains no matching records.

- **Inspect every page.** Retain `diagnostics`, `complete`, `truncated`,
  `limit_reasons`, `unavailable_perspectives` and `next_cursor`.
  A complete result can include diagnostics. Conversely, the absence
  of a next cursor alone does not establish completeness.
- **Distinguish page limits from query limits.** The `limit` parameter caps
  the records on a page. Other page limits cap supporting records, bytes
  or characters. A cursor continues the original query with the same
  `max_work` and path depth. If the query exhausts its budget, `has_more`
  and `truncated` can both be true. Narrow the selection or raise the bound
  and restart without a cursor.
- **Check Perspective availability.** An explicit request for an unavailable
  Perspective raises `GraphAccessError` with code `scope-unavailable`. A broad
  query can omit unavailable Perspectives and report their IDs. Other
  Perspectives can remain readable after partial compilation. A missing or
  ambiguous endpoint affects completeness only when relevant to the selection.

<a name="choose-the-next-operation"></a>

## 3. Choose the next operation

Use the identity you selected as `focus_identity`. To change the focus,
select a new subject in the same snapshot.

| Goal | Operation and selection |
| --- | --- |
| Narrow a text search | [`search`](#refine-a-search) with a field, kind or area |
| Find available subjects | `select` with a `GraphSelection`, such as `GraphSelection(area="area:architecture", node_kind="facet")` |
| List children | `containment` with a discovered parent identity |
| Read a complete node or claim | `lookup` with the identity |
| Read complete focused knowledge and its direct support | [`context`](#interpret-a-context-query) with 1–20 Aspect IDs or 1–20 Relationship Claim IDs |
| Trace a file to the claims that cite it | [`file-evidence`](#find-evidence-for-a-source-file) |
| Read the original document or a section | [`markdown`](#read-authored-markdown) |
| Inspect related subjects or summarize their connections | [`connections` or `summaries`](#follow-connections) |
| Understand a declared term | [`registry`](#look-up-a-definition) |
| Count occurrences or find gaps | [`report`](#measure-connections-and-gaps) |
| Retrieve source locations, bytes or syntax facts | [`provenance`, `content` or `document`](#inspect-captured-files) |

`select` and `containment` return identities, labels, classification, ownership,
headings and locations. Request `detail="full"` for structured content across
multiple nodes. Only these operations and `registry` accept `detail`. A concrete
selection can supply the focus when `identity` is omitted.

<a name="refine-a-search"></a>

### 3.1. Refine a search

- **Choose the fields.** Search matches a literal substring after NFC
  normalization, case folding and whitespace collapse. It checks title,
  heading and prepared Markdown in order. Change precedence with
  `search_fields=("heading", "title")`. Fields are searched separately.
  Regular expressions and unrelated captured files are outside this search.
- **Select a declared field.** Combine `search_fields=({"content_field": "failures"},)`
  with an `aspect_kind` from the registry. Check `field_types` (`fields` in MCP)
  for valid top-level names. Search includes the raw body and nested sections,
  excluding its heading and sibling fields. Missing optional fields contribute
  no text. Unknown names are rejected.
- **Interpret the excerpt.** Use 1–512 code points with non-whitespace content
  for `text`. `excerpt_limit` defaults to 400 and accepts 1–2,000 original code
  points. The excerpt begins at the match and may cut it short. `excerpt_offset`
  counts original code points within the field, including leading blank lines
  after a named field’s heading. `excerpt_complete` covers the entire field.
- **Compare counts.** Results use canonical identity order. A Facet and its
  Aspects can each match. `total_records` counts nodes, `total_facets` counts
  distinct Facets and `facet_id` identifies the Facet or owner. Other kinds
  have no Facet ID. Incomplete scope or computation leaves both totals null.
- **Reduce work.** A concrete identity or area narrows the candidate set.
  Kind-only searches can scan every node. Rejected candidates and each
  inspected chunk of up to 4,096 characters count toward `max_work`.
  See [lexical discovery](../../contracts/continuous-assurance/corpus-interfaces.md#lexical-discovery).

<a name="interpret-a-context-query"></a>

### 3.2. Interpret a context query

Context covers the selected content and its direct support. Each page
repeats the selected nodes and required endpoints with their definitions
and evidence. A Facet endpoint includes its Aspects.

- **Aspect selection.** By default, the result includes authored claims and
  typed references in both directions.
- **Claim selection.** The result contains only the selected claims.
  A claim selection rejects connection filters.
- **Handle large responses.** For context queries, `limit` counts connections
  and defaults to 50, with a maximum of 200. Assembling each page consumes
  part of `max_work`. A response must fit the JSON envelope, the full content
  and the supporting records for at least one connection. For
  `response-too-large`, select fewer identities or raise `max_response_bytes`
  and restart.

## 4. Check the original wording and source evidence

Read a claim in its original document or start from a source path to
find the claims that cite it. Both operations use the captured snapshot.

<a name="read-authored-markdown"></a>

### 4.1. Read authored Markdown

The `markdown` operation retrieves the captured wording of a Facet or Aspect.
It can show context omitted from a search excerpt without reading a newer
version of the file from the checkout.

```python
request = GraphQuery(graph.snapshot_id, "markdown", identity=focus_identity)
authored_markdown = "".join(page.records[0]["text"] for page in pages(request))
print(authored_markdown)
```

A Facet returns the entire captured file. An Aspect returns its level-two
heading, nested sections and local evidence up to the next level-two heading
or end of file. Neighboring Aspects and a following Relationships section
remain separate. Links, spacing, line endings, code blocks and Mermaid are
preserved.

Use `location` for citations and `offset` and `total_characters` for position.
`markdown_limit` defaults to 200,000 Unicode code points and accepts 1–1,000,000.
A block or CRLF pair can cross pages. Join the text without separators.
MCP clients can call `read_facet` or `read_aspect` for the same text.

<a name="find-evidence-for-a-source-file"></a>

### 4.2. Find evidence for a source file

A `file-evidence` query identifies claims that cite a particular source file.
It searches references captured in the snapshot, so the file can be absent
from disk. Supply the modeled source repository ID and the case-sensitive
path relative to that repository.

```python
from continuous_assurance.graph_access import EvidenceFileSelection

request = GraphQuery(
    graph.snapshot_id, "file-evidence",
    source_files=(EvidenceFileSelection("repo:corpus", "src/worker.py"),),
    selection=GraphSelection(perspective="perspective:architecture"),
)
for page in pages(request):
    for match in page.records:
        print(match["consumer_id"], match["evidence_pointer"], match["source_reference"])
```

The queue example cites a fictional URI. For `src/worker.py`, expect
`corpus.graph-file-evidence-unsupported`. To find a matching claim, use
a source path that the model cites through a `local-files` reference.

- **Identify the citing claim.** Pass `consumer_id` to `lookup` or `context`.
  Each match preserves the grounding edge or claim and the position of
  the evidence within it. The result retains the requested `source_files`
  even if none match. Paths preserve Unicode, and matching covers the
  entire file regardless of cited line ranges.
- **Check the revision separately.** A full commit ID in `EvidenceFileSelection.revision`
  is reported as `unverified`. It neither filters nor verifies candidates.
  Omission gives `not-requested`.
- **Inspect gaps.** The lookup resolves explicit `local-files` references
  first and reports unresolved locations afterward. Relevant URI references
  can produce unsupported-evidence diagnostics. These retain 20 examples and
  a count of omissions, so narrow the search for more detail. A complete
  empty result establishes only that the snapshot contains no matching
  authored references.
  See the [file lookup contract](../../contracts/continuous-assurance/corpus-interfaces.md#file-evidence-lookup).

<a name="inspect-captured-files"></a>

### 4.3. Inspect captured files

- **Locations and evidence.** `provenance` returns a location and evidence
  references without reading content. Uncited Source References remain
  accessible through their declared Perspectives.
- **Bytes.** `content` returns the source span of a node or claim, including
  retained Semantic Area manifests. For a captured file use `source=FileSelection(...)`
  with an available Perspective. A semantic file must belong to its validation
  closure. A file captured only as supporting material is readable in any
  available Perspective. Decode each base64 chunk and join bytes before
  interpreting UTF-8. The default page holds 65,536 bytes.
- **Syntax.** `document` returns Markdown heading, link and code facts in authored
  order with IDs, heading ancestry and spans. It accepts a node or captured
  file with the same availability checks. `content-unavailable` can indicate
  missing normalized Markdown for a readable binary file.
- **Links.** Explicit `corpus:` links carry `target_identity` for unambiguous
  available targets. Root-relative addresses use the declaring system context.
  Ordinary relative links retain their authored targets. Neither creates
  a typed reference or claim.

## 5. Explore relationships

Follow one connection to check its meaning before counting similar
connections across the graph. For common questions about dependencies
or test targets, you can also [run a predefined query](predefined-graph-queries.md).

<a name="follow-connections"></a>

### 5.1. Follow connections

The `connections` operation retrieves references and claims involving a
selected subject. The following query finds incoming connections to the
queue subsystem. Substitute the subsystem identity and Perspective IDs
from the current snapshot.

```python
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
for page in pages(request):
    print(page.connection_scope, page.records)
```

- **Keep the authored direction.** Incoming traversal leaves source and
  target selectors in their stored order. Swap the selectors and adjust the
  focus for the opposite pair. Omit either selector to leave that endpoint
  unrestricted. The same filters apply to connection and unconnected-Facet
  reports before measurement and pagination.
- **Read the category.** A `relationship-claim` carries identity, predicate,
  conditions, optional context, evidence and location. A `content-reference`
  carries a pointer, location and excerpt. Filtering by predicate excludes
  content references. Structural connections retain their predicate and origin.
- **Name endpoints.** The page’s `nodes` dictionary includes endpoint labels,
  classification, locations and owning Facets. Follow an Aspect’s `owner`
  for the Facet label. A missing label falls back to the canonical ID.
  Paths, dependencies, claim lookup and summary supports use the same dictionary.
- **Check the focus.** Perspective and Facet connections include descendants.
  Path traversal starts at the selected node. Reachability and path order
  cannot establish execution order. For `dependencies` include `structural` in
  `categories` and omit `predicates` or include `depends-on`.
- **Accumulate summaries.** `summaries` groups Aspect connections by owning
  Facets. Records marked `derived` retain `supports`. Authored whole-Facet claims
  remain `relationship-claim`. Combine support chunks for the same Facet pair,
  category and predicate using `support_offset` and `total_supports`.
  `support_limit` caps nested supports across a page (default 200, maximum
  2,000). Check completeness before treating counts as exhaustive.

<a name="look-up-a-definition"></a>

### 5.2. Look up a definition

The `registry` operation returns definitions even when the model contains
no instances. Set `registry_category="predicate"` to inspect meanings and
endpoint constraints. Supply `registry_id` for a single definition and omit
the corpus `identity`. The only supported selection filter is `area`, which
excludes universal definitions.

For the defining section, supply both category and ID with `detail="full"`.
Read `page.records[0]["context"]["text"]` across pages using the Markdown
limits. Check for distinct errors for an unknown ID, mismatched category
or area, and unavailable retained context.

<a name="measure-connections-and-gaps"></a>

### 5.3. Measure connections and gaps

Set `operation="report"` to measure a selection. The required `report_kind`
specifies what to count and which filters apply.

| `report_kind` | Request and result |
| --- | --- |
| `kinds` | Supply ordinary node `selection`, without `identity`, to count populated node, Facet, and Aspect kinds. Use `registry` to discover definitions without instances. |
| `connections` | Supply the same focus and filters as a connection query. Counts distinguish occurrences, directed Aspect pairs, and directed owning-Facet pairs, with exclusions for endpoints that cannot participate in each pair measure. |
| `unconnected-facets` | Focus on a Perspective or Facet to find Facets with zero matches across the combined connection filters. Several categories form one union. Query them separately to measure absence in each category. |

Count connections within the Architecture Perspective using both categories.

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
for page in pages(request):
    print(page.report_scope, page.denominators, page.measurement_complete, page.records)
```

- **Keep the denominator.** Save `page.selection` and `page.report_scope`
  with each result. Repeated claims can increase occurrences without adding
  pairs. Kind families can overlap. See the [report contract](../../contracts/continuous-assurance/corpus-interfaces.md#inventory-and-connection-reports).
- **Check measurement separately.** `measurement_complete` can be true while
  records remain on later pages. An incomplete measurement returns lower
  bounds, null denominators and `total_records`, and suppresses all absence
  rows. Narrow the scope or increase `max_work` and start a new query.
- **Check the underlying records.** Use `connections` with the same filters,
  dropping the report kind and cursor. Use `select` for kind counts and
  `markdown` for a reported `facet_id`. Measured absence alone cannot establish
  that a connection should exist.

## 6. Use the graph from an MCP client

[Open the workspace](../../apps/corpus-mcp/stdio-operations.md#select-and-inspect-a-model)
and supply `status.snapshot_id` to `corpus_snapshot`. The
[MCP investigation example](../../apps/corpus-mcp/operations.md#runnable-investigation-example)
and [server exchange](../../contracts/continuous-assurance/corpus-mcp.md)
cover abbreviated records, citations and Markdown tools.

The [graph exchange](../../contracts/continuous-assurance/corpus-interfaces.md#graph-query-exchange)
defines operation semantics, limits, ordering and errors. See the
[component design](../../src/continuous_assurance/graph_access/design/index.md)
for the implementation behind the API.
