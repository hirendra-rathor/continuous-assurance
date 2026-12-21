# Corpus Compiler Requirements

The [compiler responsibilities](../../../../product/design/architecture-specification.md#corpus-compiler)
and [C1–C8 criteria](corpus-compilation-criteria.md#projection-completeness)
apply to every projection, including standalone compilation.

## Capture And Preparation

1. **Input binding.** The compiler MUST use read-only loader and front-end
   outputs from the [same capture](../../../../contracts/continuous-assurance/corpus-interfaces.md#captured-snapshot-exchange)
   and check bindings, Markdown text and context bytes. It cannot authenticate
   fabricated syntax facts without repeating the parse.
2. **Registry inputs.** Compilation selection MUST capture the universal node
   and edge tables and preserve their architecture specification path and
   headings because the registry reader uses both.
3. **Shared preparation.** Under the [build coordination rules](../../../../contracts/continuous-assurance/corpus-interfaces.md#build-coordination),
   independent compiler and policy checks MUST reuse decoded declarations,
   governing definitions and compilation. The compiler MUST use the shared
   schema validator. When constructing the graph from front-end output, the
   compiler MUST NOT acquire repositories, reread corpus or model files or
   parse Markdown.
4. **Failure attribution.** A schema-valid context identifies Perspectives and
   declaration locations even when layout, members or semantic prerequisites
   fail. The compiler MUST locate files using the selected
   layout when available.

## Projection Behavior

### Declarations And Content

1. **Layout.** The compiler MUST project system metadata as context nodes. The
   Corpus Layout governs Facet paths and the Semantic Area Layout governs
   titles, Aspects, fields and relationship rows. The compiler MUST reuse the
   configured front-end parser with invocation-local state. Supporting documents
   retain their capture roles. Code examples and navigation links
   declare no entities.
2. **Authored meaning.** The compiler MUST follow the
   [instance field grammar](../../../../contracts/continuous-assurance/corpus-markdown-convention.md#aspect-content)
   and preserve decoded types and explicit evidence. Each Facet permits at most
   one Aspect of each kind. Record rows retain their order within the Aspect
   without independent identities. Each Relationships row yields one Claim.
   Typed `$ref` values remain content references.

### Structural Edges And Registries

The compiler derives the modeled system and its source from the repository binding.
It connects each Perspective to that system and its declared Semantic Area.
Other structural edges come from explicit owners, Perspective and manifest
dependencies, and Aspect evidence.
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

Registry preparation MUST join [captured profile declarations](../../../../contracts/continuous-assurance/authoring/semantic-area/main.md)
to the selected model's Facet, Aspect, predicate and value definitions,
including top-level field types. It MUST use the shared structural
model-definition reader and `project_value_sets` to keep one interpretation of
those declarations. Semantic Area nodes take their identities from manifests and
their titles from the bound models. The common definition resolver also
qualifies explanatory sections and declared dependency authorization before
publishing a usable model. Only document-level headings can supply model titles
and designated registry sections. Quoted and list-local examples retain
their source facts.

### Identity And Reference Resolution

Node and Claim identities share the authored identity namespace. A collision,
including identical repeated content, makes compilation incomplete. Inventory
the selected model’s declarations before resolving identities;
diagnose every occurrence and exclude every candidate of a repeated identity.
Keep independently usable decoded records in the diagnostic projection, but
never choose a declaration to resolve the ambiguity. References resolve after
every selected document has been decoded, allowing forward references and cross-file targets.
Moving the selected system root preserves identities when its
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

1. **Diagnostic attribution.** `CompilationResult` MUST retain source facts,
   ordered diagnostics, Perspective coverage and the prepared scope index even
   when the graph is unavailable. Compilation, requested scope and availability
   share the index. The compiler MUST partition each diagnostic collection once
   by identifier prefix and file-local interval trees, merging selected owners
   in original order. Invalid declarations remain available
   for attribution only.
2. **Affected scopes.** The enclosing Perspective directory determines
   attribution for malformed members. Shared metadata failures affect all
   Perspectives unless a span identifies one declaration. Undecodable context
   supplies no trusted inventory. Diagnostics for colliding Perspectives MUST
   use the union of requested dependencies and governing areas. Missing graph
   declarations prevent availability.
3. **Absent and partial graphs.** The compiler MUST return `graph_facts=None`
   for an unusable source boundary, mixed capture or unusable graph envelope. On
   other failures it MUST retain independently decoded records in a
   schema-conforming graph with `complete: false`.
4. **Independent errors.** The compiler MUST reject an unusable model as a unit
   and stop only registration checks governed by that model and category.
   Independent references and other models remain subject to checks. The
   universal registry governs node kinds and unqualified predicates. Each area
   governs its qualified predicates. Diagnostics MUST include catalog codes,
   subjects, locations and JSON Pointers.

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

A broken governing schema MUST raise `SchemaConfigurationError`. The
[compilation, validation and publication decisions](corpus-compilation-criteria.md)
MUST remain separate, including the limits of local-file provenance.

### Required Verification

1. **Pipeline coverage.** Tests MUST use disposable Git repositories, copied
   local areas and real schema, Facet and Rego consumers. They MUST compare
   actual output with independent expectations for facts, locations, failures,
   retained siblings, ordering, moves, capture stability and new areas.
2. **Decoding and policy.** A prohibited typed reference fails decoding. An
   invalid lifecycle transition can still yield a complete graph. The
   [verification diagram](verification.mmd) locates these checks.

A missing extraction rule belongs in the shared convention; a local
implementation cannot settle it by guessing from an area model's prose.
