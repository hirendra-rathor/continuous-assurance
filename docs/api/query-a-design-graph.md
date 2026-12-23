# Query a Design Graph with Python

Suppose a service rejects requests when a queue fills. Find the decision
that explains the limit, inspect the conditions and follow the evidence.
This example uses one system model throughout. Substitute a phrase,
Perspective or file path from the model under investigation.

## Start with a snapshot

[Read a registered model or build a snapshot](read-and-compile-system-models.md)
to obtain `graph` and `tooling_root`. Reuse the same `GraphAccess` instance
throughout the investigation. It reads the retained snapshot, including
captured files, even if the checkout changes. Prepare a new snapshot to
query newer content.

- **Check the scope.** Retain `graph.describe()` with the results. It identifies
  the snapshot, build, corpus revisions, tooling, Semantic Area releases and
  Perspective availability. The snapshot ID, model commit and source revision
  cited by an author have different meanings. Keep all three when citing evidence.
- **Keep the report.** Answers carry the snapshot ID, scope and limits. The
  build and validation reports retain complete input bindings and execution
  evidence. Edits to returned records leave the retained graph unchanged.
- **For an MCP client**, [open the workspace](../../apps/corpus-mcp/stdio-operations.md#select-and-inspect-a-model)
  and use `status.snapshot_id` with `corpus_snapshot`. For compact records,
  citations and Markdown tools, see the [MCP investigation example](../../apps/corpus-mcp/operations.md#runnable-investigation-example)
  and [server exchange](../../contracts/continuous-assurance/corpus-mcp.md).

## Find a decision and inspect its evidence

The following examples share the same Python session. Use one helper to
retrieve all available pages. Keep the request unchanged except for its cursor.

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

An **Aspect** describes one part of a subject. Its **Facet** is the document
that groups the subject’s Aspects. Review the excerpts before choosing a
match. The example uses the first match. If there are none, check scope
and [adjust the search](#refine-a-search) before proceeding.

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

Read the selected content, the direction and conditions on each connection,
and the Source References in `evidence`. Check cited source against the
revision the claim names. To ask a question such as “What tests target this?”,
use the same `focus_identity` with a [predefined query](predefined-graph-queries.md).

## Choose the next operation

| Goal | Operation and selection |
| --- | --- |
| Find available subjects | `select` with a `GraphSelection`, such as `GraphSelection(area="area:architecture", node_kind="facet")` |
| List children | `containment` with a discovered parent identity |
| Read a complete node or claim | `lookup` with the identity |
| Read complete focused knowledge and its direct support | `context` with 1–20 Aspect IDs or 1–20 Relationship Claim IDs |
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

### Check completeness before drawing conclusions

- **Inspect every page.** Keep `diagnostics`, `complete`, `truncated`,
  `limit_reasons`, `unavailable_perspectives` and `next_cursor`. Diagnostics
  can occur even on complete results. The last available page can be incomplete.
  A missing match means little until the selected scope is exhausted.
- **Separate page size from work.** `limit` caps returned records. Other
  page limits cap supports, bytes or characters. A cursor continues the
  original bounded computation. It cannot raise `max_work` or path depth.
  Both `has_more` and `truncated` can be true. For a work cutoff, narrow the
  selection or raise the bound and start without a cursor.
- **Handle unavailable scope.** An explicit unavailable Perspective raises
  `GraphAccessError` with code `scope-unavailable`. Broad queries can omit
  unavailable Perspectives and report their IDs. Missing or ambiguous endpoints
  affect completeness when relevant to the selection. Independently available
  Perspectives can remain readable during partial compilation.
- **Interpret a context page.** Aspect context includes both directions,
  authored claims and typed references by default. Each page repeats the
  selected nodes and necessary endpoints with definitions and evidence.
  Facet endpoints include their Aspects. Claim selection returns only those
  claims and rejects connection filters. Context stops at direct support.
- **Handle large responses.** Context `limit` counts connections, with a
  default of 50 and maximum of 200. Assembly counts toward `max_work` on
  every page. For `response-too-large`, reduce the selected identities or
  raise `max_response_bytes` and restart. Complete content and the supporting
  records for at least one connection must fit with the JSON envelope.

## Refine a search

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

## Find evidence for a source file

Use an exact, case-sensitive repository-relative path and the modeled source
repository ID. The file itself can be absent from disk.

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

- **Follow the consumer.** Use `lookup` or `context` with `consumer_id`.
  Each match preserves a grounding edge or claim and its evidence position.
  `source_files` retains the request even without matches. Paths preserve
  Unicode. Source line ranges do not restrict file matching.
- **Check the revision separately.** A full commit ID in `EvidenceFileSelection.revision`
  is reported as `unverified`. It neither filters nor verifies candidates.
  Omission gives `not-requested`.
- **Inspect gaps.** Lookup handles explicit `local-files` references. Relevant
  URI references can produce unsupported-evidence diagnostics. Exact bindings
  precede unresolved locators. Diagnostics retain 20 examples and omitted
  counts. Narrow the search for more detail. Even a complete empty answer
  establishes only the absence of matching authored uses in the snapshot.
  See the [file lookup contract](../../contracts/continuous-assurance/corpus-interfaces.md#file-evidence-lookup).

## Read authored Markdown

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

## Follow connections

To inspect references and claims pointing to a queue subsystem, substitute
the actual subsystem identity and Perspective IDs.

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

## Look up a definition

Use `registry_category="predicate"` with `registry` to inspect meanings and
endpoint constraints even without instances. Add `registry_id` for one
definition. The only selection axis is `area`, which excludes universal
definitions. Omit the corpus `identity`. A registered definition alone
establishes no available content.

For the defining section, supply both category and ID with `detail="full"`.
Read `page.records[0]["context"]["text"]` across pages using the Markdown
limits. Check for distinct errors for an unknown ID, mismatched category
or area, and unavailable retained context.

## Measure connections and gaps

Use `operation="report"` with a required `report_kind`.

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

## Inspect captured files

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

The [graph exchange](../../contracts/continuous-assurance/corpus-interfaces.md#graph-query-exchange)
defines operation semantics, limits, ordering and errors. See the
[component design](../../src/continuous_assurance/graph_access/design/index.md)
for the implementation behind the API.
