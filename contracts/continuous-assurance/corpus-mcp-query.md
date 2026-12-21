# Corpus MCP Server Query Contract

## Purpose And Applicability

This contract defines retained selection context and compact query presentation
for assistants discovering and explaining captured knowledge. The
[current exchange](corpus-mcp.md) implements selection context, the common
response envelope, coordinate removal, navigation, typed node knowledge,
enriched definition discovery and retrieval, bounded lexical discovery, and
labeled graph results.
`tools/list` advertises the client query and compact result schemas.

Registry records use the `registry` definition, which requires their authored
meaning and preserves optional constraints and captured context. Connection,
path, and summary records preserve their original semantic fields and support
pages in a flat form. Their `nodes` dictionary supplies endpoint labels,
classification, and owning Facets from the bounded shared result. The
error recovery fields are implemented. Client arguments are validated before
defaults and SDK conversion; projected success and error payloads are validated
before returning them.

The contract specializes the product's
[Graph Access responsibilities](../../product/design/architecture-specification.md#graph-access)
and [versioning rules](../../product/design/versioning-specification.md#software-releases).
MCP presentation preserves authored meaning, canonical identities, evidence,
qualifications, availability, and captured provenance. It grants no permission to
infer missing knowledge, accept work, or claim semantic completeness.

## Contract And Validation Boundaries

| Boundary | Contract | Validation responsibility |
| --- | --- | --- |
| Complete `graph_query` arguments, including `request` | [MCP query schema](schemas/mcp-graph-query.schema.yaml) | Advertise names, types, requiredness, defaults, bounds, focus rules, and supported combinations. Validate supplied arguments before applying defaults. |
| `graph_query` structured success or error | [Compact MCP result schema](schemas/mcp-graph-result.schema.yaml) | Advertise the common envelope and useful record families. Validate every projected result. |
| Full node `content` | [Detailed knowledge schema](schemas/mcp-knowledge.schema.yaml) | Validate recursive types, containers, and absence distinctions after projection. Do not expand this schema into tool discovery. |
| Retained workspace selection | [Workspace context](schemas/workspace-service-status.schema.yaml) | Associate the selected workspace with a connection-owned snapshot. |
| Core queries, graph records, definitions, and captures | [Shared exchanges](corpus-interfaces.md) | Continue detailed request validation, vocabulary resolution, availability checks, and source/content qualification. |

Advertised schemas MUST cover only implemented behavior. The two graph schemas
have only local `$ref` definitions. Their structural enums select operations
and record families; they contain no inventory of
repository IDs, Facet Kinds, Aspect Kinds, predicates, or area-specific fields.
Vocabulary growth therefore requires no advertised-schema change. Clients may
not receive or display `outputSchema`; the tool description must also explain
the response and recovery rules.

Every existing tool advertises an output schema. `corpus_status` uses the workspace
status contract, `corpus_snapshot` uses the snapshot-description contract, and
`read_facet`/`read_aspect` use `graph-result`'s `markdownReadResult` definition.
Each also accepts the compact error family as an alternative. Publication copies
only referenced definitions into local `$defs`; it does not embed the entire
source schema or its unused definitions. Reading schemas describe authored text and paging metadata in
`structuredContent`. Their input schemas
come from the explicit tool signatures and reject unknown arguments. These
schemas preserve supported null defaults on optional snapshot/cursor parameters.

Before publication, the adapter replaces array-valued `type` declarations with
`anyOf` branches and `false` subschemas with `{ "not": {} }`. It preserves boolean
values for `additionalProperties`, `unevaluatedProperties`, `additionalItems`,
and `unevaluatedItems`; all other schema positions, including `items` and
`prefixItems`, receive the equivalent rewrite. These forms preserve null values
and exclusions while avoiding constructs that some MCP clients reject.
Conditional defaults reference their property's constraints. Compact and
detailed knowledge validation share the scalar and reference definitions in
the compact result schema; `mcp-knowledge` adds the recursive field constraints.

The adapter validates arguments before SDK coercion and validates every structured
result against the schema it advertises. Invalid results and unexpected execution
failures become controlled `query-failed` errors with detail in the server log.
Schema preparation, validation, projection, and response serialization run outside
the event loop. Discovery returns detached schema values so a caller cannot mutate
later discovery or the prepared validators. Resource changes require a restart.
The adapter caches the prepared graph input validator by tooling root and
reuses it for subsequent calls; discovery receives a detached copy of its schema.

JSON Schema defaults are annotations, not mutations. The adapter supplies the
existing `GraphQuery` defaults and its internal schema identity after client
validation. A supplied `schema` must identify the shared Graph Access query.
For integer bounds, integral JSON numbers such as `5.0` have the same meaning
as `5`; the adapter normalizes them to Python integers before shared validation.
The normalized request then undergoes fail-fast shared validation. In
particular, the adapter must not inject `detail: summary` into operations that
reject an explicit `detail` argument.
The schema advertises `detail`'s summary default only in the conditional branch
for `select`, `containment`, and `registry`, where callers may supply it.

Schema conformance does not establish identity membership, predicate meaning,
scope availability, source authorization, or semantic preservation. The
implementation must additionally verify endpoint-dictionary coverage, path
adjacency and direction, support counts and offsets, table column/row agreement,
text and byte extents, and consistency with the selected snapshot. The compiler
and Integrity Engine remain responsible for the original knowledge. Projection
must not reinterpret a value to make it fit the target schema.

## File Evidence Presentation

`graph_query` accepts the shared `file-evidence` operation and its bounded
`source_files` selections. The [file lookup contract](corpus-interfaces.md#file-evidence-lookup)
owns local locator matching, consumer selection, revision qualification, work
accounting, diagnostics, ordering, and completion. The adapter performs no
additional lookup or source access.

Each projected match preserves `source_file`, `locator`, `revision_status`,
`consumer_kind`, `consumer_id`, `evidence_index`, and `evidence_pointer` unchanged.
`source_reference` uses the full node presentation, including all authored content
and optional line bounds as typed knowledge. `support` uses the existing flat
connection presentation: a structural `grounded-by` edge for an Aspect or the
original Relationship Claim with its evidence list. `source_reference_citation`
and `support_citation` retain the original declarations' repository/path locations.
The page's `nodes` dictionary covers support endpoints, Source References, and
owning Facets. Result validation checks file/reference agreement, revision status,
consumer/support identity, evidence pointers, dictionary coverage, and typed
knowledge before returning the page.

Every page echoes `source_files`, including empty and incomplete answers.
Unsupported URI references and unresolved evidence remain diagnostics. A local
reference cannot verify a requested commit; retrieval completion establishes
neither source freshness nor semantic impact coverage. An empty match set cannot
justify a no-impact conclusion.

## Workspace And Snapshot Context

Stdio `corpus_snapshot` adds a workspace `selection_context` to the shared
description. Its canonical `source_root` and `model_root` identify the selected directories,
`modeler` identifies the package, and `repository_ids` contains the single source repository
available for graph selection. Perspective and Facet addresses resolve within this snapshot.

When applicable, the description and `corpus_status` retain the shared reader's `qualification`.
Its `validation` identifies the producer's latest passing whole-model record.
Its `preparation` identifies this process's software, storage provenance, and
compilation diagnostics. `provenance.analyzed_source_revision` identifies the
declared source commit. It is null for a model built from working files,
including files explicitly selected with `--local`. For these models,
`model_status.recorded_source` retains the Git commit observed at construction
when one was available. An external
model repository's commit remains under `qualification.preparation.model_storage`.
The [workspace status schema](schemas/workspace-service-status.schema.yaml)
defines ready and unavailable results.

Descriptions, graph results, reading, and cursors retain the explicitly selected
snapshot. Bounded capture preserves historical qualification while reporting
current checkout freshness as unverified. `open_workspace` captures edits without
changing earlier snapshots. `close_workspace`, authority revocation, and
connection closure invalidate the affected handles and continuations. Clients
cannot transfer handles or cursors between connections.

## Client Requests

On stdio, call `open_workspace(source_root)` first. Retain `workspace_id` and
check `status.snapshot_id`. If it is absent, use `corpus_status(workspace_id)`
to inspect the diagnostics. Otherwise call `corpus_snapshot(snapshot_id)`
to inspect identity, scope and limitations before making model-based claims.
Supply a single `request` argument to `graph_query`.


```json
{"request":{"snapshot_id":"<returned snapshot_id>","operation":"select"}}
```

Only those two request fields are universally required. `schema`, `selection`,
and fields with supported defaults may be omitted.
Unknown fields are rejected. The query schema is the authoritative machine-readable specification
for names, types, and numeric bounds; the following rules define their meaning.

### Selection And Focus

`selection` combines `repository`, `system`, `area`, `perspective`, `facet`,
`aspect`, `facet_kind`, `aspect_kind`, and `node_kind` with AND. Discover canonical
kind identifiers through `registry` and corpus identities through `select` or
`search`. Use only graph selector IDs in `selection.repository`.

An explicit `identity` supplies focus. Otherwise the first supplied concrete
selector in the order Aspect, Facet, Perspective, system, area, repository
supplies it. Kind filters alone do not supply focus. A focus must satisfy the
selection; traversal may subsequently reach other available scopes. `markdown`
always requires explicit identity. `content` requires a discovered identity or
concrete focus selector. MCP rejects `document` and the `source` argument; file
navigation remains available through direct Graph Access.

| Operation | Focus and result |
| --- | --- |
| `registry` | Discover definitions, optionally by category and `selection.area`. Supply category plus `registry_id` for one definition. `identity` and nonempty `predicates` are rejected. Other selection axes are rejected. |
| `select` | Discover matching corpus nodes without `identity`. Defaults to navigation; `detail: full` includes each selected node's structured knowledge. |
| `lookup` | Read one focused node or authored claim in full. It does not recursively include owned Aspects; omit `detail`. |
| `containment` | Read immediate children, owner, or both for a Perspective, Facet, or Aspect. Defaults to navigation; accepts `detail: full`. |
| `connections` | Read incident connections, including owned descendants of a Facet or Perspective focus. |
| `context` | Retrieve complete selected Aspect content and direct connections, or selected Relationship Claims, together with endpoint content, predicate definitions, and evidence. Supply `identities`; optional `include_provenance` adds citations. |
| `dependencies` | Follow declared structural `depends-on` edges from a Perspective or Semantic Area. Area dependencies do not imply Perspective dependencies. Categories must include `structural`; predicates must be empty or include `depends-on`. |
| `paths` | Return simple paths of at least one edge from focus to required `target`; no repeated node within a path. Only this operation accepts `target`. |
| `summaries` | Group connections at their containing Facet endpoints, retaining bounded support. This is graph aggregation, not generated prose. |
| `content` | Read captured declaration bytes by semantic focus as paged base64. |
| `markdown` | Read unchanged prepared Facet or Aspect text. Prefer `read_facet` or `read_aspect` for ordinary MCP reading. |
| `provenance` | Return focused node/claim citation and declared evidence references. Follow references through lookup for evidence details. |
| `search` | Discover corpus nodes from required literal `text`, with ordinary scope selection and `excerpt_limit`. Reject `identity`, `detail`, and nonempty `predicates`. |
| `report` | Use required `report_kind` to count populated kinds, aggregate selected connections, or list Facets with no matching connections. |

`registry_id` and `registry_category` apply only to `registry`. `text` and
`excerpt_limit` apply only to `search`. `detail` is accepted only by `select`,
`containment`, and `registry`. Registry `detail: full` requires category and ID.

### Connection Endpoint Selection

On `connections` and connection-based reports, supply `source_perspective`
and/or `target_perspective` using canonical Perspective IDs returned by discovery
or `corpus_snapshot`. Graph
Access applies these filters to the stored endpoints, together with the existing
focus, category, and predicate filters, before pagination. Omission leaves that
endpoint unrestricted; both supplied selectors must match. Membership follows
captured ownership and typed participation, including shared nodes. Other
operations reject these selectors.

Interpret shared endpoints using the
[scope selection rules](corpus-interfaces.md#scope-selection): different selectors
alone do not establish a cross-Perspective authored relation.

`incoming` and `both` do not swap source and target. To inspect the reverse
authored pair, swap the selectors and choose the corresponding focus. The
[MCP exchange example](examples/mcp-exchanges.yaml) shows same-Perspective
selection and a complete empty result for a selected cross-Perspective pair.

Every connection page includes `connection_scope`: resolved `focus`, both
endpoint selectors (`null` when unrestricted), `direction`, `categories`, and
`predicates`. Consumers retain this metadata on empty and incomplete pages and
preserve the selectors through continuation. Existing calls keep their records
and gain this scope metadata. Deploy the producer and strict response validators
together.

An explicitly unavailable selector returns `scope-unavailable` with its argument
and ID, including when its Perspective declaration could not be retained.
Unknown IDs return `identity-not-found`; IDs of another node kind return
`invalid-selection`. A known mismatch excludes an unrelated unavailable endpoint
before availability accounting. Potentially relevant unknown membership keeps
the answer incomplete with `total_records: null`. Filtered candidates consume
work, and pagination cannot extend that work budget.

### Inventory And Coverage Questions

Use `operation: report` to answer bounded inventory questions before requesting
their supporting records. The shared [report contract](corpus-interfaces.md#inventory-and-connection-reports)
defines counting units, direction, eligibility, ordering, and completion.
MCP retains those meanings and scalar rows without another aggregation.

| `report_kind` | Request and interpretation |
| --- | --- |
| `kinds` | Apply ordinary node `selection`, without `identity`, to count populated node, Facet, and Aspect kinds. Denominators identify the selected instance populations. Use `registry` separately to discover declared kinds without instances. |
| `connections` | Use the same focus and filters as `connections`. Rows group category and predicate, distinguishing occurrence records, directed Aspect pairs, and directed owning-Facet pairs. Rows disclose occurrences excluded from each pair count. |
| `unconnected-facets` | Supply a Perspective or Facet focus. Returned `facet_id` values have zero connections matching the combined filters; the denominator counts Facets before that filtering. Multiple categories ask for absence across their union. |

Every page carries `report_scope`, `denominators`, and `measurement_complete`.
Measurement finishes before rows are paged, so follow `next_cursor` even when
`measurement_complete` is true. Incomplete count rows are lower bounds, all
denominators and `total_records` are null, and absence rows are withheld.
An unavailable or partially inspected scope cannot establish an absence.
Populated kinds and connection volume do not establish semantic sufficiency.

For supporting connection identities, replace `operation: report` with
`operation: connections`, remove `report_kind`, and preserve the scope and
filters. For instances behind kind counts, use `select` with the same selection.
Follow an absent Facet ID through `read_facet` to inspect authored applicability,
exclusions, or outstanding work. The report does not assign a disposition from
prose. To investigate composition or responsibility, discover and read a
predicate's definition, then inspect its authored claims or use `summaries`
with that predicate; reference volume cannot supply either relationship.

### Defaults And Bounds

MCP uses the shared [query and page bounds](corpus-interfaces.md#query-and-page-bounds),
[Markdown bound](corpus-interfaces.md#captured-markdown), and
[lexical discovery bounds](corpus-interfaces.md#lexical-discovery).
Selection defaults to `{}`. For operations other than `context`, the advertised
schema supplies `outgoing` for direction, all three connection categories, and
`[]` for predicates. Context filter defaults are applied only after the server
resolves the selected kind: Aspect mode uses both directions, `relationship-claim`
and `content-reference`, and no predicate filter; claim mode rejects supplied
filters. The schema therefore leaves context filters without default annotations
so clients preserve omission. Detail defaults to summary where supported. A
nonempty predicate filter excludes content references.

`text` contains 1–512 Unicode code points and must contain non-whitespace text.
`cursor` is opaque, nonempty, and at most 2,048 characters. Existing generic
direction/category controls and numeric bounds remain accepted on operations
where they have no effect, except for the explicit restrictions above; for
example `max_depth` does not bound registry enumeration. An unused option still
belongs to the continuation binding. Defaults do not authorize work beyond the
operation's own access boundary.

### Focused Content With Context

Use `operation: context` with `identities` containing 1–20 unique canonical IDs,
all Aspects or all Relationship Claims. The shared
[context contract](corpus-interfaces.md#focused-content-with-context) governs
selection and support assembly. Aspect mode returns complete selected content
with direct incident connections using the ordinary filters. Claim mode returns
only the selected claims and rejects explicit `direction`, `categories`, or
`predicates`, including values equal to the defaults. Scalar `identity` is not
accepted. A whole Facet can be an actual endpoint, but cannot be a selected root.

Each page extends the ordinary result envelope with:

| Field | MCP representation |
| --- | --- |
| `requested_identities` | The submitted IDs, in their submitted order. |
| `records` | Existing compact connection records, preserving stored direction and qualifications. |
| `nodes` | Complete typed content for selected Aspects and returned endpoints. An actual Facet endpoint includes its owned Aspects; a Facet included only to identify an Aspect's owner contains navigation metadata. |
| `predicates` | Predicate IDs mapped to their authored registry definitions, using the existing registry projection. |
| `evidence` | Source Reference IDs mapped to full node records, including declared revisions. |
| `provenance` | Present only with `include_provenance: true`; content, claim, and evidence IDs map to repository/path citations. |

Definitions and evidence are deduplicated within each page. Selected content and
shared support may repeat across pages so each page can be interpreted on its
own. There is no recursive traversal from the returned endpoints and no field
selection or truncation. Authored qualifications, table rows and columns, empty
values, and evidence survive the ordinary typed-content conversion.

`limit` counts connections. `max_work` covers discovery and inspection of nodes,
definitions, and evidence during assembly. `max_response_bytes` defaults to
65,536 and accepts 1,024–1,048,576. It measures the UTF-8 bytes of the default
`json.dumps` serialization of `structuredContent`, including dictionaries,
completion metadata, and cursor. The outer MCP transport and duplicate text block
are excluded. The adapter supplies this measurement to the shared pager while
using the same retained access handle for query and interpretation metadata.
Direct Graph Access measures its core result representation.

Each context page replays the bounded discovery and support assembly. `limit`
controls returned connections, not the work required to prepare the result.
When consuming all connections, keep the default of 50 or raise it up to 200;
use smaller pages when the client needs fewer records at once. The response byte
bound still limits every page. Small pages can repeat both assembly and shared
content, and fitting the byte bound may measure several candidate prefixes.

A page emits complete units of a connection and its support. If the selected
content or one unit cannot fit, `response-too-large` identifies the blocking
context in its diagnostic and requests a revised query. Narrow the IDs or raise
the byte bound and restart without a cursor. Work and availability gaps retain
the existing completion semantics; omitting an incomplete unit never establishes
that its connection is absent. `include_provenance` defaults to false. These
three arguments are rejected on other operations.

### Definitions And Their Context

Definition identity is the pair `(registry_category, registry_id)`. Discovery
returns captured vocabulary even when it has no instances. Area filtering uses
the definition's declared owning area, not matching instances or ID-prefix
guessing; universal definitions have no owning area and are excluded by an area
filter. An unknown area is an invalid selection; a known area with no matching
definitions has a valid empty discovery result.

Focused retrieval returns one definition or an error. A nonexistent ID returns
`identity-not-found`; an ID found only under another category, or outside the
selected area, returns `invalid-selection`. Multiple registrations for the same
category and ID return `scope-unavailable`; inspect snapshot diagnostics to
identify the ambiguous definitions. This use of the error does not imply a
Perspective availability failure. `detail: full` also returns a
`context` text page from the captured defining section or declaration extent.
The extent must be established from retained definitions and normalized source,
not by rereading or reparsing a live file. Context paging uses `markdown_limit`
and the ordinary cursor. Its absence from a summary does not mean no explanation
exists. Unavailable captured context returns `content-unavailable`.

This named-definition access does not grant arbitrary access to tooling paths.
It uses the selected snapshot's qualified definition sources. Registry results
do not establish availability of corpus Perspectives.

Compact records preserve authored Facet labels, concerns and boundaries, Aspect
descriptions, and predicate meanings. Each Aspect Kind includes its canonical
owning `facet_kind`, so clients can navigate to that definition without parsing
the Aspect Kind identity. A universal predicate may have a distinct
`description` on each allowed endpoint pair. Those pair descriptions supply its
meaning without an invented aggregate description. Area predicates retain their
authored `outgoing_count` when supplied. Missing optional constraints remain
absent, and a supplied `false` remains false. Summary records omit generated
citations. Full retrieval adds the bounded `context` text page and a citation
to its defining repository and path.

### Lexical Discovery

Search follows the shared [lexical discovery rules](corpus-interfaces.md#lexical-discovery)
for normalization, candidate order, work accounting, original excerpts, scope,
and continuation. MCP retains each match's identity, label, node kind, selected
available Perspectives, `facet_id`, matched field, conditional `content_field`,
original excerpt, `excerpt_offset`, and `excerpt_complete`. It projects the core
source location to a repository/path `citation` without parser spans. This
search citation lets callers attribute a passage without another lookup.
The response echoes the effective ordered `search_fields`, including defaults,
and returns node and distinct Facet totals with the shared completeness rules.
Search returns an empty `nodes` dictionary because each match supplies its own
identity and label. Projection uses only the returned record and performs no
lookup, knowledge interpretation, matching, or text processing.

Discover a kind with registry `aspect-kind`, then use its `fields` inventory with
`selection.aspect_kind` and `search_fields: [{"content_field": "failures"}]`.
This searches the raw field body, including nested sections, while full lookup
and `read_aspect` retain its surrounding qualifications and evidence. Search
does not inspect definitions or unrelated files; a literal miss does not
establish absence of relevant knowledge.

## Results And Semantic Preservation

Success contains `snapshot_id`, `operation`, `selection`, `records`, a `nodes`
dictionary, available and unavailable Perspectives, diagnostics, and completion
metadata. The snapshot description carries reusable capture/release provenance;
query responses do not repeat inventories. Structural record discriminators
remain independent of runtime kinds and predicates.

| Record family | Required useful information |
| --- | --- |
| Registry | Definition category and ID, Aspect Kind owning `facet_kind`, authored kind descriptions or Facet label/concern/boundary, predicate endpoint pairs and constraints, or value-set members as applicable. Optional field inventories retain their authored basis; focused full context includes its defining repository/path citation. |
| Node | ID, one useful label, node kind, applicable classification and owner. Full detail adds typed content and applicable evidence; navigation omits them. |
| Connection | Category, stored endpoints, predicate for edges/claims, accepted release constraint for structural dependencies, claim identity and qualifications, or typed-reference pointer and captured context. |
| Path | Ordered node IDs, original compact connections, and separate traversal directions. Endpoint names come from the dictionary. |
| Derived rollup | Derivation kind, Facet endpoints, category/predicate, support count, offset, total bounded supports, and supporting records. |
| Captured content | Bytes or unchanged text, offset, total extent, and relevant identity/roles. Byte and Unicode units remain distinct. |
| Provenance | Identity, citation, and evidence references; these references can be followed within the same snapshot. |
| Lexical match | Identity, owning Facet or null, label, node kind, available scope, matched field, original excerpt and offset, excerpt completeness, and repository/path citation. |

Graph Access constructs the shared result's `nodes` dictionary after pagination,
using metadata already indexed in the retained graph. MCP projects only this
dictionary and the returned records; it performs no additional graph query or
source read. Dictionary keys are canonical IDs, never new graph identities.
Preserve authored endpoint labels, falling back to the ID when no label exists.
Include the owning Facet identity
and label for Aspect endpoints. Every returned connection endpoint, path member,
rollup endpoint, and support endpoint must resolve in this dictionary. Include
each Aspect endpoint's owning Facet as another dictionary entry, once per
canonical ID. No unrelated nodes or recursive owner hierarchy belong in the page.

Connections, dependencies, paths, summaries, and claim lookup populate `nodes`
when they return graph records. Node lookup, selection, containment, registry, search,
content, Markdown, provenance, and empty graph results return
`nodes: {}` without resolving endpoint metadata. The empty field adds a small
serialization cost; metadata lookup, copying, and validation scale with returned
graph records and their distinct endpoints and owning Facets, not the corpus.
The `context` operation extends this dictionary with complete selected and
endpoint content as described above, including selected content when no
connections match.

Facet nodes and dictionary entries retain their owner and `facet_kind`; Aspect
nodes and entries retain their owner and `aspect_kind`. Other node kinds cannot
carry either classification. Full Aspect knowledge also retains `evidence`,
including an empty list when none was declared; navigation may omit it.

Incoming traversal leaves each stored source/target pair unchanged. Path
directions explain how those pairs were traversed; neither traversal nor graph
reachability asserts temporal order. Relationship Claims remain authored,
structural edges remain structural, typed references remain references, and
Facet rollups remain explicitly derived. Material context, conditions, and
evidence cannot be removed to make a record shorter.

Semantic Area `depends-on` connections retain the required `accepts` constraint
on the target area release. A bare version such as `1.2.3` accepts that release
alone; `>=1.2.3 <2.0.0` includes the lower bound and excludes the upper bound.
Perspective dependencies and other connections omit `accepts`. Registry meanings,
concerns, boundaries, value-set members, and supplied field descriptions contain non-whitespace text. An
authored Claim's optional `context` does too; omission means none was supplied.
Captured reference excerpts and authored knowledge retain their own empty-value
semantics.

Rollup claim supports reuse the compact connection record and retain identity,
endpoints, predicate, conditions, context when present, and evidence. Use
`lookup` on that ID and snapshot for the full projected claim. Content-reference
supports retain their compact connection because they have no standalone claim
identity. Their pointer addresses the original core node content, not the
rewritten MCP field tree. The source node's `content` operation and Facet/Aspect
reading tools supply captured support; explicit `provenance` on that source
identity locates its declaration. Structural edges are declared by the target
for `contains` and `provides-source-for`, and by the source for other structural
predicates. Use `provenance` or `content` on that declaring endpoint; Facet/Aspect
reading tools apply when its node kind matches. Do not invent edge IDs or
promise lookup for structural/reference edges.
`count` equals the supports in the returned chunk; `support_offset` and
`total_supports` locate it in the bounded group. Every support has the group's
category and predicate; content-reference groups use null for the predicate.
Continuation preserves these counts even when computation did not discover the
whole graph.

### Structured Knowledge And Coordinates

Full `content` maps field names to typed fields. Scalars use `value`; references
use a value containing only `$ref`; lists retain item types and order; tables
retain column order and scalar/reference cells. Objects retain introductory
`text`, an optional list or table `collection`, and named child `fields`.
An authored heading that differs from the field key remains as `label`.
Ordinary JSON objects and arrays in context-node content use the same object
and list forms; mixed lists retain nested containers. The detailed knowledge
schema governs these forms without enumerating domain field names. Object key
order carries no sequence claim; ordered knowledge uses lists or tables, and
the reading tools preserve the document's original section order.

For a list, `item_type` identifies homogeneous `string`, `boolean`, `number`,
`null`, `reference`, `list`, `table`, or `object` items. Scalars remain JSON
primitives; containers retain their typed field representation. For example,
`{type: list, item_type: number, items: [0, 5]}` preserves numeric values without
claiming mixed types. Use `mixed` when no single item type applies, including an
untyped empty list. Preserve a declared item type even when the list is empty.

Projection removes parser coordinates and redundant syntax wrappers, not
semantic content. Empty strings, false, zero, null, empty lists/tables/objects,
and omitted fields remain distinct. An omitted navigation body does not assert
that the full node is empty. A full Facet node still represents that node's own
knowledge; use containment for its Aspects or `read_facet` for its complete file.
Do not implement projection by deleting every underscore-prefixed key or every
field named `span`; transform the known parser representation and preserve
legitimate authored field names.

MCP omits generated source locations from ordinary records, including nested
connections and supports. Repository/path citations remain only on explicit
`provenance`, requested context provenance, focused full registry context,
lexical matches, and actionable diagnostics. These citations omit
source-coordinate spans. Authored fields named `citation`,
`location`, or `span` and declared evidence references remain knowledge. Core
records and captured reading extents retain their coordinates. `read_facet` and `read_aspect`
return unchanged authored Markdown in `content[0].text`. `content[1].text`
contains `Corpus read metadata: ` followed by the metadata JSON.
`structuredContent` includes the same Markdown in `text` alongside snapshot and
semantic identity, character offset and total, completion, and continuation.
Clients can use either text representation and must preserve whitespace and line endings.
The structured result omits source locations and generated citations.

### Completion And Recovery

Record pages include `offset`, `returned_count`, and `total_records`. `offset`
is the zero-based position of the first outer record, and `returned_count` is
the number returned on this page. The total is known before the last page when
the underlying computation has complete scope. It is null after computation
limits, unavailable scopes, or unresolved identities prevent a complete count.
Clients MUST NOT interpret the count of discovered records as that missing total.
Summary offsets count groups and authored records; a partially read group can
recur at the same offset until its `support_offset` reaches `total_supports`.
Text and byte pages omit these outer counters and retain their own units:
`offset` with `total_characters` or `total_bytes` inside the returned record or
definition context.

| Observation | Meaning and continuation |
| --- | --- |
| Empty records, `complete: true` | A valid query found no records in the inspected scope. |
| `has_more: true` and `next_cursor` | Another page of the same bounded computation exists. Retain earlier pages and repeat with the unchanged query. |
| `truncated: true` and `limit_reasons` | Computation stopped at `max-work` or `max-depth`. Narrow or increase a supported bound, then start without the old cursor to compute further. |
| `unavailable_perspectives` or unresolved-scope diagnostics | The answer cannot establish complete coverage of the requested scope. Explicitly unavailable focus is rejected instead of returning an empty success. |
| `complete: true` | This is the last page and no computation, availability, or unresolved-record condition makes the query incomplete. It says nothing about semantic sufficiency. |

These observations can occur together. A truncated computation may have several
pages; consuming its last page leaves `complete: false` and `total_records: null`.
An absent cursor establishes only that no further page is available from this
computation. Increasing `limit` changes page size, not the computation's work
or depth bound. Retain diagnostics with the result; some are findings carried
from validation rather than query limitations, so their presence alone is not
another completion test.

When reporting a no-match result, retain the submitted request with the response
and snapshot context. The request identifies the focus, path target, direction,
categories, predicates, search fields, and bounds that are not all echoed by
every operation. Preserve returned `connection_scope` or `report_scope` where
applicable. A narrowed query establishes absence only for its revised question;
it cannot complete an earlier broader search. For example, an empty path result
with `max-depth` is inconclusive, while a new query restricted to selected
predicates may exhaust its candidates and return a complete empty result.
That result says nothing about paths using the excluded connection categories
or predicates. A complete lexical miss likewise concerns the searched phrase
and fields, not every possible expression of relevant knowledge.

The [worked exchanges](examples/mcp-exchanges.yaml) show how an empty path query
can stop at its depth limit while a narrower query completes with no path.
They also show both pages of a truncated discovery result and a complete query
that retains a validation warning.

Continuation binds snapshot, operation, selection, focus, registry/search
arguments, detail, and all bounds. Changed arguments or an invalid/out-of-range
bookmark return `invalid-cursor`; retired snapshots return `snapshot-mismatch`.
Cache eviction may replay the same bounded computation but cannot change its
ordering or extend its budget. Definition context and Markdown offsets count
Unicode code points; captured content offsets count bytes. Rollup continuation
uses support offsets. There must be no missing or duplicated records between
pages of one computation.

MCP graph errors set `isError: true` and return the same `{error: ...}` in text
and structured content. `error` includes stable `code`, concise `message`,
projected `diagnostics`, and `recovery: {action, message}`. `argument`, when
applicable, is a JSON Pointer into supplied arguments, such as `/request/limit`.
Reading-tool errors translate identity addresses to `facet_id` or `aspect_id` and
omit addresses for the operation and selection supplied internally by the adapter.
Do not expose raw schema predicates, expanded default requests, or private
exception details. Preserve detailed internal diagnostics for their existing
consumers; compact diagnostic locations retain citations without spans.

The MCP adapter uses the error classification and recovery guidance below.
| Code | Interpretation and supported recovery |
| --- | --- |
| `invalid-query` | Fix the named shape, bound, or unsupported combination. |
| `invalid-selection` | Discover the required kind, category, or scope and correct the selection/focus. |
| `identity-not-found` | Discover a retained identity in the requested category or scope. |
| `scope-unavailable` | Inspect snapshot availability/status; choose an available scope or ask the operator to resolve preparation. |
| `content-unavailable` | Choose a supported captured reading operation or focused definition context; arbitrary file reads are not a recovery path. |
| `response-too-large` | Narrow the context identities or raise `max_response_bytes`, then restart without the old cursor. |
| `snapshot-mismatch` | Reopen the intended worktree with `open_workspace`. Restart with the new snapshot ID and keep the earlier answers separate. |
| `invalid-cursor` | Restore the original request and returned cursor, or restart without a cursor. |
| `invalid-snapshot`, `query-failed` | Contact the operator with the concise diagnostic; preserve the server log detail separately. |

## Adoption And Qualification

The current exchange governs running clients. The MCP adapter constructs fresh
responses from explicit structural field lists and validates their shape before
returning them. It validates the common envelope and adopted records against the
compact result schema, registry records against its strict `registry` definition,
and full content against `mcp-knowledge`. It also checks dictionary coverage,
owning Facets and their labels, path adjacency and direction, and support groups,
counts, and offsets. It enforces table row/column agreement during conversion.
Missing required metadata or an unsupported record rejects the whole query page.
The adapter returns a controlled error with no partial records and no core
response as a fallback. Optional navigation content does not
permit silently omitting requested full content. Ordinary authored content keys
remain open, including names such as `span` that have meaning outside a source
location.

The Corpus MCP Server supplies the core result and bounded interpretation metadata
through one retained access handle. It owns no MCP field list. Definitions
preserve empty collection types, while captured table facts preserve actual
column order. Direct Graph Access and Design Explorer keep their shared records
and coordinates.

Changes to compact MCP results affect that consumer representation. Deliver
them through the repository-wide software release, updating
producers, clients, tests, and guidance together. Do not add independent MCP
payload versions or increment Corpus Layout or Semantic Area versions for
presentation alone. Preserve existing full-record callers on their declared
core interfaces. Changes to shared registry/query behavior require their own
consumer checks; the MCP boundary does not make those changes private.

The [synthetic exchanges](examples/mcp-exchanges.yaml) cover definition discovery
and reading, node knowledge, complete focused context, a reverse-traversed labeled path, rollups, lexical
discovery, all three report modes, continuation, cutoff, unavailable scope, valid empty results, captured
content, and rejections. They are complete arguments and response objects, but
their IDs and bookmarks are illustrative rather than runnable snapshot handles.
Facet/Aspect examples keep authored text separate from the existing metadata.

The graph presentation tests extend those examples to three claims sharing two
Aspect endpoints and their two owning Facets. They compare the dictionary with
an equivalent presentation that repeats node and owning-Facet metadata at each
endpoint. Counts below use Python's default `json.dumps` and count the MCP text
block once; they are serialized character counts, not measured model tokens.
The tests verify the measured values against this table, so example changes
require the corresponding figures to be updated.

| Bounded example | Dictionary | Repeated endpoint metadata |
| --- | ---: | ---: |
| Three connections | 2,579 | 3,961 |
| Three alternative one-edge paths | 2,815 | 6,348 |
| One rollup with three supports | 2,605 | 4,224 |

These examples demonstrate deduplication when endpoints recur. Adding useful
labels can still increase a response relative to one containing only IDs.

The real transport fixture also compares context retrieval for the queue-capacity
Choice and queue responsibility-allocation Aspects in a packaged local-evidence
model. Every route starts with the
same discovered IDs and retrieves their direct connections, endpoint content,
predicate meanings, and evidence. The focused route looks up each distinct
endpoint and Source Reference once. The batched route reads full child Aspects
per owning Facet and all Source References; the whole-Facet route reads their
complete Markdown files. Both broader routes can retrieve extra knowledge.
The table counts tool calls and UTF-8 response text bytes once, excluding common
discovery, MCP transport wrappers, and the duplicate structured content. Context
uses default options with provenance omitted. These are fixture observations,
not latency or model-token measurements and not a claim of optimality for every
possible existing query sequence.

| Selection | Context calls / bytes | Focused calls / bytes | Batched calls / bytes | Whole-Facet calls / bytes |
| --- | ---: | ---: | ---: | ---: |
| One Aspect | 1 / 5,731 | 5 / 7,792 | 5 / 8,392 | 5 / 9,608 |
| Two Aspects | 1 / 6,847 | 7 / 12,702 | 7 / 13,302 | 7 / 14,518 |

The same real fixture reconciles report counts against complete inventories in
the selected Perspective. The table records tool calls and response bytes across
all pages with `limit: 200`, using the same default JSON serialization and UTF-8
text-byte method.
The report supplies aggregate answers and scope metadata, while its inventory
retains the individual supporting records. These are different levels of detail.

| Report | Supporting inventory calls / bytes | Report calls / bytes |
| --- | ---: | ---: |
| Populated kinds | 1 / 2,152 | 1 / 1,783 |
| Connection counts | 1 / 6,232 | 1 / 2,381 |

Schema tests MUST cover request constraints, optional defaults, typed knowledge, result
families, completion states, errors, and vocabulary-independent references.
Runtime adoption must additionally verify projection fidelity, dictionary and
support integrity, search normalization and chunk boundaries, continuation,
source authorization, generation consistency, and actual `tools/list` behavior.
Those runtime claims are not established by synthetic schema examples.

The stdio integration runs the executable investigation against a disposable
queue-admission model with prior real policy validation. Each process prepares
once through the recorded lifecycle reader. It checks actual Python MCP client
`tools/list` responses, validates example calls and answers against the advertised schemas, verifies discovered-ID
reuse and unchanged continuation arguments, and compares readings with the retained
capture. Representative rejected requests exercise the same transport. Separate
processes retain independent snapshots; queries neither rebuild nor reparse.
The same stdio capture qualifies all three report modes against complete node and
connection inventories, including eligible endpoint populations, incoming
Perspective filters, pagination, and incomplete measurements. Absence results
lead to unchanged authored Facet reads. Serialized response comparisons count
each MCP text block once as UTF-8 bytes using the default JSON serialization;
they compare the compact report with its supporting inventory, not equivalent
levels of detail or measured model-token use.

Size measurements must identify the serialization and counting method. Measuring a serialized
response establishes its size in the stated units. Token counts require a tokenizer for the
selected model.
