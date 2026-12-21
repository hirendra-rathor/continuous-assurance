# Graph Access Requirements

Graph Access serves bounded queries over one captured corpus projection. It
implements the [architecture's consumer boundary](../../../../product/design/architecture-specification.md#graph-access)
and the [query exchange](../../../../contracts/continuous-assurance/corpus-interfaces.md#graph-query-exchange).

## Responsibilities And Interfaces

1. **Snapshot binding.** Graph Access requires a [qualified immutable snapshot](../../../../contracts/continuous-assurance/corpus-interfaces.md#captured-snapshot-exchange).
   It MUST reject foreign results and return detached interpretation metadata
   for full Aspects in records and context dictionaries.
   Consumers own presentation.
2. **Participation.** All axes MUST match one available Perspective
   participation so a shared repository cannot join unrelated systems and areas.
   Context-declared Source References participate in all Perspectives of that
   context even without citations. Graph Access uses declared endpoint kinds and
   compiled `content_references`. It MUST NOT infer references from display text
   or propagate availability through arbitrary chains.
3. **Selection diagnostics.** Graph Access MUST report unclassifiable identities
   during broad selection and traversal. Diagnostics MUST stay within the
   requested kinds and scope so unrelated unowned nodes cannot invalidate a
   Perspective's inventory.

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

Graph Access MUST follow the [report exchange](../../../../contracts/continuous-assurance/corpus-interfaces.md#inventory-and-connection-reports)
for evidence of absence, aggregation and report limits.

1. **Evidence of absence.** Graph Access MUST enumerate Facets before inspecting
   connections, sharing one work budget across both stages. The endpoint
   selected by direction resolves to its owning Facet. The report MUST omit
   absence rows if either stage runs out of work or lacks complete scope.
2. **Aggregation limits.** Graph Access groups by category and predicate. It
   MUST charge connection inspection against the work budget to bound temporary
   directed Aspect and Facet pairs. Graph Access MUST release temporary pairs
   and source records when aggregation ends, even if the work limit interrupts
   it. Cached scalar rows and denominators count toward cache weight.
3. **Report limits.** Graph Access MUST return detached metadata with traversal
   availability evidence. Measurement completeness is independent of page
   completion. Incomplete measurements require null denominators. MCP must
   neither rescan records nor interpret measured absence as an
   authored disposition.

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

Verification of a shared query exchange change MUST also cover snapshot queries
and Design Explorer consumers. Integration tests MUST use disposable
repositories with the real compiler and policies.

1. **Traversal and scope.** Tests MUST cover cyclic and diamond paths, depth and
   work cutoffs, reverse impact, shared nodes and unavailable or unresolved
   endpoints. They compare paged results with an independently filtered
   inventory and check vocabulary, record families and completeness
   against the contract.
2. **Support.** Tests MUST cover all six maintained areas, local and
   cross-Perspective claims and every Facet/Aspect pairing. They MUST verify
   that incoming records remain intact, only Aspect endpoints move to their
   owning Facets in summaries and parallel claims remain distinct across pages.
   Checks also cover structural edges and reference context. Cases must
   distinguish missing typed support from ordinary references and
   unavailable Perspectives.
3. **Isolation.** Tests MUST reuse one real snapshot across reads, deterministic
   pages and failures without reloading or reparsing, including after changes to
   files and returned values. Cursor rejection cases MUST span details,
   snapshots and real SDK processes. Tests MUST compare serialized response
   sizes before and after adding unrelated files while preserving the selected
   knowledge.
4. **Definitions.** Tests MUST cover every category, collisions, ownership,
   rejected candidate cost, structural selection, focus errors and text
   continuation. Altered extents, unregistered sources and inconsistent owners
   MUST be rejected.
5. **Search.** Tests MUST compare normalization with standard Unicode behavior
   across composition, reordering, case folding, whitespace, chunk boundaries
   and early cutoff. Coverage includes original offsets, participation, field
   precedence, empty results, excerpt bounds, unavailable scopes, range reuse
   and continuation after eviction.
6. **Captured text.** Tests MUST cover first, adjacent and final Aspects, nested
   content, code headings and trailing Relationships under LF, CRLF and CR. They
   verify coordinates, Unicode boundaries, oversized reads and missing captures.
