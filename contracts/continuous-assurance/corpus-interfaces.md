# Corpus Exchange Interfaces

This document defines the source metadata and policy boundary and
records the existing Python and serialized exchanges. The
[Versioning Specification](../../product/design/versioning-specification.md)
owns software identity, layout support, area releases, and production provenance.

The Markdown front end produces source facts, the Corpus Compiler produces
graph facts, and the Integrity Engine produces validation results. Each
boundary uses JSON data validated by a JSON Schema Draft 2020-12 document in
`schemas/`. YAML is the repository serialization for schemas and release
manifests. These contracts implement the
[Corpus Domain Specification](../../product/design/domain-specification.md)
and [Corpus Architecture Specification](../../product/design/architecture-specification.md).

## Source Metadata

Capture corpus context under the selected layout using the
[context metadata contract](corpus-markdown-convention.md#context-metadata)
and `corpus-context.schema.yaml`. Capture each selected Semantic Area manifest
under `semantic-area.schema.yaml`; its identity and release must agree with the
selected binding. Corpus context and area manifest schemas retain their stable
schema identities; layout versions select their source contracts. The
[shared layout selector](../../src/continuous_assurance/source_layouts/selection.py) resolves
each declared version against its distributed definition.
Context decoding and graph/snapshot qualification preserve each local Source
Reference's Repository identity, relative path, and optional line range.
They validate the Repository declaration without acquiring its cited files.

Validation reports retain `execution.software_release`, selected layouts and
area releases, captured source bindings, executed policies, and the validation
outcome. Associated validation and review records retain production and
acceptance evidence under
[Context Metadata And Execution Records](#context-metadata-and-execution-records).

### Context Ownership Across Selected Roots

Apply [shared Perspective ownership](corpus-markdown-convention.md#shared-perspectives-across-roots)
when selected roots contribute to one Perspective. `inputs.contexts`
records each context's declared members, not every Facet stored beneath its
root. A context without Perspective declarations contributes an empty
`perspectives` list. Capturing a combined selection supports assembly and
validation; it does not establish an atomic publication across repositories.

## Context Metadata And Execution Records

Within a selected model, `model/corpus-context.yaml` holds the corpus identity,
modeler reference, and member Perspective identities and governing versions.
Validation and review records remain outside `model/` in the locations owned by
the lifecycle contract. Capturing these records does not establish acceptance.

The [System Model Construction workflow](../../modelers/compact/workflows/system-model-construction/main.md#validation-and-handoff)
links each group's `construction/<perspective_group>/validation.json` from its
`handoff.md`. This generated reference locates a full audit report under
`validation/` according to the [Agent Tools report contract](../agent-tools/design.md#model-lifecycle-and-maintenance).
The report's `execution.software_release` identifies the execution that produced
it; reuse retains that original execution evidence. The value comes from the installed
`continuous-assurance` distribution metadata, whose authored source is
`[project].version` in [pyproject.toml](../../pyproject.toml). Corpus context and
Semantic Area manifests contain no software-release field.

Retain the applicable report references, full audit files, and acceptance records
with the model. A later rebuild records its own execution separately without
replacing earlier evidence.

## Semantic Area Release Supply

For a [layout that requires a package reference](modeler-package.md#corpus-context-reference),
the model context selects a modeler identity and revision. The loader resolves `modelers/<id>/`
beside the tooling
resources, or the caller's explicit `modeler_root`. Its manifest must match the
modeler identity. Revision equality is required by default; an Explorer reading
selection may set `require_modeler_revision=False` under the
[versioning rule](../../product/design/versioning-specification.md#modeler-reference-in-corpus-context).
That selection still requires matching area releases and supported layouts.
`inputs.modeler` records the resolved reference and captured manifest binding.
`inputs.contexts[].modeler` preserves each context's reference. Package
manifests use the local origin `repo:modeler`; their paths are relative to the
selected package. Absolute installation paths remain caller configuration.

The selected package supplies its contained `semantic-areas/` directory.
For a supported layout whose context schema forbids `modeler`, callers supply one complete area directory
through `area_root`. A missing required package reference is an error. A combined load uses one
source for its areas and checks dependencies within that
set. Each area is an immediate child directory with a `manifest.yaml`. Absolute roots remain
caller configuration and do
not enter serialized input records.

The loader visits every package, captures its manifest, and derives the area
identity, release, and layout. It captures each declared model, profile,
template, policy, and policy test under that layout. Manifest identities do not
derive from directory names. Dependencies must resolve within the supplied
set, satisfy their declared ranges, and form a DAG. Duplicate identities,
missing dependencies, unsupported layouts, and unavailable members produce
attributable diagnostics. The engine checks corpus conformance against this
set; it does not substitute releases or search for another combination.
Combined-load layout scope follows the [Versioning Specification](../../product/design/versioning-specification.md#source-layout-contract-versions).

Captured input records retain each area's identity, release, layout version,
manifest binding, and member bindings. Area files use the local origin
`repo:semantic-areas`, with paths relative to the supplied directory. This
origin always records `source: local-files`; neither a checkout commit nor
deployment details are captured. The same rule applies to repository execution
and distributed packages. Software schemas and shared policy libraries retain
`repo:tooling`, and corpus provenance remains independently committed or local.

Source loaders own acquisition. Structural reading and semantic interpretation
consume captured bytes without rereading area files. Callers keep local files
unchanged during capture and invoke a new load after edits. Invalid areas block
their dependents while independently usable areas and diagnostics remain
available. Area supply requires no Git metadata, release registry, automatic
download, or extra configuration file.

## Semantic Area Definition Exchange

**Current implementation:** `semantic-area-definitions.schema.yaml` describes
reusable area definitions
without requiring a corpus. `SemanticAreaCatalog.load(area_root, tooling_root=...)`
captures every local area manifest and its declared members through
`repository_sources`. The same model and profile readers supply corpus decoding,
registry compilation, and this definition service.

A catalog lists usable `SemanticAreaDefinition` values with area identities,
versions, dependencies, purpose, competency questions, Facet and Aspect kinds,
predicate constraints, nested field structures, and captured source explanations.
Ordered arrays preserve model inventories, profile headings, and table columns.
Every kind and field retains its source location. These definitions constrain
possible instance knowledge; a kind relationship does not assert an instance
Relationship Claim.

`resolve(area_id, version=...)` returns the requested captured release or
located diagnostics. It never substitutes another release. Corpus preparation
supplies normalized documents and cached model resolutions to
`SemanticAreaCatalog.from_prepared`. The resulting definition exchange is retained
in the consumer snapshot. `resolve_definition` selects its governing release
without parsing or resolving definitions again. Standalone exploration
captures the local area set once per catalog. Design Explorer retains that catalog in its
configuration and retries acquisition failures on later requests. Area and
tooling files must remain unchanged during the process; restart after editing them.

This exchange records only `repo:semantic-areas` resources with `source: local-files`.
Corpus revisions and system instances do not enter this boundary. Invalid areas
and their dependents are unavailable, while independently usable definitions
remain listed. `complete: false` and diagnostics preserve that distinction.
Selecting one area narrows the returned definitions, while `inputs`, diagnostics,
and completeness continue to describe the full captured catalog. This keeps an
archived exchange from claiming complete validation of a declared but unusable
input. Python consumers that need only one area's availability use `resolve`;
`definition_data` serializes that result without copying the intermediate model,
and `describe` supplies lightweight navigation metadata.
The service aggregates independent acquisition and definition faults, stopping
profile binding when its model or value-set prerequisite is unusable.

## Captured Snapshot Exchange

Current-file model consumption accepts a prepared model root without a
catalog, commit, or clean tree, preserving `source: local-files`. A model root
inside a Git checkout does not select committed capture implicitly. Root binding,
evidence scope, and stability follow the [workspace contract](model-workspace.md).
Filesystem selection binds `model/corpus-context.yaml` beneath that root and
reuses the captured source, graph, validation, and snapshot exchanges.

Existing explicitly committed operations require the clean-checkout boundary
checks defined by the
[source capture requirements](../../src/continuous_assurance/corpus_sources/design.md).
`load_sources` returns captured bytes with in-process checkout guards. Split
pipelines call `LoadedSources.verify_unchanged()` once after their final stage;
`compile_corpus`, `check_corpus`, `prepare_graph`, and `build_loaded_sources` do
this themselves.
An observed checkout change raises `SourceChangedError` with code
`corpus.source-changed` and returns no accepted result or snapshot. A retained
snapshot remains independent of later checkout edits. The guards are runtime
state, not part of a serialized exchange or a new provenance field.

`corpus-build-result.schema.yaml` governs the runtime's preparation evidence.
Loading, compilation, and validation remain separate outcomes. The result retains
a candidate `graph_facts` envelope, or null when compilation could not produce
one, alongside its validation report and loading diagnostics. A candidate graph
may remain diagnostic material with no consumer snapshot. The build's opaque `id`
also identifies failed attempts.

`corpus-snapshot.schema.yaml` carries consumer data: `graph` records, `documents`
with reading syntax and original text, captured `content`, resolved `definitions`,
`inputs`, and `availability`. It contains neither `LoadedSources` nor source-fact
and validation envelopes. Its opaque `id` identifies the served snapshot; `build_id`
identifies the associated evidence. Neither replaces a source commit or area release. Content uses canonical base64 with repository/path
bindings and capture roles. Local inputs retain `source: local-files` and have no
immutable revision identity.

### Captured Context And Reading

`inputs.contexts` projects each schema-valid captured context's corpus
identity, source binding, and complete declared Perspective member set. It retains
unavailable members and their governing area releases.
Compilation, validation, rebuilding, and snapshot qualification preserve these
values. Snapshot qualification compares them with the retained context bytes
and checks member metadata against retained Perspective nodes; it does not
consult Git history or establish publication acceptance.

`content_locations` maps Facet and Aspect identities to captured source locations
for reading. Preparation records a Facet's complete file and each Aspect's H2
through the start of the next document-level H2, or EOF for the final section.
It reuses the structural decoder's section boundaries, which exclude headings
inside code, quotes, and lists. Nested headings and all intervening whitespace
remain in the extent. A following Relationships section is outside the Aspect.
The graph's declaration locations retain their narrower diagnostic and navigation
meaning. The index contains locations, not copies of each identity's text.
Snapshot qualification checks identity coverage, source bindings, coordinates,
whole-file Facet bounds, and Aspect boundaries against retained declarations and
syntax. Heading facts retain `document_level`, so qualification requires each
Aspect to end at the next document-level H2 or EOF without accepting a quoted or
list-nested heading. It indexes section ends once per document and shares the
captured text's coordinate index with other source-location checks. These
consistency checks do not parse Markdown again.

### Qualification And Evidence

`validate_snapshot` first checks the exchange schema, then aggregates consistency
faults in content, source spans, definition provenance, and availability.
`validate_build_result` additionally checks the build identity, input bindings,
retained graph records, projection counts and completeness, and
availability against the report's executed checks and dependency scopes. A malformed
schema stops dependent checks. A build with no available Perspective retains its
report and candidate graph but has `snapshot: null`.

`CorpusBuildResult.from_payload` validates an exchanged build before constructing
immutable retained objects. The integrated builder uses the same qualification
boundary once. Public dictionaries are detached copies and captured bytes are
immutable. Graph Access requires the qualified Python `CorpusSnapshot`; it does
not serialize or revalidate build evidence on construction. Validating a snapshot
exchange alone does not prove policy execution; receiving a build for runtime
consumption requires its associated report. These checks establish consistency
of the producer's evidence, not a new semantic-policy pass or publication acceptance.

### Build Coordination

The Python `prepare_graph` entry point captures once and delegates to
`prepare_loaded_graph`. Both return a build-local `GraphPreparation` containing
the `PreparedCorpus` and `CompilationResult` from the shared compiler.
Preparation binds parsed facts, declarations, and governing definitions to the
captured bytes. It neither prepares integrity policies nor invokes OPA, and it
does not request the shared policy suite. The loader still captures the selected
area members. Partial or unavailable projections retain their diagnostics;
compilation completeness establishes neither validation success nor query
availability. This in-process result is not a qualified `CorpusSnapshot` or a
serialized exchange.

`build_corpus` requests the shared integrity policies before capture and delegates
to `build_loaded_sources`. The latter uses `prepare_loaded_graph`, then prepares
the policy plan from the same capture before full source and graph validation
and snapshot qualification. Both paths therefore complete the same preparation
operation; policy configuration errors can be raised after compilation. Source
validation reuses the prepared declarations and definitions while executing its
independent checks. Existing full-build callers retain their result and failure contracts.
Both capturing entry points perform the final committed-checkout guard before
returning. A caller using `prepare_loaded_graph` owns that guard after completing
its larger operation, just as a caller using `compile_sources` does.

Committed selections bind the selected commit; each
build opens a clean checkout at that commit and reads tracked files from disk.
Capture merges roles without another read of the same requested path and still
checks each package boundary. Git checkout guards remain local to that captured
operation. The separate current-file interface keeps its caller-owned
stability assumption.

`validate_corpus` exposes the retained validation report to CLI/CI callers. Neither
entry point writes graph artifacts or changes the corpus checkout. Runtime
consumers follow the shared
[snapshot replacement requirements](../../src/continuous_assurance/corpus_runtime/design/snapshot-replacement.md)
when accepting or rejecting a replacement built through these interfaces.

### Lifecycle Qualification

The lifecycle layout selects `method: recorded-model-lifecycle` in the existing optional
qualification envelope. `validation` carries the current lifecycle qualification;
`preparation` retains current loading, compilation and storage provenance. The
reader verifies fixed state/validation schemas, their attempt/digest associations,
whole-candidate check coverage, current target and scope, and captured candidate,
resource and semantic-record receipts, plus independent private local provenance,
before admission. It repeats live source,
storage and receipt checks before returning. Source and catalogue are captured
layout members; neither target T nor previous baseline B is admission authority.

The validation exchange uses `execution.basis: compact-model-lifecycle` with the
producer software release, current scope and retained actionable diagnostics.
It deliberately omits the older full report's projection counts and success
inventories. Consumers must discriminate this representation rather than invent
those values or require retired reports. Recorded lifecycle admission reuses graph
preparation without executing policies at read time.

An imported passing claim without local provenance is available only as
`reported_validation` in inspection results. It supplies no qualification;
Design Explorer's current validation report remains incomplete. MCP reports
`author-reported` separately from `locally-verified` and `inspection-only`.
Explicit local validation establishes provenance without making reader access
execute policies or write records. Local verification establishes deterministic
conformance, not the truth of authored judgments.

Design Explorer's preserved-model browsing exception retains the same historical
qualification and verifies unchanged candidate and semantic-record receipts.
Preparation diagnostics carry `design-explorer.qualification-stale` with warning
severity, so the earlier pass cannot be presented as current qualification.
Its preparation storage is `{kind: local-files, root: <canonical model root>}`:
these are captured local files, without a verified storage commit. This changes
no persisted model metadata and does not relax the shared reader's admission.

### Perspective Availability

Integrated validation records `perspectives` as `ScopeAvailability` entries.
Each entry identifies its files, dependency closure, compiler completeness,
validation coverage, executed checks, and direct blocked dependencies. When
projection is unavailable, the scope still records the declared Perspective
dependency closure; its file list is empty because no compiled scope supplies
file coverage. That diagnostic scope grants no query availability. An entry
MUST be available only after complete compilation and successful source and graph
validation cover its dependency closure. Missing evidence is unavailable. A
partial whole-system graph can retain an independently validated Perspective;
consumers MUST restrict browsing to available scopes rather than treating that
whole graph as complete.

The compiler attributes findings through declared context spans, structural file
paths, and captured area assets. Unattributable findings remain shared
prerequisites. When the full build fails, graph validation checks each complete
dependency closure using records from the existing compilation and the same
captured policies. Unavailable dependencies propagate to their consumers. No
second compilation reconstructs a graph for a consumer.

Compilation retains one context scope index for the builder and availability
derivation. Findings are attributed to each dependency closure, including on
warning-only successful builds. A successful global evaluation covers its
subscopes; a complete global evaluation can also be reused for an identical
scope when it fails. Other complete scopes are evaluated over selected existing
records, with ownership levels collected before adding children so malformed
chains cannot make selection depend on record order.

## Graph Query Exchange

The [MCP query contract](corpus-mcp-query.md) defines a separate
presentation boundary after bounded Graph Access queries. The detailed records
in this section remain the contract for direct consumers; MCP preserves their
meaning through its declared projection. Shared request and computation semantics
apply to both representations.

`graph-query.schema.yaml` and `graph-result.schema.yaml` define the reusable
consumer query boundary for the in-memory `GraphAccess` implementation and its
application adapters. A request names one opaque snapshot ID. A result retains
that ID, the operation and selection, available
Perspectives consulted, unavailable Perspectives encountered, and their retained
diagnostics. Querying never grants publication acceptance or creates semantic
facts. The Python entry points and application integration are shown in the
[Graph Access guide](../../docs/graph-access.md).

### Snapshot Description

`GraphAccess.describe()` returns `snapshot-description.schema.yaml` for reuse
across queries. It identifies the snapshot and associated build, captured
repository revisions, local tooling provenance, selected area releases, and
Perspective availability with known Repository, Modeled System, and Semantic
Area axes. Missing declarations leave those axes absent without granting access.
Its `provenance.contexts` retains corpus and member metadata, including
unavailable members, separately from query availability.
For a packaged context, `provenance.modeler` retains the captured package `id`
and `revision` when the context declares a package. This reference identifies the package
contents separately from each Semantic Area release.
The description omits file inventories and check execution. The associated
`CorpusBuildResult` retains those details for build inspection and validation
reporting. Ordinary graph and lens results never repeat them.

Captured corpus revisions identify the Markdown read by the builder. Declared
evidence revisions belong to the selected Source Reference's structured detail;
they are not replaced by the corpus commit or opaque snapshot ID. Perspective
versions remain available through lookup and mirror governing area releases.
The selected context determines membership. Query filters select views within
that capture; they do not select historical member combinations.

### Scope Selection

Selection fields are optional and conjunctive: `repository`, `system`, `area`,
`perspective`, `facet_kind`, `facet`, `aspect_kind`, `aspect`, and `node_kind`.
Repository membership follows the selected system's declared repositories;
individual source locations retain file provenance. A shared node must satisfy
the selected axes within one Perspective participation. Kind filters use
registered identities. A concrete `identity` supplies the focus; when omitted,
the most specific concrete selector supplies it, in this order: Aspect, Facet,
Perspective, system, area, repository. Filters constrain focus selection;
traversal may reach other available scopes.
Source References declared in a selected context participate in that context's
Perspectives even before they are cited. This browsing participation does not
add an authored owner or a dependency. Typed structural and evidence relations
can supply further participation; arbitrary graph reachability cannot.

For `connections` and the connection-based report modes, optional
`source_perspective` and `target_perspective`
canonical IDs constrain the stored endpoints independently of the focus. Each
supplied selector must identify an available Perspective; the source and target
must satisfy their respective selectors. Omission leaves that endpoint
unrestricted. Membership uses the ownership and typed participation rules above,
including shared nodes; it is not inferred from an identity prefix. Selecting
different Perspectives does not by itself establish a cross-Perspective authored
relation: a shared endpoint may participate in both. Use the returned connection
and its authored context to determine what is asserted. These filters do not
change `selection` or expand the focus's incident inventory. Other operations
reject the endpoint selectors.

### Operations And Record Detail

| Operation | Result semantics |
| --- | --- |
| `lookup` | One node or authored claim with its original fields and location. |
| `context` | Selected Aspects or authored claims with direct connections, complete endpoint content, predicate definitions, evidence details, and optional provenance. |
| `select` | Compact nodes matching the selection; claims are queried through connections or identity lookup. |
| `containment` | Compact direct children, owner, or both for Perspective/Facet/Aspect ownership. Facet Kind remains a classification. |
| `connections` | Distinct incident structural edges, authored claims, and typed content references. Perspective and Facet focus includes owned descendants. |
| `dependencies` | Bounded transitive `depends-on` edges from a Perspective or Semantic Area; incoming direction gives reverse impact. |
| `paths` | Bounded simple paths from a focus node to the required `target`, with each original connection and traversal direction. A path contains at least one edge. |
| `summaries` | Incident connections grouped at their Facet endpoints where an Aspect endpoint is lifted. Each derived record retains the bounded `supports` and count. Whole-Facet claims remain authored. |
| `content` | A node/claim's captured source span, or a captured file selected by `source` within an available Perspective's validation closure; a capture with only the supporting role may also be opened in an available Perspective. |
| `markdown` | Unchanged authored text for an explicit Facet or Aspect `identity`: the complete Facet file, or the Aspect's H2 and content through the next document-level H2 or EOF. |
| `document` | Captured heading, link, and code facts for the Markdown file containing an identity, or a file selected by `source` under the same scope rules as content. Facts retain their original IDs, spans, heading ancestry, and source order; ordinary links and Mermaid blocks assert no graph relationships. |
| `provenance` | The node/claim identity, source location, and declared evidence references. |
| `search` | Literal text discovery in captured titles, headings, and prepared Markdown, with one bounded original excerpt per matching node. |
| `report` | Aggregate retained instances or connections, or find Facets with no matching connections, using the required `report_kind`. |
| `file-evidence` | Find authored Aspect and Relationship Claim evidence uses of explicit local source files, retaining each Source Reference and original support. |

`select` and `containment` default to summary records containing identity, node
kind, applicable Facet or Aspect kind, ownership, label, authored heading, and
source location. The label uses the authored heading, then the declared title,
then the identity. Summaries carry navigation information, not assertions about
omitted content or evidence. `detail: full` returns each selected node's original
structured content and evidence under the same work and pagination bounds.
`detail: summary` explicitly selects the default. Registry retrieval also uses
`detail` as described below; other operations reject it. Lookup always returns
the complete selected node or claim. A cursor
binds the supplied detail option as part of the request.

### File Evidence Lookup

`file-evidence` requires `source_files`, an ordered list of 1–200 distinct
`{repository, path, revision?}` selections. `repository` identifies a declared,
available modeled Repository; it is independent of the repository storing the
model and of a catalog repository ID. `path` follows `corpus-common.relativePath`
and preserves case and Unicode. An optional `revision` is a full lowercase Git
commit ID. The operation rejects scalar `identity`, direction, category, and
predicate filters. Ordinary `selection` constrains the consuming Aspect or at
least one endpoint of a consuming Relationship Claim, using the same conjunctive
Perspective participation rules as other queries.

Only a Source Reference with explicit `source: local-files`, `repository`, and
`path` supplies a file binding. URI references are unsupported, including GitHub
blob URLs. Lookup neither opens source files nor resolves filesystem aliases,
Git history, network addresses, or Markdown links. Deleted files therefore remain
queryable from the retained model. Optional evidence line ranges survive unchanged;
matching is at file granularity and does not compare line overlap.

Each `file-evidence` record carries `source_file`, the normalized repository/path
`locator`, the full original `source_reference`, `consumer_kind`, `consumer_id`,
`evidence_index`, `evidence_pointer`, and `support`. For an Aspect, `support` is its
existing structural `grounded-by` connection. For a Relationship Claim, it is the
original claim whose evidence list contains the reference at that position. The
operation creates no claim-evidence edge and does not interpret content references
as evidence. The page's `nodes` dictionary covers these supports' endpoints, the
Source References, and required owning Facets.

Local evidence does not identify immutable source bytes. `revision_status` is
`unverified` when the request supplies a revision and `not-requested` otherwise.
A requested commit never filters out candidates or replaces an evidence revision
with a model publication, captured corpus commit, or snapshot ID. Every page,
including an empty page, echoes the complete requested `source_files`.

The derived index inspects exact file bindings before unresolved candidates,
using stable consumer order within each group so unsupported evidence cannot
consume the budget before known bindings. Each inspected use, including one
rejected by scope or an unresolved use rejected by a known locator axis, and
each emitted match consumes one `max_work` unit. Results sort
by requested repository, path, optional revision, Source Reference identity,
consumer kind and identity, and evidence-list index. Ordinary record limits,
continuations, and cache replay apply; exhausting a cursor cannot extend the
original work budget.

Potentially relevant unsupported locators produce
`corpus.graph-file-evidence-unsupported`. Missing or ambiguous references,
consumers, locators, or original supports produce
`corpus.graph-file-evidence-incomplete`. The first 20 distinct lookup problems
retain their consumer and evidence-list pointer. Additional problems contribute
an omission count for each of these two diagnostic codes, without retaining
their per-use details. The same bounded sample and counts appear on every page;
counts cover inspected uses only and do not imply that work-limited discovery
finished. Narrow the file or consumer selection to investigate omitted details.
These lookup limits do not reclassify the snapshot's validation status.
Known unrelated files and consumers are excluded before
their problems affect the answer. Unavailable selected scopes and unresolved
participation remain visible under the shared availability rules. Such a result
has `complete: false` and `total_records: null`, even after its final page.

Completion certifies retrieval of the selected retained evidence uses only. It
does not certify source revision agreement, model freshness, or semantic impact
coverage; an empty result does not establish that a source change has no impact.

### Inventory And Connection Reports

`report` requires one of three `report_kind` values. Reports describe retained
graph facts in the selected snapshot. Populated kinds and observed connections
do not establish semantic sufficiency, expected coverage, or corpus validity.

| Mode | Population and result |
| --- | --- |
| `kinds` | Uses ordinary node `selection`, without an `identity`. Each `kind-count` row names `kind_category` (`node-kind`, `facet-kind`, or `aspect-kind`), `kind`, and `count`. Only populated kinds appear. Denominators are selected `nodes`, `facets`, and `aspects`; kind families overlap and must not be added together. |
| `connections` | Uses the same focus, direction, category, predicate, and stored endpoint Perspective filters as `connections`. Each `connection-count` row groups one `connection_category` and `predicate`; Content References have a null predicate. Denominators count matching `connections`, those with two Aspect endpoints (`aspect_pair_connections`), and those whose endpoints both map to Facets (`facet_pair_connections`). |
| `unconnected-facets` | Requires a Perspective or Facet focus. Each `unconnected-facet` row gives a `facet_id` and `matching_connections: 0`. The `facets` denominator counts Facets in that focus before connection filtering, including Facets without Aspects. |

Connection rows distinguish `occurrences`, `distinct_aspect_pairs`, and
`distinct_facet_pairs`. An occurrence is one retained connection record under
the existing connection identity rules: different reference pointers or claim
IDs remain separate. Both pair counts retain stored source-to-target direction.
Aspect pairs require two Aspect endpoints. Facet pairs map each Aspect to its
owning Facet and leave a Facet endpoint unchanged. Other endpoint kinds are
excluded from that pair count; `non_aspect_occurrences` and
`non_facet_occurrences` disclose those exclusions in each row. A whole-Facet
claim remains authored; report aggregation does not change `summaries` or turn
multiple Aspect connections into another authored assertion.

For example, references from six Aspects in one Facet to three Aspects in
another yield 18 occurrences, 18 Aspect pairs, and one Facet pair. A second
reference pointer between one of those same Aspect pairs raises occurrences to
19 while leaving both pair counts unchanged. Counts from different predicates
or categories are separate; adding their distinct-pair counts does not compute
the number of unique pairs across those groups.

Absence applies to the combined connection filters. Selecting several categories
asks which Facets have zero matches across their union; request each category
separately to identify absence in each one. Outgoing queries cover the source
Facet, incoming queries cover the target Facet, and `both` covers either endpoint
within the focus. Connections to an Aspect count for its owner. The report
asserts measured absence only. Read the returned Facet's full authored text
through `markdown` or MCP `read_facet` to inspect applicability, exclusions, or
outstanding work; the report never classifies prose into a disposition.

Every page retains `report_scope`, `denominators`, and `measurement_complete`.
`report_scope` identifies the mode and, for connection modes, the normalized
connection scope described below; the envelope's `selection` remains effective.
Aggregation precedes paging. `measurement_complete` can therefore be true while
`has_more` is true and `complete` is false. A work cutoff, unavailable scope, or
unresolved identity makes the measurement incomplete: count rows are lower
bounds, every denominator and `total_records` is null, and absence rows are
withheld. Exhausting report pages cannot certify an incomplete measurement.
Completeness applies to the whole requested report, not independently to each
Facet. A gap encountered while enumerating the focus or checking a potentially
matching connection suppresses every absence row, even for a Facet whose own
connections were fully inspected. Known endpoint Perspective mismatches are
excluded before availability accounting, as in ordinary connection queries;
an unrelated unavailable Perspective does not by itself invalidate a report.
An empty complete report has zero matching groups or absent Facets, with known
denominators; it is not an unavailable result.

Reports share one `max_work` budget across population enumeration and connection
inspection. Candidates rejected by filters still consume work. Cursors bind the
mode and all filters and replay the same bounded computation after cache eviction.
Rows use stable order: kind family then kind ID, connection category then
predicate, or Facet ID. `limit` pages these rows without extending the computation.
To inspect supporting connection identities, replace `operation: report` with
`operation: connections`, remove `report_kind`, and retain the same scope and
filters. Use `select` to inspect instances behind kind counts. Composition or
responsibility investigations must discover a declared predicate and inspect its
authored claims, optionally through existing `summaries`; reports infer neither
relationship from labels or reference volume.

### Focused Content With Context

`context` requires `identities`: 1–20 distinct canonical identities selecting
either Aspects or Relationship Claims. Mixed kinds, Facet identities, a scalar
`identity`, `detail`, and field slicing are rejected. Every selected identity
must belong to the supplied selection and an available scope. Validation is
fail-fast; an unknown or unavailable selected identity rejects the request.

Aspect requests retain each selected Aspect's complete structured content and
evidence. They discover directly incident connections, defaulting to both
directions and the `relationship-claim` and `content-reference` categories.
Existing category and predicate filtering applies. Claim requests retrieve only
the selected claims and reject explicitly supplied direction, category, or
predicate filters, including values equal to the defaults.
Python requests and serialized context requests preserve omitted filters so
that continuation and transport do not turn an omitted filter into an explicit
one. Aspect mode applies its defaults after resolving the selected kind.

Each emitted connection retains its original fields. The `nodes` dictionary
includes complete endpoint nodes and navigation records for owning Facets.
An actual Facet endpoint includes its owned Aspects; an owner included only for
navigation does not expand. Endpoint content does not initiate another
connection traversal. Complete Aspect bodies preserve qualifications without
guessing dependencies among fields or inferring conditions from prose.

The response adds `requested_identities`, a `predicates` dictionary of captured
definitions, and an `evidence` dictionary of full Source References cited by
returned content and claims. All dictionaries use canonical identity keys and
deduplicate within a page. `include_provenance: true` adds a `provenance` mapping
from returned full node, claim, and evidence identities to captured locations;
omission defaults to false. Source References retain their declared revisions.
This operation does not read their external source files or infer graph links.

`limit` counts connections. One `max_work` budget covers candidate inspection
and context assembly, including repeated node inspections across context units.
An unfinished or unavailable unit is never emitted as a partially supported
connection. Availability and computation diagnostics make the result incomplete
and its `total_records` null. If selected Aspect content cannot be assembled,
the response contains no selected content and identifies that failure in a
diagnostic. Explicitly unavailable selected identities still reject the query.

`max_response_bytes` defaults to 65,536 and accepts 1,024–1,048,576 bytes. It
bounds the serialized JSON result, including dictionaries, diagnostics and the
cursor. A page contains the selected Aspects and whole connection/context units;
following pages may repeat shared context so each is independently interpretable.
The core boundary measures `json.dumps(result.to_payload()).encode("utf-8")`.
An adapter may supply a measurement of its complete consumer representation
through `GraphAccess.query(query, measure=...)`; the callback must preserve the
provided knowledge and perform no additional graph or source access.
Supplying a callback for another operation is rejected with `invalid-query`.

When the selected content or one required context unit cannot fit, the query
rejects it with `response-too-large`, the blocking context identity, and guidance
to narrow the selection or raise the bound. It never shortens authored values.
Continuation binds all selections and bounds. Replaying a page recomputes the
same finite result and does not extend its work budget. Completion describes
the requested retrieval, not the sufficiency of the modeled knowledge.

### Endpoint Dictionary

Every result includes a `nodes` dictionary keyed by canonical node identity.
For returned connections, paths, and rollups, it contains the endpoints' compact
navigation records and the owning Facets of Aspect endpoints. Claim lookup and
dependency results follow the same rule. The dictionary includes returned
support endpoints, not supports on later pages. Its records preserve labels,
classification, ownership, headings, and source locations without full content
or evidence. Each dictionary key MUST match its record's `id`. Aspect owners
MUST resolve to Facets in the dictionary. Labels use the same heading/title/ID
rule as discovery. Other results, including node lookup and empty graph pages,
carry an empty dictionary and perform no endpoint resolution.

Graph Access resolves this metadata from its retained index after pagination;
it does not run another traversal or extend the query's work budget. Required
metadata must remain available and unambiguous in the same snapshot. Inconsistent
dictionary coverage, path adjacency or direction, or rollup support grouping
and counts reject the page as `invalid-snapshot`. Result values remain detached
from the retained index. Consumers need no additional calls merely to name
the returned graph.

### Direction And Connection Categories

`direction` accepts outgoing, incoming, or both. Category and predicate filters
select stored connection types and predicates; content references have no
predicate and therefore do not match a nonempty predicate filter. Incoming
traversal preserves stored source and target. Paths record the traversed
direction separately. A reference record includes the compiler's content
pointer, location, and the captured source excerpt as `context`. Neither a
reference nor a derived summary acquires a claim identity.
Connection endpoint selectors retain this stored direction even for `incoming`
or `both` traversal. To query the reverse authored pair, swap the source and
target Perspective selectors. Category, predicate, and endpoint filters apply
together before pagination; candidates rejected by any filter still consume
the query's work budget.
Dependency queries require `structural` among their categories and either an
empty predicate filter or one containing `depends-on`. Incompatible filters
are `invalid-query`, so a reused request cannot accidentally exclude all
dependencies and appear to report an empty dependency graph.

### Query And Page Bounds

Every query has a candidate budget, including candidates discarded by filters.
For node selection, a concrete Aspect, Facet, Perspective, system, area, or
repository selector narrows the candidate inventory through indexed membership;
kind-only and unrestricted selections inspect the full node inventory.
Remaining filters still charge rejected candidates. Selection inspects nodes;
connection queries inspect owned descendants and
adjacent records; traversal inspects adjacent records. The default `max_work`
is 10,000, with a ceiling of 50,000. `max_depth` defaults to 3 and accepts 1–8
edges for paths and dependency traversal. `limit` defaults to 50 and accepts
1–200 result records. `content_limit` defaults to 65,536 and accepts
1–1,048,576 captured bytes per content page. Content uses canonical base64;
offset and total size count bytes, including original line endings.
`support_limit` defaults to 200 and accepts 1–2,000 nested connections across
an entire summary page. A summary larger than the remaining support budget
continues on the next page. Its `count` describes the returned chunk,
`support_offset` locates that chunk within the group, and `total_supports`
describes the group found by the bounded computation. Consumers combine chunks
with the same source, target, category, and predicate. These counts do not imply
that a traversal stopped by `max_work` found every connection in the graph.
Source spans resolve against retained bytes, including captured Semantic Area
manifests that have no parsed source-fact document. A supporting role added to
a semantic capture does not expand its Perspective scope. Only captures whose
sole role is `supporting` use the standalone supporting-content allowance.

### Captured Markdown

`markdown` reads the prepared `content_locations` index and retained text. It
requires an explicit Facet or Aspect identity and enforces the same availability
rules as lookup. Other identity kinds return `invalid-selection`; absent identities
return `identity-not-found`, and missing retained text returns `content-unavailable`.
It preserves prose, evidence, links, tables, lists, code and Mermaid source,
nested headings, whitespace, and line endings without rewriting or expanding
links. `content` continues to address declaration bytes; `document` continues to
return syntax facts.

`markdown_limit` defaults to 200,000 Unicode code points and accepts 1–1,000,000.
This separate text bound accommodates complete corpus Facets larger than the
default byte-content page. Each Markdown page contains one record with `identity`,
the selected extent's `location`, unchanged `text`, `offset`, and `total_characters`.
Offsets and total size count Unicode code points within the selected extent.
Each chunk is valid Unicode; a page may separate CR from LF or divide a Markdown
block. Concatenating only the text chunks reproduces the selected source, with no
inserted headings or separators. A partial page has `complete: false` and a
`next_cursor`; the last page has `complete: true` and no cursor. Paging does not
set computational `truncated`. Cursors bind the snapshot, identity, operation,
selection, and all bounds. A changed request or out-of-range continuation returns
`invalid-cursor`; a different or retired snapshot returns `snapshot-mismatch`.

### Ordering And Continuations

Records sort by category after deterministic bounded enumeration. Nodes sort by
identity; connections use cached canonical JSON keys; paths compare sequences
of connection keys, directions, and node identities; derived groups compare
source, target, connection category, and predicate. Sorting paths and groups
does not serialize their nested payloads. `next_cursor` identifies the next
record offset, supporting contribution for summaries, byte offset for content,
or Unicode code-point offset for Markdown.
Document records instead retain authored source order. A link fact may include
`target_identity` for an available, unambiguous explicit `corpus:` destination;
root-relative addresses resolve within the declaring system context. Resolving
that destination asserts no Content Reference or Relationship Claim. Each `document-fact`
record reuses the normalized source-fact contract and identifies its captured
file. `limit` bounds facts per page; `max_work` bounds inspected syntax facts,
including facts omitted from the reading projection. A file without normalized
Markdown returns `content-unavailable`; callers may still request its bytes.
It binds the snapshot and all request fields other than the cursor itself.
Continuations are opaque deterministic bookmarks, not authorization tokens;
every use rechecks the request, scope, and range. A continuation reuses or
replays the same bounded computation, so pagination does not extend a traversal
budget. Cache eviction and reconstruction of Graph Access preserve its meaning.

Record pages expose zero-based `offset`, `returned_count`, and `total_records`.
The offset names the first outer record on the page; the count is the number of
outer records returned. The total covers the requested matching records only
when computation and scope are complete. Earlier pages may report this total
while `complete` remains false because more pages remain. A work or depth
cutoff, unavailable scope, or unresolved identity makes `total_records` null.
An exhausted cursor does not turn that unknown total into a complete count.

For summaries, the offset counts outer groups and authored records, not support
contributions. A group can recur at the same offset while its supports continue;
use its `support_offset` and `total_supports` for progress within that group.
Byte content, Markdown, and focused full-definition results omit the outer
record counters. Their records already expose offsets and totals in bytes or
Unicode code points, which identify the unit actually being paged.

### Completeness And Errors

Every successful `connections` page includes `connection_scope` with its
resolved `focus`, `source_perspective`, `target_perspective`, `direction`,
`categories`, and `predicates`. An unrestricted endpoint is `null`. This metadata
also accompanies empty and incomplete pages, so consumers can identify the
question answered without inferring scope from returned records. Continuation
cursors bind the endpoint selectors along with the other request options.

`has_more` means another page remains. `truncated` means computation stopped at
`max-work` or `max-depth`, reported in `limit_reasons`. An unavailable scope can
make an answer incomplete without computational truncation. `complete` is true
only on the last page when neither condition applies; earlier pages must still
be retained by a consumer assembling the full answer. A selection reports
unavailable Perspectives within its selected repository/system/area scope even
when failed compilation retained no matching nodes. Selecting a concrete Facet
or Aspect restricts that scope to its owning Perspective. An explicit unavailable
identity or scope is rejected instead of appearing as an empty successful query.
An explicitly unavailable endpoint Perspective returns `scope-unavailable` even
when compilation retained no node for it; the error identifies its selector and
identity. A connection whose known membership excludes it from the endpoint
filters does not make the answer incomplete merely because an endpoint is
unavailable. If missing or ambiguous membership prevents that exclusion, Graph
Access reports the uncertainty and keeps `total_records: null`.
When an encountered identity is missing, ambiguous, or has no derivable scope,
its diagnostic makes the result incomplete without setting `truncated`.
Selection also reports retained nodes whose scope cannot be established rather
than silently excluding them. A build without any available Perspective produces
no consumer snapshot. Missing
availability in a query index is still rejected as `scope-unavailable`.

Query validation is fail-fast. `GraphAccessError` uses `invalid-query` for shape
or bound violations, `invalid-selection` for an unknown kind or incompatible
focus, `identity-not-found` for an absent identity, `snapshot-mismatch` for a
different loaded result, `scope-unavailable` for unavailable or ambiguous
identities, `invalid-cursor` for a mismatched or out-of-range continuation,
`invalid-snapshot` for an inconsistent capture or source location, and
`content-unavailable` for a file absent from the capture. The error definition
retains the applicable validation diagnostics. Tooling schema installation
failures remain separate from consumer request errors.

### Registry Definitions

The `registry` operation discovers captured definitions in `(category, id)` order.
`registry_category` filters the inventory; supplying it with `registry_id`
retrieves one definition. The only supported selection axis is `area`, which
matches declared ownership in the captured Semantic Area inputs regardless of
instance participation. Universal definitions have no area and are excluded by
an area filter. Registry results do not establish corpus availability.

The core result preserves the graph-fact `registryRecord` shape, including
authored meanings, constraints, ownership, and locations. Discovery uses the
common record and work bounds and charges every inspected candidate, including
rejected ones. Focused retrieval spends one lookup. A valid filter with no matches
returns an empty result. An unknown definition returns `identity-not-found`;
an unknown area, wrong category, or conflicting area returns `invalid-selection`.
Multiple registrations for the same category and ID return `scope-unavailable`;
the consumer must inspect snapshot diagnostics before selecting an unambiguous
definition. This error also covers definition ambiguity without a Perspective.
Unsupported selection axes and a corpus `identity` return `invalid-query`.

`detail: full` requires both `registry_category` and `registry_id`. It adds
`context` with unchanged captured Markdown, `offset`, and `total_characters`.
`markdown_limit` bounds each page in Unicode code points under the same limits
as `markdown`. The compiler records a defining declaration or section in
`context_location`. A Facet kind whose display label differs from its defining
heading retains the authored heading in `section`. Snapshot qualification checks
the extent against retained Markdown facts and registered source bindings.
A missing defining extent returns `content-unavailable`. Querying never
reparses Markdown, opens a checkout, or
accepts an arbitrary source path for definition context. Continuations bind the
category, ID, detail, area, bounds, and snapshot.

### Lexical Discovery

Search examines available corpus nodes in canonical identity order, charging
one work unit for each candidate from the selected inventory, including those
rejected by remaining filters. Concrete scope selectors narrow that inventory
as described under query bounds; kind-only selection does not.
`search_fields` selects an ordered list of 1–32 unique fields: `title`, `heading`,
`markdown`, or an object such as `{"content_field": "failures"}`. Omission uses
`["title", "heading", "markdown"]`, preserving title-first discovery. Every
search response echoes the effective list, including this default.

A named content field requires `selection.aspect_kind` and a declared top-level
field name from that kind's registry `field_types` inventory (`fields` in MCP).
Its searched extent is the captured body after the field's complete heading
line, including nested
sections and original blank lines. It ends before the next heading at the same
or a lower level, within the owning Aspect. The field's own heading and sibling
fields, including qualifications and evidence, are excluded. An absent optional
field supplies no text. An unknown field is `invalid-selection`; malformed,
empty, duplicate or excessive selectors, a missing Aspect Kind, and selectors on
other operations are `invalid-query`.

The match's `field` is `title`, `heading`, `markdown`, or `content`; `content`
also supplies `content_field`. A `markdown` match searches the prepared Facet or
Aspect reading extent, as returned by `markdown`, `read_facet`, or `read_aspect`.
Matching does not join fields or inspect definitions and unrelated files. Nodes
without prepared Markdown can still match their titles or headings. A Facet and
one of its Aspects may both match because they are distinct addressable results.

Normalize the phrase and each field with Unicode NFC, then case folding, then
collapse each whitespace run to one space and trim surrounding whitespace.
Match the normalized phrase as a literal substring, without regex, stemming,
embeddings, or generated answers. Charge another work unit for each inspected
chunk of at most 4,096 original Unicode code points. Retain enough normalized
overlap to recognize a phrase crossing chunks, without charging already
inspected text again. Exhausting the work budget stops scanning and reports
`max-work`; pagination cannot inspect additional candidates or chunks.

Return at most one match per node, using its first match in field order. Results
remain in canonical identity order. Map the matched normalized characters back
to the original text. The excerpt begins at that match and includes at most
`excerpt_limit` original Unicode code points; it contains no inserted ellipsis
or paraphrase. Set `excerpt_complete` only when the excerpt covers the whole
field. A short bound may show only part of a long matched phrase. Each match
retains the field, canonical node ID, label, source location, and available
Perspective participations satisfying selection. `excerpt_offset` is the
zero-based Unicode code-point position in the original searched extent. For
a content field, offset zero is immediately after the heading's line ending.
Leading blank lines belong to the body. Title and heading offsets address their
captured strings; Markdown offsets address the prepared reading extent. A
no-match result establishes only that this bounded search found no match.

`GraphQuery.text` is required for `search`: 1–512 Unicode code points with at
least one non-whitespace character. `excerpt_limit` defaults to 400 for search
only and accepts 1–2,000 code points. Search rejects `identity`, `detail`, and
nonempty `predicates`; `text`, `excerpt_limit`, and `search_fields` are rejected
on other operations. The ordinary selection, request validation, work bounds,
and cursor rules apply. Search returns `match` records with `identity`, `label`,
`node_kind`, matching available `perspectives`, `location`, `field`, `excerpt`,
`excerpt_offset`, `excerpt_complete`, and `facet_id`, plus `content_field` for a
named field. The location addresses the captured field or prepared reading
extent; it does not claim to locate only the matched substring.
Core records retain that location's span. MCP projects its repository
and path into a `citation` without the span under its
[presentation contract](corpus-mcp-query.md#lexical-discovery).

`total_records` counts matching nodes. Search also returns `total_facets`, the
number of distinct Facets represented by matching Facets or Aspects. Each match's
`facet_id` is its own identity for a Facet, its owning Facet for an Aspect, and
null for other node kinds; those other kinds do not increase `total_facets`.
Count the bounded discovery once across the whole result, independently of page
size. Both totals are null whenever computation or scope is incomplete, including
on the last page. Paging alone does not make a known total unknown. A complete
empty search reports both totals as zero.

A match descriptor retains the node, field, and original offset until page
construction. Paging slices excerpts without scanning for additional matches.
Unfinished Unicode normalization at a work cutoff cannot be finalized as if
the field had ended; a later chunk may change the last combining sequence.
Field selectors bind both the cached computation and its continuation cursor.
A field omitted from search remains available through full lookup and reading.
Boilerplate in qualifications can dominate broad literal searches; narrowing to
a declared field reduces those matches without changing the authored knowledge.
An empty result stopped by a bound remains incomplete. No-match results and
completed enumeration establish no claim about the corpus's semantic coverage.

Existing requests preserve their matching behavior. The expanded result
contracts require the core, MCP producers, published schemas, and clients
using strict response validators to be released together. These software
interface changes do not change Semantic Area definitions or corpus layouts.

## Corpus Lens Exchange

The [lens policy](schemas/lens-policy.schema.yaml),
[request](schemas/lens-query.schema.yaml), and
[result](schemas/lens-result.schema.yaml) govern the reusable lens service consumed
by Design Explorer. A policy binds question identities to registered predicates,
direction, and connection categories. Policy validation is fail-fast, including
unique lens identities. Corpus units and eligible semantic kinds MUST be
discovered from the captured graph and predicate endpoints; they are not policy
inventories. The service MUST use public Graph Access queries and MUST NOT infer
predicate bindings from prose, labels, or content references.

An evaluation preserves the focus, question definition, snapshot identity, supporting
connections, and query coverage. Its state distinguishes matching support,
supported empty selection, absent predicate registrations, incompatible endpoint
kinds, and incomplete evaluation. Matching support MAY coexist with incomplete
coverage. An explicit unavailable focus retains the Graph Access rejection.
Unknown relationships cannot be reported as absent merely because a lens has no
support. Facet aggregation reuses Graph Access's derived supports and preserves
authored whole-Facet claims.

`missing_predicates` MUST report only unregistered policy bindings owned by
Semantic Areas in the snapshot description's `provenance.areas`, or unqualified universal
predicates. Bindings for areas outside that scope MUST NOT produce missing
notices. An incomplete registry query MUST leave the list empty and propagate
its incomplete coverage to the evaluation.

Each `max_work` bounds a constituent graph query; the schema bounds policy size.
Registry capture is bounded to 50,000 candidates. A lens continuation MUST bind
the full request and captured definition in addition to the graph continuation.
Policy changes require a new service; a continuation cannot cross that change.
`invalid-lens-policy`, `invalid-lens-query`, and `unknown-lens` distinguish lens
rejections. Graph Access errors, including `invalid-cursor`, remain applicable.

### Question Interpretation

“How is this realized?” includes the declared implementation mappings,
interface refinements, and subsystem contributions to upstream knowledge.
Each answer retains the extent of that contribution. An architectural responsibility
assignment alone does not answer this question because it assigns a
responsibility without establishing implementation.

“What tests target this?” follows the compact Verification relationship
`verification:targets-for-testing` to tests intended to address the selected
subject in Domain, Architecture, Subsystem Design, or Subsystem Interfaces.
The request identity remains `what-verifies-this`. Test intent establishes
neither actual assertion coverage, execution, nor success. Evidence locates the
test source for a reader's investigation. State Management subjects are
ineligible for this relationship. Other relationship meanings remain accessible
through general connections even when they do not fit a reviewed question.

### Lens Qualification

Tests MUST cover policy rejection, schema conformance, maintained predicates
with real policies, directed support, aggregation, incomplete evaluation, and
continuation isolation. Reconciled-navigation integration uses fictional
Markdown under the maintained area releases and the real compiler and policies
to qualify incoming paths and Facet rollups for Aspect and Facet endpoints.
These fixtures do not replace acceptance against modeled production knowledge.

## Semantic Area Packages

The [Semantic Area authoring kit](authoring/semantic-area/main.md) supplies the
model and profile document structures and a manifest template. The kit records
the results of modeling; modeling methods own discovery, sequencing, and review.
The package and exchange requirements below govern the completed artifacts.

A Semantic Area package contains `manifest.yaml`, `semantic-model.md`,
`representation-profile/main.md`, Facet templates named
`representation-profile/<facet-layout>.template.md`, and one or more
`validation-policy/*.rego` modules. Policy tests use `*_test.rego` in the same
directory. `semantic-area.schema.yaml` validates the manifest. Local member paths are relative
to the area package. With a shared field profile,
`shared_profile.path` names one regular `*.profile.md` file at the area-set
root. Its `fields` list selects the shared declarations for this area,
including Evidence. The manifest groups all selected members under one
Semantic Area semantic version. There is no separate version
for an individual template, model, or policy module.

Semantic Area definitions remain in the product repository. Authors instantiate
their templates as system-specific documents in the Assurance Corpus repository.

The model and profile have fixed paths. The manifest explicitly lists templates,
policy modules, and policy tests. Every file under the profile and policy
directories MUST appear once with the proper role. Paths use `/`, contain no
parent or empty segments, and remain inside the package after symlink resolution.
The validator checks membership and readability independently; an unreadable or
malformed manifest stops those dependent checks. Authors maintain paths and
versions in the manifest.

After a phase's module bindings pass those checks, the validator uses OPA to
compile the bound modules and confirm that each declared entrypoint names a
decision. It discards the temporary compilation output and evaluates no corpus
data. Invalid entrypoints aggregate; a module compilation failure stops dependent
entrypoint checks for that phase. An unavailable OPA executable raises
`PolicyEvaluatorError`. Policy tests separately check the diagnostic values
returned for source and graph inputs, including an empty diagnostic set.

Area identities use `area:<area-name>`. The globally assigned area name qualifies
its kinds, predicates, and diagnostic codes, so an area release and its semantic
namespace cannot be confused with a system-specific Perspective identity.

`dependencies` records consuming-area-to-upstream-area direction and accepted
semantic versions. A range is either an exact `major.minor.patch` version
or the conjunction `>=major.minor.patch <major.minor.patch`. Comparison is by
the three numeric components; the upper bound is exclusive. Prereleases, build
metadata, wildcards, and implicit range expansion are outside this contract.
A bare `accepts: 0.1.0` accepts only `0.1.0`. To accept a reviewed interval,
write it explicitly, for example `accepts: ">=0.1.0 <0.2.0"`. Major zero supplies
no compatibility guarantee, so a lower bound alone never implies acceptance
through the next minor or major release.
Resolution checks range satisfaction, uniqueness, availability, and the area
dependency DAG before compilation. A Perspective mirrors its governing area
release in its version. Its whole
content uses the selected release. The target context fields are defined under
[Context Metadata](corpus-markdown-convention.md#context-metadata).

## Profile Declaration Implementation

Compact Semantic Area profiles use Aspect inventories in the model and
field declarations in comments immediately before template headings. The shared
profile reader combines those captured inputs into one definition. The
[definition syntax](authoring/semantic-area/main.md#declaration-comments)
governs those comments; the [instance grammar](corpus-markdown-convention.md)
governs the populated files interpreted with them.

The model supplies kind identity, meaning, multiplicity, predicates, and closed
values. With a shared field profile, each Aspect combines its local fields with those selected
from the standalone shared profile. A local field may use a name the area has
not selected. Declaring a selected field locally or selecting an unknown field
is an error. The shared Evidence section supplies the empty-evidence
allowance for each Aspect. Both the captured input inventory and diagnostics
retain the shared file's path. Self-contained templates supply their own field declarations.

Together the bound declarations supply field descriptions, types, requiredness,
reference targets, and minimum constraints. Definitions, validation, and graph
registry projection use the captured profile members selected by the loader;
none rereads live template files during a captured compilation. A mismatch or
unusable declaration produces diagnostics and no usable definition for that
area. Independently usable areas remain available for partial diagnostics.

Compact inventories require explicit profile declarations. The loader reports missing fields
without inferring them from populated instances or template sample values.

Compiled Facet records retain their H1 title in `content.title` and `heading`;
Aspect records retain their H2 in `heading`. Profile-governed Aspect fields use
the section records below, including scalar leaves. Graph consumers can display
authored headings and traverse declared children without reconstructing a private
Markdown parser.
Schema validation checks the section envelope; structural decoding enforces
profile membership, child depth, ordering, types, and source ownership.
Policies validate the declared content and ignore presentation metadata when
assessing assertions and support gaps.

The compiled section record contains `_name`, `_heading`, `_level`, `_type`,
and `_location`. A string uses `_text`, a boolean or reference uses `_value`, a
list uses `_items`, and records use `_rows`. An object uses `_text`, its optional
`_items` or `_rows`, and `_sections`, whose keys identify its heading children.
These metadata fields never count as authored knowledge. The source positions
and recorded heading tree preserve display order without requiring consumers
to sort normalized names. An object with an omitted direct collection has no
`_items` or `_rows` member; an explicitly empty collection supplies an empty array.

## Common Values And Selected Inputs

`corpus-common.schema.yaml` defines identities, JSON values, declarations,
file bindings, source locations, dependencies, and `inputs`. Target build and
fact exchanges retain their `schema` and selected `inputs`; software identity
belongs in execution provenance. Schemas remain validation contracts, while
jointly released internal producers and consumers change together. The
independent area-policy boundary is specified under
[Policy Inputs And Validation Results](#policy-inputs-and-validation-results).

The input record contains corpus identities and their committed or local-file
origins, file paths, selected area releases and layouts, manifest paths, and
registry source bindings. A committed repository's `revision` is its full Git
commit object ID: 40 lowercase hexadecimal characters for SHA-1 repositories
or 64 for SHA-256 repositories. This existing snapshot digest avoids an
additional pass to hash individual files. Branches, tags, and abbreviated
commit IDs resolve before entering this record.

Filesystem corpus selections record `{id: repo:corpus, source: local-files}`,
using the selected source repository identity in place of `repo:corpus`.
This is not the stable corpus publication identity. This variant has no
`revision` and requires no Git metadata. The caller keeps selected files
unchanged during capture; downstream stages use that captured set. The loader
does not recheck concurrent edits or promise an atomic filesystem snapshot.
Subsequent edits require another invocation, and local-file reports cannot
establish immutable replay or publication acceptance.

Software resources and independent area sources retain distinct origins.
Software-owned schemas and shared policy libraries use the executing release's
resource root. Development resources use `repo:tooling` with local-file
provenance and must remain unchanged for the process lifetime; prepared schemas
may be reused. Start a new process after editing those resources. Area sources
instead follow [Semantic Area Release Supply](#semantic-area-release-supply).

### Current Source Acquisition

Current payloads include `schema` and `inputs`.
A package-based context identifies the selected modeler package.
`SourceSelection.modeler_root` or CLI `--modeler-root` can supply its directory;
omission resolves `modelers/<id>/` beneath the tooling root. Manifest checks follow
[Semantic Area Release Supply](#semantic-area-release-supply) before area or corpus member capture.

`WorkspaceSelection` opens a supported prepared model and preserves
the selected package and model identities for the process lifetime.

A layout that uses an external area set requires an explicit `SourceSelection.area_root`, supplied to CLI
commands with `--area-root`. It does not acquire a modeler reference from that directory. Design Explorer uses `--modeler-root` for packaged
definitions; its standalone explorer defaults to the installed Compact modeler package
when present, otherwise the explicit area directory. Corpus readers always use the
definitions captured for their selected publication.

Each immediate child directory must contain a manifest. Root files and hidden
directories are ignored, and directory symlinks are rejected. The engine derives
identities and releases from captured manifests, then captures their declared
members. Input area records include `layout_version`, a `manifest` binding, and
`members` bindings; the complete files inventory also retains symlink evidence.
An invalid package does not erase independent captures. Missing dependencies
and Perspective conformance are diagnosed by the engine. Area paths are
relative to `area_root` and never inherit the tooling checkout's Git identity.

Filesystem discovery includes Markdown under selected system roots,
including staged, unstaged, untracked, and ignored files. It excludes `.git`
and does not traverse directory symlinks. File symlinks follow the existing
containment checks. Missing or unreadable inputs produce diagnostics without
widening scope.

### Captured File Bindings

A file capture contains only `repository` and `path`. The same binding identifies
a document source, area manifest, registry source, or file in validation scope.
For committed repositories, the selected revision fixes its bytes; the loader
must not label later worktree edits with that revision. For local files, the
record deliberately supplies no commit or immutable replay identity.
Local bindings support modeling, validation, review, and inspection provenance
while retaining the absence of immutable replay or publication identity. Neither
binding carries a file digest. Schema validation checks the record's shape, not that the commit or path exists. Arrays may be empty only
when that input category is unused; a loader failure may leave them empty and
MUST be reported as incomplete validation.

Relative paths preserve UTF-8 file names, including spaces and non-ASCII
characters. `/` separates nonempty segments. Absolute paths, drive prefixes,
`.` and `..` segments, backslashes, ASCII control characters, and surrogate code
points are rejected. These rules keep paths relative and representable in the
exchange payload without restricting file names to identifier grammar.

Source locations contain a Repository identity, repository-relative file path,
and a span. Lines and columns are one-based; columns count Unicode code points,
not bytes or display cells. Starts are inclusive and ends exclusive. A location
refers to captured text from the selected corpus commit or local corpus or
tooling files, not to the file after a subsequent edit.
Decoded source text preserves line endings. LF, CRLF, and bare CR each end one
line; the position after a line terminator is column one of the next line.
No author supplies line numbers. Implementations reject reversed, out-of-bounds,
or uncaptured spans; JSON Schema checks only their coordinate shapes.

The repository commit identifies source content, never semantic compatibility
or a governing area release. Input inventories MUST be complete for the work
performed. Equal identities in different corpus revisions remain scoped by
their input records.

## Structural Authoring Implementation

The structural authoring checks implement the [Corpus Markdown Convention](corpus-markdown-convention.md)
through captured system metadata, model inventories, and profile field declarations.
The public authoring check returns source facts, normalized declarations, and a
validation report. It checks structural authoring and reference resolution;
graph policies and publication qualification remain separate operations.

`decode_structural_declarations(document, *, context, model)` receives one
captured Facet document, a `SystemContext`, and a `ModelDefinition`. It returns
`LocatedDeclaration` values and ordered diagnostics. Each declaration carries
its normalized value, authored location, heading identity, and a mapping from
content JSON Pointers to source locations. Record-field pointers identify their
authored table cells. Invalid Aspects are omitted; independent Aspects and claim
rows continue to be checked.

The context carries its selected Corpus Layout and the model carries its
selected Semantic Area Layout. Standalone callers supply these definitions
explicitly; the decoder does not locate contract files through its installed
Python module path. Reusable-template decoding also receives an explicit
`corpus_layout` for its representative instance paths.

`read_model_definition` reads kind identities and meanings from records selected
by the model grammar. It accepts a selected layout or an explicit `tooling_root`
for standalone reading. `bind_captured_profile` joins the selected profile and
manifest-bound templates using already captured documents. It performs no
filesystem reads.
Declarations supply child headings, field types, requiredness, column types,
reference targets, value sets, and minimum lengths or collection sizes.
Invalid profile definitions produce no partial model or kind registry.

The decoder preserves H1 and H2 display headings in `heading` and H3–H6 headings
in typed section records. Nested JSON Pointers use `_sections` and `_rows`;
table-cell pointers retain their authored cell locations. Graph schemas bound
section depth and scalar collection members. Projected Aspect Kind records
include `field_types`, so area policies consume the profile's top-level types
without maintaining a separate map.

Predicate definitions retain ordered, nonempty `source_kinds` and `target_kinds`
collections of qualified Facet or Aspect Kind identities, meaning,
outgoing-count rule, scope flags, cycle rule, and row location. These definition
fields differ from the graph registry fields with the same names: registry
`source_kinds` and `target_kinds` contain the node family, `facet` or `aspect`,
and the corresponding refinement fields carry the qualified identities.
Each side permits distinct kinds of one node family, Facet or Aspect.
The model reader checks local alternatives against its inventory and foreign
kinds against selected area definitions. This endpoint check does not establish
that the declaring area lists the foreign area as a dependency; dependency
direction and accepted versions are checked separately. Claim decoding resolves each endpoint once and requires its
kind to belong to the corresponding collection. A claim still has one source
and one target; alternatives do not generate additional claims. Graph policies
consume the same permitted kinds through the registry records.

The two collections are independent: every source alternative may connect to
every target alternative. They do not encode paired restrictions like the
universal registry's `endpoint_pairs`. If an area's meaning permits only some
combinations, its validation policy must enforce that restriction; the lists
alone cannot express it. Use separate predicates when the relationships have
different meanings.

The decoder reads the captured
[context metadata](corpus-markdown-convention.md#context-metadata), derives each
internal node kind from its typed collection name, and places the other fields
in normalized `content`. Additional context types require a schema and decoder
definition before they can be authored.

`SourceSelection.systems` identifies these metadata files by repository and
path. The loader captures them through the same source selection as the Markdown
and records their bindings in `inputs.systems` and `inputs.files`. Source facts carry
their original UTF-8 text in `metadata`, separately from Markdown `documents`.
Selected system roots cannot overlap within a repository. Several roots may
share a namespace and Modeled System across repositories under
[context ownership across selected roots](#context-ownership-across-selected-roots). Metadata input order does
not determine reference availability. An explicit supporting or navigation role
excludes that document from Facet decoding; unassigned files within a selected
system must satisfy the Facet grammar.

`decode_corpus` validates the source-fact envelope, reads the captured models
and context, inventories Facet and Aspect addresses, and invokes the structural
decoder. References can precede their target declarations. A target whose
content fails decoding still produces an unresolved-reference diagnostic.
`corpus:/` paths resolve only within the source repository and system root;
qualified identities can reach other selected systems through declared
Perspective dependencies.

The normalized declaration schema contains context nodes, Facets, Aspects, and
Relationship Claims. Claim declarations retain the same optional interpretive
context as compiled claims. An Aspect has no encoding discriminator. Rationale and
explanation belong to model-defined content. Record rows are values inside that
content and have no independent Aspect identities.

Decode only the [supported field forms](corpus-markdown-convention.md#aspect-content),
including declared object headings through H6. Reject unsupported authored
structures with located diagnostics; do not flatten them into strings or invent
additional encodings.

## Source Facts

`source-facts.schema.yaml` describes documents with their repository and path,
decoded source text, and ordered syntax facts. A fact has a document-local id,
source span, and `heading_path`, the outer-to-inner ids of its enclosing
headings. A heading excludes itself from that path. Each heading also records
`document_level`: true when it is outside lists and blockquotes. This syntax
distinction lets consumers check section boundaries without reparsing the text.
Heading, paragraph, code,
table, list, and link facts preserve the information needed by the convention
without exposing a parser's private AST. Inline links may overlap their
containing paragraph or table span. Table cells and list items retain their
positions and source spans. Code retains its info string and decoded literal
body; ordinary prose is never relabeled as a declaration by semantic judgment.
Heading, paragraph, table-cell, and list-item `text` retains inline Markdown;
link facts separately expose decoded labels and resolved Markdown destinations.
An empty link destination is valid CommonMark and refers to the current
document. Source facts retain it; interpreting navigation does not create a Claim.

The front end emits no facts for an unusable document and sets `complete` to
false. It still emits usable documents and diagnostics through the result
interface. `complete: true` means all selected Markdown and metadata text was
read and parsed where applicable; it does not mean it conforms to the convention
or its area rules.

## Graph Facts

`graph-facts.schema.yaml` describes nodes, first-class Relationship Claims,
structural edges, content references, generated registry records, and `complete`. Node records
carry identity, kind, content, and their declaration location. Aspects also
carry `aspect_kind`, `owner`, and explicit evidence references; Facets carry
`facet_kind` and `owner`. Rationale and explanatory Markdown remain in
profile-declared content fields. Each Facet owns its Aspects directly and belongs
to one Perspective. Its facet file contains that
Facet and all its Aspects; file paths do not supply another level of semantic
containment.

### Typed Content References

A typed content reference is an object containing only `$ref` and the qualified
target identity. It does not create a separate Relationship Claim.
`content_references` projects each explicit typed reference from node content.
Each record retains the source node, target node, a JSON Pointer to the reference
object, and its authored field, list-item, or table-cell location. The tuple
`(source, pointer, target)` identifies the reference within the captured graph;
it is not an authored Claim identity. An empty collection means no typed content
references were compiled. Ordinary Markdown links remain source navigation.
The compiler uses these same records for target resolution, so query consumers
do not repeat content decoding or infer relationships from prose. Records sort
by source, pointer, and target, with canonical JSON breaking partial-input ties.
The shared native `content-references` check compares these records with typed
node content: each source pointer occurs once, resolves to the recorded target,
and names the source node's captured file. Complete graphs project every typed
reference; partial graphs may omit records but cannot invent them. Integrity
and snapshot consistency validation reuse this check. Captured-coordinate
checks also cover reference locations before Graph Access dereferences them.

### Claims, Edges, And Registry Records

Relationship Claims carry an id derived from their Facet and authored key,
a registered predicate, directed endpoints, conditions, optional authored
`context` Markdown, evidence references,
and a row location. Structural edges have `predicate`, `source`, `target`, and
`origin`, the location of the declaration
from which they were derived; their identity is that tuple rather than an
invented authored Claim id. Area dependency edges carry `accepts`; target
Perspective dependency edges carry identities without a version range. Registries
are projections of selected Markdown declarations, with their locations.
Each Facet Kind produces a `facet-kind` record at its inventory row; each Aspect
Kind produces an `aspect-kind` record at its inventory row, including its
top-level `field_types` for graph policies.
`value-set` records carry a `values` array of unique nonempty strings in authored
order. Their identity is area-qualified. The model defines the meaning of each
value and which fields use the set; the registry supplies membership data to
validation without adding another authored vocabulary file. Their location is
the value-set heading. Projection requires one completely parsed Semantic Model;
duplicate identities or values, missing meanings, and malformed sections
produce diagnostics and no registry records for that model. Failed projection
stops checks that require its definitions while other models remain checkable.
The universal declarations in the Architecture Specification govern unqualified
node kinds and structural predicates; area models govern qualified extensions.

### Definition Meaning And Endpoint Constraints

Registry producers preserve authored Facet labels, concerns and boundaries,
Aspect descriptions, and predicate descriptions and outgoing-count rules.
Each Aspect Kind carries its canonical owning `facet_kind` from the captured
Semantic Model. Other definition categories cannot carry this field.
Area-owned definitions carry the declared `area` identity; universal definitions
omit it. Optional labels and constraints remain absent when not declared.
Internal records retain source locations for validation and source retrieval.
Diagnostic graph records may omit explanatory fields during incomplete
preparation. A consumer snapshot instead requires `qualifiedRegistryRecord`:
Facet labels, concerns and boundaries; node-kind and Aspect descriptions; and
either a predicate description or an authored description for every endpoint
pair. Snapshot qualification rejects missing meaning before any consumer query.
Optional labels on other categories, outgoing-count rules, and context extents
remain optional.

An unqualified universal predicate registration carries `endpoint_pairs`, an
array of `{source_kind, target_kind, description, location}` records projected from the
Architecture Specification's edge-registry rows. The registration's `location`
is its first defining row; each pair retains its own row location. For example,
`contains` permits Perspective-to-Facet and Facet-to-Aspect pairs, not every
combination of their source and target kinds. Pairs sort by source kind then
target kind. Universal rules govern their boundary and cycle semantics; the
compiler does not infer those rules from prose or invent Aspect classifications.
Area-qualified predicate registrations permit one node kind per side, either
`facet` or `aspect`. Their `source_kinds` and `target_kinds` hold those node
families, unlike the qualified identities in the Semantic Area definition
payload. They retain their node endpoint lists,
boundary flags, and cycle rule, and do not carry `endpoint_pairs`. Scope values
`same-perspective`, `cross-perspective`, and `cross-repository` map to
`cross_perspective`/`cross_repository` flags of false/false, true/false, and
true/true respectively. Each side
classified as `facet` requires its nonempty `source_facet_kinds` or
`target_facet_kinds` refinement; an `aspect` side requires the corresponding
Aspect-Kind list. A refinement is absent when that node kind is not permitted
on the side. These refinement lists permit every source/target combination;
area policies enforce any narrower pair-specific restriction. The compiler
resolves these registry references even when no claim uses the predicate, and
graph validation checks both node and semantic kinds.

### Shape And Semantic Validation

Schema checks close the exchange envelopes and validate structural types.
The compiler and Integrity Engine check uniqueness, containment, selected area
ownership, reference resolution, field definitions, endpoint kinds, cardinality,
cycles, evidence requirements, and dependency compatibility. Area content
remains a JSON mapping governed by its kind, not a universal list of optional
domain fields in the exchange schema. Schema validity alone cannot establish
those semantic properties. A partial graph contains only usable facts and
MUST NOT qualify its corpus for publication.

## Policy Inputs And Validation Results

### Policy Interface Guaranteed By Layout Support

Area policies are independently supplied members of area releases. Support for
their Semantic Area Layout MUST preserve the facts and operations they consume,
even when jointly released software modules change their internal records.
The layout's YAML grammar classifies Rego files opaquely; it does not interpret
policy bodies or replace the following execution contract.

| Surface | Required policy-facing information or behavior |
| --- | --- |
| Source input | Captured corpus and selected area document text, normalized syntax, source spans, context metadata, input bindings, and explicit completeness. |
| Graph input | Identified nodes, typed content, Relationship Claims, structural edges, located references, registries, dependencies, governing area releases, corpus revisions, and explicit scope and completeness. |
| Provenance | Both layout selections and the captured corpus and area source bindings used to produce the facts; source locations resolve to those captured bytes. |
| Shared helpers | The declared value-set and assertion-collection functions supplied to area modules, with their argument, result, and unavailable-prerequisite behavior. |
| Evaluation | Declared phase and entrypoint, bounded OPA capabilities, and aggregation of independent checks with dependent checks stopped on unusable prerequisites. |
| Results | Stable diagnostic codes and owners, severity, subject and location when known, and coverage distinguishing failure from checks that could not run. |

Source and graph policy inputs MUST follow the metadata and provenance
requirements above. An area policy MUST NOT require the producer's software
release or depend on undocumented internal fields. Software developers preserve
these declared facts and helper meanings for a supported layout, using an
adapter at the evaluation boundary when internal records differ. They qualify
retained area policies against that interface. A change that cannot preserve it
requires a new Semantic Area Layout and migration, not a hidden software pin.

Policies and facts must use the same captured area release and source selection,
with unavailable prerequisites explicit. Rego modules do not acquire ambient
state. The following phase, helper, evaluator, and diagnostic rules govern
their execution.

### Phase Bindings And Shared Libraries

A Rego source policy receives the complete source-fact envelope as `input`;
a graph policy receives the graph-fact envelope. A manifest binds each module
to its phase and fully qualified data entrypoint. An entrypoint produces a set
of diagnostic objects; the engine combines and orders them. A policy binding may
list `prerequisite_codes` for diagnostics that identify unavailable prerequisites
and skipped dependent checks. Those findings leave validation coverage partial
even when the entrypoint executed successfully. Ordinary content errors do not
by themselves make coverage partial. Prerequisite identifiers must occur as
string literals in the captured module closure. Preparation rejects identifiers absent from that closure
or owned by another policy; rule tests verify that each prerequisite emits its
declared code. The shared catalog inventories universal prerequisite codes.
A binding may also declare `requires_checks` for native graph checks. The engine
skips that binding's entrypoint when a required check has unusable prerequisites;
independent bindings still run. Native checks declare their own prerequisite
codes alongside their operations. Evaluation uses
only the declared input and bound modules. The engine restricts OPA capabilities
to exclude network, ambient files, wall clock, randomness, and other undeclared
state. Policy modules do not modify inputs or invent graph facts.

### Captured Shared Libraries

The convention supplies `validation-policy/value-sets.rego` alongside each
area's bound modules. `data.corpus.value_sets.available(id)` reports whether
the input contains one usable definition; `accepts(id, value)` checks membership
without coercion. An area policy reports an unavailable required definition as
a prerequisite failure and stops dependent membership checks. It can still
check independent field shapes. The library is captured with the other policy
inputs and contains no area-specific values. Conditional and relationship rules
remain in area policies. A collection-valued field checks each member and its
own cardinality and duplicate rules.

The shared `validation-policy/manifest.yaml` follows `policy-suite.schema.yaml`.
It declares the libraries supplied to area phases and each universal check's
module, phase, entrypoint, dependency closure, and prerequisite codes. These
assets ship with the software release. Their functions exposed to area policies
follow the layout-support guarantee above. Integrity callers request this suite
before
source loading; all consumed manifests and module files enter `inputs.files`.
The loader retains resolved member bindings, including symlink resolution, so
preparing and evaluating policy bundles never rereads policy files. Each
universal check loads only its declared closure; its failure does not suppress
independent checks. Colocated `_test.rego` files are excluded from production
bundles.

The shared libraries listed by the suite are captured together. The optional
`assertion-collections.rego` helper checks named assertion fields, typed content
references, evidence targets, and model-supplied multiplicity limits. Its callers
supply the field definitions, permitted upstream areas, and Facet limit. This
layout is a choice of the consuming Representation Profiles; other areas can
bind different Rego without adding area-name branches to the shared validator.

The same library offers `knowledge_state_diagnostics` for profiles that retain
explicit knowledge states, investigation entry points, and qualified gaps. Its
callers supply the field definitions, states requiring supported accounts, and
states eligible as relationship endpoints. It aggregates independent support,
account, entry-point, qualification, and endpoint faults. An unavailable profile
prevents these checks; a partial graph still permits checks on captured nodes.
Missing endpoints remain the responsibility of shared integrity validation.
Areas that do not call this helper acquire no additional requirements.

`source_account_diagnostics` serves profiles whose accounts inherit a source
basis. Its callers supply the same field definitions, upstream areas, and Facet
limit. It requires substantive subject fields and evidence on every retained
Aspect; references and declared qualifications are optional. It reports
`account-required`, `support-required`, and content-shape faults independently,
without repeating a missing-support fault for each incident relationship.
Invalid field shapes are diagnosed before testing their substantive content;
reference resolution waits for valid content and a complete graph. Local content
and support checks continue on partial graphs. An unavailable field inventory
defers field-dependent checks; independent Perspective limits still apply. Shared integrity validation still owns missing
endpoints, and the older helper contracts remain available.

An area with an optional subject field uses
`source_account_diagnostics_with_optional_fields` and supplies its optional
field names by Aspect kind. An omitted field is accepted only for its declared
kind. A supplied field still has to match the profile type and contain a
substantive account.

### Coverage And Outcome

`validation-result.schema.yaml` defines scope, completed phases, outcome, and
diagnostics. `scope` names the requested Perspectives and files. `coverage`
is `complete` only when all applicable source, compilation, and graph checks
finished over that scope. A source-only pass or unusable prerequisite has
`coverage: partial` and outcome `incomplete` unless an error makes it `fail`.
`pass` requires complete coverage, all three phases, and no error diagnostics.
`fail` requires an error diagnostic. Warnings do not fail complete validation.
These outcomes report conformance; publication still requires its own review
and authorization.

### Execution Evidence

Integrated validation also supplies `execution` for CLI and repository-CI
consumers. It records `software_release` once for the
execution, obtained from the software distribution metadata as specified under
[Context Metadata And Execution Records](#context-metadata-and-execution-records).
It identifies the compiler, records completed and blocked source and graph
checks, and records each declared
policy binding with its owner, release, entrypoint, defining module, and captured
module closure. Multiple modules can bind the same entrypoint; these records do
not count evaluator invocations. Policy release versions identify either the
owning area release or, for universal policies, the executing software release.
Input manifests and registry
sources remain in `inputs`; these bindings do not make local resource bytes
immutable. An absent `execution` means its producer did not supply these details.

Execution evidence includes candidate node, Claim, structural-edge, and content-reference counts
with projection completeness; `projection: null` means no usable graph envelope
was produced. The report contains no serialized graph. Completed checks may
report errors or unavailable prerequisites, so consumers use `coverage` and
`outcome` to judge conformance. Integrated validation derives the requested
`scope.perspectives` from captured system contexts that satisfy the context
schema, then passes that scope to both evaluation phases. Compilation failure
does not erase those identities. An uncapturable or malformed context cannot
supply its Perspective inventory; consumers also inspect context diagnostics,
`inputs.systems`, and the captured file scope. Policy records sort by phase,
owner, entrypoint, and canonical JSON of the defining source binding. Check
names sort lexically, and module bindings follow captured-file order.

### Diagnostic Contract

A diagnostic contains a stable code, severity, rule owner, message, optional
subject identity, optional location, and optional JSON Pointer for an invalid
payload field. `owner: corpus` codes come from `vocabularies/corpus-diagnostics.yaml`;
an area's codes begin with its area slug followed by `.`. Catalog entries define
conditions and responsible checks. Policies report their owning area's codes
using the same diagnostic shape. Messages explain this occurrence and are not
stable identifiers. Independent checks aggregate; a check stops only when
unusable prerequisites would make its output unsafe or misleading.

The Python shape validator raises `SchemaConfigurationError` for an unreadable,
invalid, or unresolved governing schema. This is a validation prerequisite
failure. An authored payload that exceeds the evaluator's nesting capacity
instead returns `corpus.validation-depth-exceeded`; that result cannot qualify
the payload as conforming. Shape diagnostics identify fields within rejected
alternatives and limit each message to 512 characters.

The catalog maps each diagnostic code to its severity, check, and condition.
Codes are unique mapping keys; YAML and JSON readers MUST reject duplicate
keys before schema validation. The catalog contains only codes emitted by the
implemented validators. New producers add their codes with their rejection tests.

## Reproducibility And Verification

Order repository inputs by identity and captured files by repository then path;
order releases by area and registry inputs by repository then path. Documents
use that file order. Syntax facts use start position, end position, kind, then
id. Graph nodes and Claims sort by id, structural edges by predicate/source/target,
and registry records by category/id. Diagnostics sort by owner, code, subject,
repository, path, start line/column, JSON Pointer, then message; missing values
sort before supplied ones. Canonical JSON of the complete diagnostic breaks
any remaining tie, including differing end positions or severities.
Identical diagnostics are emitted once. Content
array and table row order is preserved. Object key order has no semantic
meaning; byte comparison uses UTF-8 JSON with sorted keys, no insignificant
whitespace, and one final newline.

Target readers reject unsupported source layouts before interpretation.
Internal exchanges are validated against the schemas shipped by the software
release; matching a repeated software-version field is not their compatibility
mechanism. The executing release, selected layouts and area releases, repository
snapshots, and consumed paths determine reproducibility for committed inputs.
Local resources have no immutable replay identity.

The shared [test suite](../../tests/README.md) marks contract checks with
`pytest.mark.contract`. These tests exercise accepted and rejected payloads, compare the example document structures with
the authoring templates, and validate populated manifest templates. Illustrative
area packages and source and graph expectations are test data; corpus authors
need not read them to apply these interfaces. Compiler and engine tests use
these boundaries to compare actual outputs as those components are implemented.
The bounded `project_value_sets` implementation consumes one parsed model
document from the source-fact envelope (`source-facts#/$defs/document`) and
produces registry records or diagnostics. Diagnostic pointers are relative to
that document; locations identify its source file. The caller establishes
parsing completeness. This function does not parse Markdown, construct the rest
of the graph, or establish complete validation.
Its focused contract tests retain bounded heading/table fixtures. Integration
checks also supply the production `corpus_markdown` front end's output to
registry projection and an existing Rego source policy.

The implemented `check` command uses the shared source loader, Markdown
front end, and declaration decoder. It checks universal source structure and
declaration shape, with partial coverage and no completed whole phase: Semantic
Area source policies, compilation, and graph checks are not run by this command.
The [authoring guide](../../docs/authoring-checks.md) describes corpus and area
selection and result handling.

The bounded `validate_facet_files` check consumes graph facts and their source
locations. It checks unique node identities, Perspective and Facet ownership,
identity and kind scopes, one Facet per facet file, and Aspect co-location. It
aggregates independent faults, stops owner-dependent checks for unavailable or
ambiguous owners, and stops all layout checks on an unusable graph envelope.
A successful result covers only those rules; source parsing, kind registration,
and complete corpus validation remain separate responsibilities.

### Integrated Validation Qualification

Integrated API and CLI qualification MUST cover these boundaries:

- Candidate identity: repeated runs use one recorded commit; staged, unstaged,
  and untracked content remain untouched. Advancing a corpus ref does not alter
  a captured run; a new run selects the new commit. Prepared runs use captured
  policy modules independently of their files on disk.
- Filesystem candidates: directories without Git, current additions, edits and
  deletions, captured metadata, and later edits exercise the same real pipeline.
  Matching bytes yield equivalent conformance findings through both input paths.
  Directory failures and invalid system roots cannot silently reduce the scope.
- Integrity and prerequisites: cross-Perspective direction, version, and endpoint
  failures retain source locations. Independent failures aggregate; mixed capture
  metadata, unusable inputs, and failed policy execution prevent a complete pass.
- Maintenance: a bounded edit keeps its area release and validates retained
  consumers. Patch and minor area upgrades exercise two systems, reject mixed
  governing releases, and apply changed policies to every selected Perspective.
- Operator results: canonical JSON, text diagnostics, coverage, policy bindings,
  projection counts, and success, candidate-failure, and setup-failure exit statuses
  remain distinct. Validation never implies review acceptance.
