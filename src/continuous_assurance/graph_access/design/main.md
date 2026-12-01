# Graph Access Requirements

Graph Access serves bounded queries over one captured corpus projection. It
implements the [architecture's consumer boundary](../../../../product/design/architecture-specification.md#graph-access)
and the [query exchange](../../../../contracts/continuous-assurance/corpus-interfaces.md#graph-query-exchange).

## Responsibilities And Interfaces

Construct Graph Access only from a qualified immutable `CorpusSnapshot` under
the [snapshot exchange](../../../../contracts/continuous-assurance/corpus-interfaces.md#captured-snapshot-exchange).
The query exchange governs request fields, record families, selection,
availability, bounds, errors, and continuation. The requirements below constrain
how this component prepares and serves those results.

`knowledge_context(GraphQueryResult)` supplies detached interpretation metadata
for the full Aspects returned in records or a context page's node dictionary. It rejects a result from another
snapshot. Consumers decide how to present that knowledge; this operation contains
no transport-specific field lists.

The source compiler supplies located `content_references` so this package never
needs to infer a reference from display text. The snapshot builder supplies
Perspective availability. A shared node is visible through an available
Perspective; conjunctive axis filters must match one of that node's Perspective
participations. This prevents a shared repository from joining one system to
another system's area accidentally.
Context-declared Source References participate in the Perspectives of that
captured context, regardless of citation. Propagation follows declared endpoint
kinds; an arbitrary reference chain cannot confer availability. Unclassifiable
identities carry diagnostics through broad selection and traversal instead of
disappearing from a result labelled complete. Selection diagnostics follow the
requested kinds and scope: unrelated unowned nodes cannot make a known
Perspective's inventory incomplete.

## State And Work Bounds

### Snapshot State And Concurrency

An instance shares its qualified snapshot and creates private indices once.
Snapshot properties return detached records; indexing requires neither full
build serialization nor another consistency check. The runtime retains one
Graph Access instance for Design Explorer readers and other clients of that snapshot.
Each computation owns its traversal queue, visited sets, work counter, and
result containers. The package holds no application session, global active
snapshot, or cursor registry. Concurrent callers receive detached result values.
The application owns instance caching and chooses when to discard old snapshots.
Captured-content memoization binds only its source data and coordinate index,
without a reference back to the owning `CapturedContent`. Retained access handles
keep that data usable; releasing the last handle releases the content caches
without waiting for cyclic garbage collection.

Concrete selection uses the smallest prepared membership inventory among its
Aspect, Facet, Perspective, system, area, and repository selectors. Facets reuse
the ordered descendant inventory; the broader axes index typed Perspective
participation, including membership whose availability is missing. Matching still
requires all selected axes within one participation. Each inspected candidate
spends work before the remaining filters apply. Kind-only and unrestricted
selection inspect the full node inventory and retain unclassified-node
diagnostics. Unrelated snapshot nodes therefore cannot exhaust a concrete
selection's budget, while relevant unavailable or uncertain scope remains visible.

`FileEvidenceIndex` derives reverse file bindings from explicit `local-files`
Source References and retains each authored Aspect or Relationship Claim
evidence-list position. Aspect uses retain the existing `grounded-by` connection;
claim uses retain the original claim. Missing or ambiguous declarations and
missing supports remain identifiable candidates. URI locators provide no file
binding. The index preserves path case, Unicode, and optional line ranges without
opening a source file or treating capture provenance as an evidence revision.
It reuses `GraphIndex` declarations, including conflicting declarations, so
preparation does not copy the captured graph a second time. File queries inspect
exact bindings before unresolved candidates and charge inspection and emitted
matches against one work counter. This preserves useful matches when unrelated
unresolved evidence exhausts the budget. Lookup problems retain 20 located
examples plus omitted-use counts by diagnostic code, so repeated unsupported
evidence cannot fill each response with per-use failures. Known
locator or consumer mismatches are discarded before diagnosing an unusable use;
unknown participation remains a possible match. Result validation checks file,
reference, consumer, and support agreement before publishing a page.

### Bounded Caches

Byte reads and definition context use instance-local LRU caches for 32 source
coordinate indices and 256 span bounds. These thread-safe caches retain no parser
normalization maps or excerpt copies. At construction, content resolves Facet and Aspect reading
spans to offsets in already retained document text. It also prepares top-level
Aspect field body ranges from retained declarations and document-level headings,
excluding the field heading and stopping before its next sibling or enclosing
section boundary. Nested headings remain inside the body. Named field validation
uses retained Aspect Kind declarations, including kinds without instances.
Each file needs one temporary
coordinate index; only the offsets survive. Markdown pages and search therefore
avoid whole-file coordinate construction during a bounded query. Each page
slices only its requested bytes or characters from the capture.

`QueryCache` uses a lock to retain at most eight computations with a combined
weight of 50,000 result/container references, counting nested supports, path
connections and nodes, diagnostics, and summary offsets. Results reference
the instance's retained graph dictionaries without copying their payloads.
After pagination, discovery projects only its navigation fields before the
public result makes a defensive copy. Summary and full discovery share the same
cached computation, while continuation cursors bind the requested detail level.
Neither query nor lens results copy the snapshot-wide input inventory. Snapshot
descriptions are prepared once and returned as detached dictionaries.
Search computations retain node/field/offset descriptors rather than excerpt
strings. Page construction slices only returned excerpts and preserves the
original text; it does not scan additional candidates. Requests with different
excerpt sizes reuse those descriptors, while cursors bind the excerpt size.
Ordered field selectors bind both computations and cursors. The evaluation
counts distinct owning Facets once from the bounded match set, retaining only
the scalar count beside its descriptors. Incomplete computations expose no
node or Facet total, even after the final page. Page construction adds ownership
from the graph index and the original field offset; MCP projects a repository/path
citation from the location without inspecting the captured source.

Oversized computations are returned without caching. Eviction releases the
oldest unused result, and later continuations replay it under the original bound.

### Structured Knowledge Interpretation

Knowledge interpretation uses the retained definitions and normalized document
facts. Header labels are normalized once when the instance is constructed.
Queries inspect only returned sections, without another Markdown parse or file
read. Header-only tables retain their authored columns; an explicitly empty
collection without a table uses its declared columns. Missing or inconsistent
metadata raises `invalid-snapshot` instead of inventing an empty shape.
This failure applies both when preparing the index and when interpreting a
returned section; index preparation stops at the first unusable input.

### Captured Text And Definition Context

The snapshot exchange governs prepared reading extents and their qualification.
Graph Access MUST use the retained `content_locations` and captured text for
Markdown reads; it cannot obtain section boundaries through another parse.
The query exchange governs byte and Unicode paging, source fidelity, availability,
and cursor binding.

Registry discovery scans definitions in category/ID order and charges rejected
candidates against the work budget. Focused retrieval uses a category/ID index;
the optional area filter compares declared ownership with captured area inputs.
This path does not depend on corpus instance visibility. Full retrieval reads
the definition's prepared `context_location` through the same Unicode paging
method as Markdown reads and bypasses the record cache. It cannot reuse a summary
computation or escape a prior work bound through continuation.

The compiler selects context from captured declarations and document-level
headings through `semantic_areas.registry_context`. Facet definitions select
their named section using the layout's ASCII structural-name convention; Aspect
definitions select their enclosing H2. The extent must contain the Aspect's
complete declaration, so an intervening H1 cannot select an earlier section. Universal
predicates with several endpoint rows select their common H2 section. Other
definitions retain their declaration extent. Snapshot qualification checks that
the source is registered, the owning area supplies it when applicable, and the
extent matches those retained facts. It reuses the coordinate index already
checked against captured bytes. Missing or ambiguous context stays unavailable.

### Traversal And Support Paging

`context` assembles selected Aspects or claims through `ContextAssembly`, using
the retained node, adjacency, and registry indices. It shares one candidate
budget across direct connection discovery and node/evidence inspection.
Each connection is staged with all required context before it can appear in a
result. A Facet endpoint expands its content to its owned Aspects; naming an
Aspect's owner does not expand that Facet. Endpoint content never starts another
relationship traversal. Missing prerequisites retain availability diagnostics
or reject the request; they cannot become an apparently complete context unit.

Context pages combine complete units and deduplicate their nodes, definitions,
and evidence. Shared `context_validation` checks the page's selection, full
endpoint content, and definition, evidence, and provenance coverage before the
core returns it. MCP uses the same checks after projection. The page builder
measures the complete serialized result under the exchange's byte bound,
checking the terminal page before choosing a smaller
prefix with a cursor. A consumer may supply its representation's byte measure;
the Graph Access layer retains selection, ordering, and continuation ownership.
Context computations are replayed under the same work bound instead of retained
in the ordinary record cache. That cache accounts for result records and their
existing containers; it does not account for the per-connection node, definition,
evidence, and provenance dictionaries owned by context units. Retaining those
units would require extending the cache's weight accounting. Replay keeps the
existing retention bound but repeats assembly for every page, even with a small
`limit`. Byte-bound search can also project and serialize several candidate
prefixes. Callers consuming the full result should prefer the default or a
larger record limit within the exchange bounds. Returned values are detached
from the index.

Directed adjacency lists and inventories of owned Aspects and other descendants
are ordered during construction. Every inspected selection candidate, descendant, or adjacent
connection spends query work, including rejected candidates. Paths use bounded
breadth-first enumeration without repeating nodes within a path; dependency
closure visits each reached node once while retaining distinct diamond edges.
Only retained connections can justify a summary. Summary prefix counts locate
the next support chunk without scanning or copying all earlier supports. A page
has separate record and support budgets. Page cursors reuse or replay the same
bounded query; they do not bypass availability checks or computation limits.
Graph Access exposes the outer record position and returned count after paging.
It uses the retained computation's record count as the total only when no work,
availability, or unresolved-identity condition makes the computation incomplete.
Summary support bookmarks are translated to their outer record positions;
byte and text pages retain only their existing byte or character counters.
The index retains canonical connection keys once. Sorting a path compares
references to those keys, rather than serializing its complete nested payload.

Connection queries apply source and target Perspective filters to the stored
endpoints using `GraphIndex.owners`. This reuses the typed participation rules
for shared nodes without adding an index or deriving ownership from IDs.
Request validation rejects unknown, wrong-kind, or unavailable selectors before
traversal; the availability table also identifies failed Perspectives with no
retained declaration. The matcher checks known mismatches before admitting
endpoints, so an unrelated unavailable endpoint cannot make a scoped answer
incomplete. Potentially relevant endpoints with missing or ambiguous membership
still contribute diagnostics. The evaluation retains the selected Perspectives
even when no records match. Each page reports the normalized `connection_scope`,
and both the computation cache and continuation bind the selectors.

### Bounded Reports

`reporting` reuses `selected_nodes`, `traversal.connections`, and indexed
ownership to compute the three report modes defined by the query exchange.
One `QueryWork` instance covers each computation. The absence mode first
enumerates Facets beneath the focus, then inspects connections with the remaining
budget. It maps the endpoint selected by traversal direction to its owning
Facet and withholds all absence rows if either stage leaves scope or work
incomplete. This prevents an uninspected connection from becoming evidence of
absence.

Connection aggregation groups retained records by category and predicate, with
temporary sets for directed Aspect and Facet pairs. The sets and source records
are bounded by charged connection inspection and discarded after aggregation.
`QueryEvaluation` retains only scalar rows and denominators, which contribute
to cache weight. It replaces denominators with null when the computation is
incomplete. The public result distinguishes measurement completion from page
completion, copies the report metadata, and carries the same availability
evidence as ordinary traversal. MCP only projects these results; it cannot
rescan records or decide whether a measured absence is an authored disposition.

### Lexical Matching

Lexical discovery uses the shared selection iterator and matching Perspective
participations. Every candidate spends work before filtering. Each inspected
text chunk spends another unit before at most 4,096 original code points are
read. NFC processing carries unfinished combining sequences across chunks;
canonical decomposition, ordering, and composition retain original offsets.
Case folding and whitespace collapse feed a linear literal matcher without
joining fields. Stable ASCII runs use bulk phrase checks and map original offsets
only for a possible hit or the suffix that can start a later match. Each run's
last starter stays in the Unicode normalizer until the next character establishes
whether it composes with a mark. A cutoff leaves an unfinished sequence uncommitted
because unread combining characters may change it. Search retains one first match per
node, ordered by identity, under the shared exchange's lexical rules.

## Failures And Verification

### Request And Installation Failures

Unqualified objects stop Graph Access construction. Snapshot schema and
consistency failures stop qualification before an instance can be constructed.
Query validation is fail-fast and reports concise shape errors without raw schema
expressions or echoed requests. `GraphAccessError.argument` identifies the query
field when known; adapters may translate that address without parsing messages.
Its optional `reason` supplies adapter context without changing the shared
serialized code, message, and diagnostics. Detailed schema faults remain chained
as causes and available in debug logs. Query validation fails before traversal
for malformed shapes, invalid bounds, unknown selection kinds, unavailable
explicit scopes, or a different snapshot ID. A continuation
must bind the same request and address a retained result or byte range. Runtime
schema configuration faults remain `SchemaConfigurationError`, matching the
shared tooling contract; they are installation faults rather than user queries.

### Required Verification

The algorithm units qualify cyclic and diamond topologies, work/depth bounds,
shared-node selection, source coordinates, and cursor rejection. Contract tests
qualify operation vocabulary, result categories, and completeness flags. Real
compiler and policy integration qualifies capture fidelity, whole-Facet claims,
reference explanations, independent availability, reverse impact, deterministic
pages, and isolation from later file or caller mutations. Tests use disposable
repositories. Changes to the shared query exchange MUST also qualify the
snapshot query suites and Design Explorer consumers that rely on it.
Connection scope component tests compare paginated results with an independently filtered
complete inventory and exercise unavailable and unresolved endpoints. The real
compiler fixtures qualify same- and cross-Perspective claims, all Facet/Aspect
endpoint combinations, structural edges, and captured reference context.
Serialized-size comparisons preserve the original selected knowledge while
showing that unrelated captured files cannot inflate small query responses.
Detail continuations, descriptions, and full node results retain mutation and
snapshot isolation at this boundary.

Registry units cover category collisions, declared ownership, rejected candidate
costs, and structural section selection. Real snapshot integration covers all
definition categories, focused errors, deterministic discovery, text continuation,
and isolation from later source edits. Qualification tests reject altered extents,
unregistered context sources, and inconsistent ownership without reparsing.

Lexical units compare normalization with the standard Unicode implementation
and exercise composition, reordering, case-fold expansion, whitespace, chunk
boundaries, original offsets, and cutoff before a sequence becomes stable.
Search component tests cover selected participations, field precedence, empty results,
excerpt bounds, unavailable scopes, and prepared-range reuse. Integration checks
real captured matches, source fidelity, detached results, and continuation after
cache eviction without another source load or Markdown parse.

Structural decoder component tests check first, adjacent, and final Aspect extents, nested
content, literal code headings, and a following Relationships section across LF,
CRLF, and CR. Content units check Unicode and line-ending boundaries, oversized
reads, and missing captures. Integration reuses a real snapshot across reads,
continuations, and rejection cases while prohibiting further preparation. The
Corpus MCP Server stdio suite exercises retained queries with real SDK clients and
checks that cursors belong to the process that issued them.

Reconciled-navigation integration uses all six maintained Semantic Area releases
to qualify Aspect-to-Aspect, Aspect-to-Facet, Facet-to-Aspect, and whole-Facet
claims. Incoming paths retain the original records, while summaries lift only
Aspect endpoints. Distinct claims sharing endpoints retain their individual
context and evidence across support pages. Missing typed support stays distinct
from ordinary references and unavailable Perspectives.
