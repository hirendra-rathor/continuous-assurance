"""Assistant-facing graph guidance published as the live tool description."""


_PURPOSE = """Query knowledge, relationships, and captured source in an Assurance Corpus snapshot.

Use this read-only tool to discover what was modeled, retrieve structured knowledge,
navigate ownership and dependencies, investigate connections, and locate supporting
text and evidence. Every answer uses one retained capture; later file edits do not
change it."""

_QUERY_GUIDE = """Retain snapshot_id, selection_context and provenance, and reuse
that snapshot throughout the investigation.

Corpus glossary
---------------
A Repository supplies source and provenance. A Modeled System is the software
system described. A Semantic Area defines reusable kinds of knowledge. These are
independent axes. A Perspective applies one Semantic Area to one Modeled System.
A Facet is one identifiable body of knowledge in a Perspective; an Aspect is an
independently addressable part of a Facet. Ownership is Perspective → Facet → Aspect.
Facet Kinds and Aspect Kinds classify those units; they are not ownership levels.
A Relationship Claim is an authored, directed assertion with a registered predicate,
conditions and evidence. A Source Reference identifies declared supporting material.

Arguments and discovery
-----------------------
Supply one argument named request. Only request.snapshot_id and request.operation
are universally required. Other requirements depend on the operation. Omit schema
to use the shared query schema; there is no tooling_version argument. Unknown
arguments are rejected. Defaults are applied after validation, preserving omissions.
Begin with registry for kinds and predicates, select for corpus nodes, or search
for literal text. Reuse returned canonical IDs, not display labels or guessed IDs.
selection.repository accepts graph IDs from corpus_snapshot's
selection_context.repository_ids or select discovery. Repository URLs and the
repository storing model files are not interchangeable with a graph selector.

Operations
----------
| Operation | Inputs, work and result |
| --- | --- |
| registry | Discover captured node-kind, facet-kind, aspect-kind, predicate and value-set definitions, optionally using registry_category and selection.area. Supply registry_category plus registry_id for one definition; detail: full also pages its captured defining context using markdown_limit. Records preserve authored meanings, constraints, paired predicate endpoints and Aspect Kind facet_kind ownership. A citation accompanies full definition context only. Definitions may have no instances. Area filtering uses declared ownership and excludes universal definitions. Other selection axes, identity and nonempty predicates are rejected. Definition discovery does not establish Perspective availability. |
| select | Find corpus nodes satisfying selection. Navigation records supply identity, label, classification and ownership. detail: full adds each selected node's structured content and evidence. Rejects identity; use selection filters. Retrieve Relationship Claims through connections or lookup. |
| lookup | Read one focused node or authored Relationship Claim in full. Supply identity or a concrete focus selector; omit detail. A full Facet lookup contains that node's own structured knowledge, not all owned Aspects. Use containment for those Aspects or read_facet for the complete authored file. |
| containment | Navigate immediate children, owner, or both from a Perspective, Facet or Aspect, using outgoing, incoming or both direction. Does not recursively read descendants. Defaults to navigation; accepts detail: full. |
| connections | Retrieve connections incident on a node, including owned descendants when focused on a Facet or Perspective. direction, categories and predicates filter structural edges, authored Relationship Claims and typed content references. Optional source_perspective and target_perspective filter stored endpoint membership before pagination. |
| report | Supply report_kind: kinds, connections, or unconnected-facets. Kinds uses ordinary node selection without identity to count populated node, Facet, and Aspect kinds. Connections uses the ordinary connection focus and filters to count occurrences and directed endpoint pairs by category and predicate. Unconnected-facets requires a Perspective or Facet focus and returns Facets with zero matches across the combined connection filters, only when measurement is complete. |
| context | Supply identities containing 1–20 unique Aspects or 1–20 unique Relationship Claims. Aspect mode returns complete selected content with direct incident connections, defaulting to both directions and relationship-claim plus content-reference categories. Claim mode returns only selected claims and rejects explicit direction, categories and predicates. Each page includes complete endpoint content, predicate definitions, full Source References, and optional include_provenance citations. An actual Facet endpoint includes its owned Aspects; an owning Facet used only for navigation supplies metadata. No recursive relationship traversal or field slicing. |
| dependencies | Follow transitive structural depends-on edges from a Perspective or Semantic Area. outgoing follows what it depends on; incoming follows reverse impact; both explores both directions. categories must include structural; predicates must be empty or include depends-on. Work and depth bounds apply. Perspective edges follow declared Perspective dependencies; Semantic Area dependencies do not imply Perspective edges. These edges describe dependencies between bodies of model knowledge. Use authored claims to investigate behavior in the modeled system. |
| paths | Find bounded simple paths from focus to required target, with at least one edge and no repeated node. Returns ordered node IDs, original connections and separate traversal directions. direction, categories, predicates, max_depth and max_work bound the search. Only paths accepts target. Graph reachability and traversal order do not establish temporal order. |
| summaries | Aggregate connections at their containing Facets, retaining underlying records in supports. Derived rollups have category: derived; whole-Facet authored claims remain claims. These are graph summaries, not prose summaries. support_limit bounds nested support per page. |
| content | Read recorded declaration bytes for a discovered identity or concrete focus selector. Returns base64 bytes, byte offsets and total_bytes. This is captured content, not arbitrary filesystem access. Use read_facet/read_aspect for authored explanations. |
| markdown | Read unchanged authored text for an explicit Facet or Aspect identity. A Facet returns its complete file. An Aspect returns its H2 and nested content, including local evidence, through the next document-level H2 or EOF. markdown_limit bounds Unicode code points. Prefer read_facet/read_aspect for ordinary MCP reading. |
| provenance | Locate a focused node or claim and return its citation and evidence references without opening them. Follow each evidence identity using lookup for structured details and declared evidence revisions. |
| file-evidence | Supply source_files containing 1–200 distinct {repository, path, revision?} selections. Repository is the modeled source Repository, independent of model storage and catalog IDs. Match exact case-sensitive, Unicode-preserving relative paths from explicit local-files Source References. Each record retains the requested file, locator, full Source Reference, consumer kind and ID, evidence-list index and pointer, and original grounded-by edge or Relationship Claim. Optional full commit IDs qualify the request but remain unverified and never filter candidates. URI references, including GitHub blob URLs, are unsupported. Ordinary selection constrains the consumer or either claim endpoint. No source files, Git history or network addresses are opened; deleted files remain queryable. File granularity preserves evidence line ranges without overlap matching. Omit identity, direction, categories and predicates. |
| search | Find corpus nodes using required literal text of 1–512 Unicode code points containing non-whitespace text. Matching normalizes Unicode, case and whitespace while excerpts preserve original text. Returns one match per node, with identity, label, node kind, facet_id, matched field, selected available Perspectives, excerpt, excerpt_offset, excerpt_complete and a repository/path citation. Defaults to title, heading, then prepared Markdown. search_fields accepts 1–32 unique ordered selectors: title, heading, markdown, or {"content_field":"name"}. Named fields require selection.aspect_kind and a declared top-level name from its registry fields inventory; they search the raw body including nested sections, excluding the heading and siblings. A content match adds content_field. The response echoes effective search_fields. excerpt_offset counts original Unicode code points in that field; content bodies begin after the heading line ending and retain leading blank lines. Definitions and arbitrary files are not searched. Ordinary selection applies; identity, detail and nonempty predicates are rejected. excerpt_limit bounds each excerpt; max_work bounds candidates and scanned text chunks. Read matching knowledge before interpreting it. |

Selection, focus and filters
----------------------------
selection is an object whose supplied fields combine with AND:
| Field | Meaning |
| --- | --- |
| repository, system, area | Repository, Modeled System or Semantic Area identity. Repository membership follows the system's declarations. Use provenance on a discovered identity to locate its captured declaration. |
| perspective, facet, aspect | One corpus unit's canonical identity. |
| facet_kind, aspect_kind | Registered classification IDs from registry. |
| node_kind | Registered graph kind, for example perspective, facet, aspect or source-reference. |

identity supplies focus directly. Otherwise, choose the most specific supplied
concrete selector in this order: aspect, facet, perspective, system, area,
repository. Kind filters alone do not supply focus. Focus must satisfy selection;
traversal can subsequently reach other available Perspectives. markdown always
requires explicit identity. content requires semantic focus; source paths and the
document operation are not accepted by MCP. Reading uses retained bytes.

Outside context and file-evidence, direction defaults to outgoing, categories to relationship-claim,
content-reference and structural, and predicates to [] (no filter). Aspect context
applies both directions and relationship-claim plus content-reference when omitted.
Omit all three filters for selected claims; do not materialize Aspect defaults.
Incoming traversal preserves stored source and target. Path directions describe
traversal separately. Explicit category lists must be nonempty and unique. A
nonempty unique predicate list excludes content references, which have no predicate.
For connections and connection-based reports, source_perspective and target_perspective accept available
Perspective IDs from discovery or corpus_snapshot. Supplied endpoints combine
with AND; omit either to leave it unrestricted. Membership follows ownership and
typed participation, including shared nodes, not ID prefixes. A shared endpoint
may participate in both Perspectives, so different selectors alone do not
establish a cross-Perspective authored relation. Use the returned connection and
its authored context to determine what is asserted. These selectors constrain
the incident inventory without changing the focus or selection.
Incoming or both direction preserves the stored pair; swap the selectors to
request the reverse authored pair. Filtering still charges candidate work.
detail applies only to select, containment and registry;
omission means summary there. Full registry detail requires category and ID.
registry_category and registry_id apply only to registry; text, search_fields and excerpt_limit
apply only to search. identities, include_provenance (default false), and max_response_bytes
apply only to context, which rejects scalar identity. Generic direction/category controls and bounds may be accepted
where they have no effect; they still belong to the continuation binding.
report_kind applies only to report. Kinds reports reject identity, endpoint
Perspective selectors and nonempty predicates; use selection to scope their population.
source_files applies only to file-evidence. Relative paths exclude absolute paths,
drive prefixes, empty or dot segments, backslashes and control characters.
Optional revision is a full lowercase 40- or 64-character Git commit ID.

Bounds
------
| Field | Default | Allowed range | Meaning |
| --- | --- | --- | --- |
| limit | 50 | 1–200 | Result records per page. |
| max_work | 10000 | 1–50000 | Candidates inspected, including filtered candidates, report population and connection inspection, context nodes and definitions, search text chunks, and file evidence uses plus emitted matches. |
| max_response_bytes | 65536 | 1024–1048576 | Serialized structured JSON bytes for a context page, including envelope and cursor. |
| max_depth | 3 | 1–8 | Edges in dependency and path searches. |
| content_limit | 65536 | 1–1048576 | Captured bytes per content page. |
| markdown_limit | 200000 | 1–1000000 | Unicode code points per Markdown or definition-context page. |
| support_limit | 200 | 1–2000 | Supporting connections across a summaries page. |
| excerpt_limit | 400 | 1–2000 | Unicode code points per search excerpt. |
cursor is an opaque, nonempty string of at most 2048 characters.

File evidence results echo source_files on every page, including empty pages.
Exact file bindings are inspected before unresolved locators. Lookup diagnostics
retain at most 20 located examples plus an omitted-use count for each diagnostic
code; narrow the file or consumer selection to investigate omitted details.
revision_status is unverified when a requested file has a revision, and
not-requested otherwise. source_reference_citation and support_citation locate
the retained declarations; source_reference preserves their authored evidence
content as typed knowledge. URI locators or unresolved references, consumers,
supports and selected scopes keep retrieval incomplete with diagnostics and a
null total_records, including after the last page. Known unrelated evidence is
excluded. Completion establishes retrieval only, never source revision agreement,
model freshness or semantic impact coverage. No match is not proof of no impact.

Responses and completion
------------------------
Success contains snapshot_id, operation, selection, records, nodes, perspectives,
unavailable_perspectives, diagnostics, complete, truncated, limit_reasons, has_more
and next_cursor. Text and structuredContent contain the same graph response.
Records are discriminated by category: registry, node, relationship-claim,
structural, content-reference, path, derived, content, markdown,
provenance, match, file-evidence, kind-count, connection-count or unconnected-facet. Full node content uses named typed scalars, references, lists,
tables and objects, preserving empty values, false, zero, null, qualifications and
evidence. Navigation omits content; omission does not mean the node is empty.

For graph records, nodes is a dictionary keyed by canonical ID with endpoint labels,
classification and ownership. An Aspect's owner and owner_label identify its Facet,
also present in the dictionary. context additionally returns requested_identities,
complete root and endpoint content in nodes, predicates keyed by definition ID,
and evidence keyed by Source Reference ID. Support is deduplicated within each
page and may repeat across pages so each page is interpretable independently.
include_provenance adds a provenance dictionary of repository/path citations.
Operations without graph records or selected context return nodes: {}. Generated
repository/path citations appear only on provenance, requested context provenance, full definition context, search matches and
actionable diagnostics. Ordinary records and reading-tool metadata omit source
locations. All generated source-coordinate spans are omitted; authored fields and
evidence references retain their meaning.

Every connections page includes connection_scope with resolved focus,
source_perspective, target_perspective, direction, categories and predicates.
Unrestricted endpoints are null. Retain this scope even for empty or incomplete
answers, and preserve both endpoint selectors through continuation. Explicitly
unavailable Perspective selectors return scope-unavailable with the affected
argument and ID, even without a retained declaration. Known outside-scope
connections do not add unrelated availability gaps; potentially relevant unknown
membership still makes the answer incomplete.

Every report page includes report_scope, denominators and measurement_complete.
Report scope names report_kind and, for connection modes, the normalized focus,
endpoint Perspectives, direction, categories and predicates. selection remains
effective. Kinds denominators count selected nodes, facets and aspects; kind
families overlap. Connection denominators count matching connections,
aspect_pair_connections with two Aspect endpoints, and facet_pair_connections
whose endpoints both map to Facets. Unconnected-facets counts candidate facets
before connection filtering. Multiple categories ask for zero matches across
their union; request categories separately for absence in each category.

Connection rows separate occurrences, distinct_aspect_pairs and distinct_facet_pairs.
Different reference pointers or claim IDs count as separate occurrences; pair
counts deduplicate stored source-to-target pairs within each category/predicate.
Facet pairs map Aspects to their owners and retain actual Facet endpoints.
non_aspect_occurrences and non_facet_occurrences disclose excluded endpoint kinds.
Six source Aspects referencing three targets give 18 occurrences and 18 Aspect
pairs; if each side belongs to one Facet, they give one Facet pair. Another pointer
between the same Aspects raises occurrences only. Whole-Facet claims remain
authored; these counts never assert an additional relationship or expected edge.

Measurement precedes paging, so measurement_complete can be true before complete.
If measurement is incomplete, count rows are lower bounds, every denominator and
total_records is null, and no absence rows are returned. Preserve scope and
completion metadata when comparing reports. To inspect supporting records,
replace operation: report with connections, remove report_kind and keep its
scope and filters. For kinds, inspect select under the same selection. Read an
absent facet_id through read_facet for authored applicability or outstanding work;
the report does not infer a disposition from prose. Composition or responsibility
views require a declared predicate with that meaning and supporting authored
claims; inspect registry and use existing summaries with that chosen predicate.
Populated kinds and connection counts do not establish semantic sufficiency.

has_more and next_cursor identify another page of the same bounded computation.
Record pages include zero-based offset, returned_count and total_records. The total
is null when computation or scope is incomplete; it can be known on earlier pages.
Search total_records counts matching nodes. Its total_facets counts distinct
Facets represented by matching Facets and Aspects; other node kinds contribute
no Facet. Each match carries facet_id (owning Facet, self for a Facet, null for
other kinds). Both totals are null whenever the bounded discovery is incomplete,
even on the last page; paging alone does not make known totals unknown.
Summary offsets count outer groups, which can recur while support_offset advances.
Byte, Markdown and full definition-context pages use their own byte or character
counters and omit these outer record counters.
Pass next_cursor as cursor with every other supplied field unchanged, including
detail and bounds. Keep earlier pages. truncated means computation reached a
max-work or max-depth bound; limit_reasons says which. has_more and truncated can
both be true: consuming those pages leaves the computation incomplete. A null
cursor alone does not establish completion. Increasing limit changes page size,
not max_work or max_depth. To compute further, narrow the query or raise a supported
bound and restart without the old cursor. unavailable_perspectives and unresolved
identity diagnostics disclose other gaps; incomplete results need not be truncated.
Retain all diagnostics, including validation findings that may accompany a complete
query. complete is true only on the last page when no computation or scope limitation
remains. Query completion never establishes semantic completeness or sufficiency.

Keep the submitted request beside its response and snapshot context when explaining
an empty result; not every operation echoes the focus, target, filters and bounds.
A complete empty result establishes no matches only for that question. Narrowing
predicates after an empty max-depth result can yield a complete empty result for
the narrower question; it does not settle the broader search. Read predicate
meanings through registry before selecting them. Choose path direction and
categories deliberately: a nonempty predicate filter excludes content references.
selection constrains focus, not every traversed node, and paths rejects endpoint
Perspective selectors. For lexical search, narrow selection and search_fields to
the intended kinds and fields; a complete literal miss does not establish absence
of relevant knowledge. Filtered candidates still consume max_work, so narrowing
does not guarantee that computation will finish within the existing bound.

For context, limit counts connections. max_work covers both discovery and support
assembly. max_response_bytes measures the default JSON serialization of structuredContent,
including metadata and cursor, excluding the outer MCP transport and duplicate text.
Pages contain whole context units. Authored fields, qualifications and evidence are
never shortened to fit. If selected content or one connection with support cannot
fit, response-too-large identifies the blocking context; revise the request.
Each page replays the bounded discovery and support assembly. When consuming all
connections, prefer the default limit of 50 or raise it up to 200; a smaller limit
reduces returned records without reducing that computation. The byte bound still
applies, and fitting it may require measuring several complete candidate pages.

Concatenate only markdown text chunks, or registry context.text chunks, without
separators. For content, decode base64 chunks and join bytes before decoding text.
For summaries, assemble supports using support_offset and total_supports; counts
describe bounded discovered support. Follow an authored support's claim ID with
lookup, then its evidence IDs. Content references have no standalone claim ID;
use source-node content or reading operations for support, and provenance on that
source identity to locate its declaration. Their pointer addresses core content,
not the MCP typed field tree. Structural edges also have no claim ID. To inspect
their declaration, use provenance or content on the target for contains and
provides-source-for, and on the source for other structural predicates. Facet or
Aspect reading tools apply when that declaring endpoint has the corresponding kind.

Recovery
--------
Rejected calls set isError and return {error: {code, message, diagnostics, recovery}}
in both text and structuredContent. argument, when present, is a JSON Pointer into
the supplied tool arguments. recovery supplies an action and repair explanation.
| Code | Supported response |
| --- | --- |
| invalid-query | Correct the named type, bound, missing field or unsupported combination. |
| invalid-selection | Discover the appropriate kind, category or graph identity; correct the selection or focus. |
| identity-not-found | Discover an identity retained in the requested snapshot/category. |
| scope-unavailable | Inspect corpus_snapshot/corpus_status diagnostics; choose an available scope or ask the operator to resolve preparation or ambiguous definitions. |
| content-unavailable | Use an available captured reading operation or focused definition context; arbitrary file access is not supported. |
| snapshot-mismatch | Call open_workspace for the intended project and restart with its returned snapshot_id. |
| invalid-cursor | Restore the original request and returned cursor, or restart without cursor. |
| response-too-large | Narrow the selected identities or raise max_response_bytes, then restart without a cursor. Content is never silently shortened. |
| invalid-snapshot, query-failed | Ask the operator to inspect server diagnostics; do not interpret a failed page as an empty result. |

Use the captured claims and their evidence to explain behavior. Check their conditions, direction, and missing support before drawing conclusions about execution order.
"""

GRAPH_QUERY_DESCRIPTION = f"""{_PURPOSE}

The workspace is already selected. Call corpus_snapshot() first.
{_QUERY_GUIDE}"""

SESSION_GRAPH_QUERY_DESCRIPTION = f"""{_PURPOSE}

First call open_workspace(source_root) with the absolute Git worktree root.
If status.snapshot_id is missing, inspect corpus_status(workspace_id) for the
reason and skip graph_query for this workspace. Otherwise pass that ID to
corpus_snapshot(snapshot_id).
{_QUERY_GUIDE}"""
