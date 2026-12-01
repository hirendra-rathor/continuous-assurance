# Corpus Compiler Requirements

The compiler projects declared corpus knowledge into deterministic graph facts
for inspection and integrity evaluation. The [Architecture Specification](../../../../product/design/architecture-specification.md#corpus-compiler)
assigns this responsibility; the [Markdown convention](../../../../contracts/continuous-assurance/corpus-markdown-convention.md)
defines instance structure. The [definition guide](../../../../contracts/continuous-assurance/authoring/semantic-area/main.md)
defines reusable model and profile syntax, and the
[exchange contract](../../../../contracts/continuous-assurance/corpus-interfaces.md)
defines their serialized projections. Apply the shared [C1–C8 criteria](corpus-compilation-criteria.md#projection-completeness)
when deciding whether the projection is complete.

## Capture And Preparation

The compiler consumes the loader's captured bytes and the front end's parsed
facts through the [captured snapshot exchange](../../../../contracts/continuous-assurance/corpus-interfaces.md#captured-snapshot-exchange).
`compilation_selection(selection)` MUST include the universal node and edge
registry tables in the product Architecture Specification. Its existing file
path and table headings are inputs to the registry reader, not merely navigation.

`prepare_corpus(loaded, source_facts, *, tooling_root, diagnostics=())` binds
those upstream values into one build-local `PreparedCorpus`. It checks capture
agreement, inventories selected context roots, decodes declarations, and retains
resolved governing definitions. The context inventory retains each schema-valid
root, including roots without Perspective declarations and roots whose layout,
source members, or semantic prerequisites fail. Their namespaces and authored
declaration spans remain available for scope attribution even when their
declarations cannot enter the graph; a selected layout supplies path ownership
when it is usable.
`compile_sources(prepared, *, tooling_root)` and `evaluate_source(prepared, ...)`
reuse that preparation while preserving independent compiler and policy checks.
The standalone `compile_sources(loaded, source_facts, ...)` entry point prepares
its supplied inputs through the same path. It reads governing schemas through the shared validator
but does not acquire repositories, reread corpus or model files, or reproduce
Markdown syntax. Callers pass objects produced by the loader and front end and
treat those objects as read-only throughout the run. The compiler checks matching
input bindings, captured Markdown text, and context metadata bytes. It cannot certify
independently fabricated syntax facts without repeating the front end.

Graph preparation (`prepare_graph` and `prepare_loaded_graph`) and full authoring
validation share this compiler through the
[build coordination interfaces](../../../../contracts/continuous-assurance/corpus-interfaces.md#build-coordination).
The preparation result retains both declarations and compilation so authoring
validation can evaluate the captured facts without another parse or compile.
Graph preparation requires no OPA executable; semantic policy evaluation and
snapshot qualification remain separate operations.

## Projection Behavior

### Declarations And Content

Selected system metadata produces context nodes. The Corpus Layout classifies
Facet paths; the selected Semantic Area Layout identifies titles, Aspects, fields
and relationship rows. Semantic interpretation turns those structural records
into located instance declarations.
Each Facet has at most one Aspect of each kind. Tables in record fields produce
ordered objects within that Aspect; their rows have no independent identities.
The reserved Relationships table produces one Claim per row. Typed `$ref`
objects remain content references and produce no additional Claims.

The shared decoder interprets selected field declarations under the
[instance field grammar](../../../../contracts/continuous-assurance/corpus-markdown-convention.md#aspect-content).
Materialization preserves the decoded typed content and explicit evidence
without reinterpreting Markdown or changing field types.
The front end reuses its configured parser, with parse state confined to each
invocation. Supporting documents outside the model retain explicit capture roles;
code examples and ordinary navigation do not declare entities.

### Structural Edges And Registries

Build structural edges only from explicit owners, modeled-system repositories,
Perspective system/area/dependencies, manifest dependencies, and Aspect evidence.
Preserve Semantic Area dependency `accepts` values and consuming-to-upstream
direction. Perspective dependencies contain target identities only; their
versions equal the selected governing area releases.
One structural-edge builder validates both manifest and node fields, rejects
repeated predicate/source/target triples, and retains independently usable
edges. Manifest dependency diagnostics and references retain manifest-relative
pointers. Schema validators are acquired once per builder or registry identity
definition, then reused while processing the captured inputs. Missing
or malformed declared references cannot establish completeness. Missing required fields or invalid structural encodings make declaration
decoding incomplete. Semantic policies still check domain rules beyond decoding.

Universal predicates retain paired endpoint kinds and each defining row, as
specified by the graph schema. Area-qualified predicates retain their declared
Facet or Aspect endpoint kinds, scope flags, and cycle rules. A Relationships
section may contain the predicate table, the content-reference table, both, or neither.
Prose explains field semantics and cardinality; the compiler does not translate
it into executable policy. Additional Facet and Aspect Kinds need only conforming
area definitions and instance declarations. An arbitrary additional registry
document, or an extension without a shared declaration convention, cannot supply
invented registrations.

Registry preparation MUST join captured profile declarations to the selected
model's Facet, Aspect, predicate, and value definitions, including top-level
field types. Reuse the shared structural model-definition reader and
`project_value_sets`; do not create a second interpretation of those declarations.
Semantic Area nodes take their identities from manifests and their titles from
the bound models. The common definition resolver also qualifies explanatory
sections and declared dependency authorization before publishing a usable model.
Use document-level headings for model titles and designated registry sections;
quoted and list-local examples retain their source facts without supplying
another governing title or section.

### Identity And Reference Resolution

Node and Claim identities share the authored identity namespace. A collision,
including identical repeated content, makes compilation incomplete. Inventory
context declarations across all selected roots before resolving identities;
diagnose every occurrence and exclude every candidate of a repeated identity.
Keep independently usable decoded records in the diagnostic projection, but
never choose a declaration to resolve the ambiguity. References resolve after
every selected document has been decoded, allowing forward, cross-file, and
cross-repository targets.
Moving the selected system root preserves identities when its namespace and
relative Facet paths remain the same. Changing a Facet path or normalized
Aspect-kind heading changes its derived identity.

### Nested Content And Source Locations

Current profiles produce bounded section records through H6. Only declared
object headings own child sections; table cells and list items remain strings,
booleans, or typed references. Materialization retains display headings and
locations alongside normalized names. Nested row pointers identify authored
cells, and graph policies consume the profile's projected `field_types` map.
The compiler projects typed content references once, retaining their source,
target, content pointer, and field or member location. Target resolution uses
that collection and the graph exposes it to query consumers. Navigation links
remain in source facts and are never assigned a semantic predicate.

## Failures, Observability, And Verification

### Diagnostic Projections

`CompilationResult` contains `source_facts`, `graph_facts`, ordered `diagnostics`,
and Perspective compilation coverage. It also retains the `ScopeIndex` built
from the prepared context inventory, including when the projection is
unavailable. The index uses identifier prefixes and file-local interval trees
to attribute subjects and source spans. Compilation and availability partition
each diagnostic collection once, then merge selected owners in original diagnostic order. Invalid
declarations remain in the index for attribution without becoming graph nodes.
The shared builder reuses this index for its requested scope and availability evidence;
it does not decode the same context into independent scope indexes.
Each root's layout attributes a path through its deepest recognized prefix.
A Perspective directory therefore identifies the owner of its malformed
members and directory findings, whether or not that root declares the
Perspective itself. Findings without a recognized Perspective prefix affect
every declared Perspective in the root's namespace. A schema-valid root retains
this namespace attribution when layout selection fails, so an unsupported
layout cannot hide missing contributions to a shared Perspective. Roots that
fail decoding or the context schema supply no trusted namespace or declaration
inventory. Their selected repository bindings still identify potential
contributors when a Modeled System in another schema-valid context lists that
repository. Attribute those root failures to the Perspectives selecting that
system, using the union of repository membership from repeated declarations;
never read ownership from the rejected context.

Repository membership does not distinguish roots within one repository. When a
selected context fails decoding or schema validation, Perspectives of every
declared system listing that repository remain unavailable, even if their own
roots are otherwise independent. Separate directories do not establish namespace
ownership; those scopes cannot be qualified independently until the failed
context can be decoded and passes its schema. Rejected roots in repositories
absent from a system's membership remain isolated from its scopes. Shared
registry and otherwise unattributable resource findings retain their existing
shared ownership. Colliding Perspective declarations
retain the union of their requested dependencies and governing areas for scope
diagnostics; absent graph declarations prevent availability.
An unusable source boundary, mixed input capture, or unusable
graph envelope yields `graph_facts=None`. Other failed projection conditions
yield a schema-conforming graph with `complete: false`, retaining independently
decoded records for diagnosis. Registry projection rejects an unusable model as
a unit and stops registration checks governed by that model and category; other
selected models and independent reference checks continue. Node-kind checks use
the universal registry. Predicate checks use the universal registry for
unqualified predicates and the governing area for qualified predicates. Stable
codes, subjects, locations, and JSON Pointers identify failures through the
shared diagnostic catalog.
Capture mismatches name each offending Markdown document, context file, or
envelope field. Compilation
uses `corpus.declaration-duplicate` while preparing repeated context and Facet
declarations and `corpus.node-declaration-duplicate` for collisions reaching
graph resolution; the existing
`corpus.node-identity-duplicate` remains a graph-policy diagnostic. References to
a Claim explain that a node is required.

### Completion And Determinism

Set `complete: true` only when the projection meets all C1–C8 conditions.
Semantic-policy diagnostics can coexist with a complete graph. Follow the
[exchange ordering rules](../../../../contracts/continuous-assurance/corpus-interfaces.md#reproducibility-and-verification)
for complete and partial projections. The compiler leaves caller-owned inputs
unchanged and returns independent graph values.

A broken governing schema raises `SchemaConfigurationError`; it is a tooling
prerequisite failure. No compiler outcome establishes a validation pass. The
Integrity Engine owns semantic policy checks and complete validation coverage;
publication additionally requires its separate acceptance and provenance rules.
Local tooling and filesystem corpus bytes retain `source: local-files` provenance and cannot establish
immutable production replay through a version label alone.

### Required Verification

Compiler integration tests exercise the real pipeline over disposable Git
repositories and copied local area packages. The tests assert independently
specified graph facts and locations, rejection diagnostics, retained siblings,
canonical determinism, file moves, captured-byte stability, and additional
areas. Existing schema, Facet, and Rego consumers receive actual compiler output.
A complete graph with an invalid lifecycle transition verifies the separation
from semantic validity; a prohibited typed reference is rejected during decoding. The [verification diagram](verification.mmd)
relates those cases to the component boundaries.

A missing extraction rule belongs in the shared convention; a local
implementation cannot settle it by guessing from an area model's prose.
