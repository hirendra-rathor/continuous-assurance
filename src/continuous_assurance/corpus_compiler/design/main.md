# Corpus Compiler Requirements

Apply the [compiler responsibilities](../../../../product/design/architecture-specification.md#corpus-compiler)
and [C1–C8 criteria](corpus-compilation-criteria.md#projection-completeness)
to every projection, including standalone compilation.

## Capture And Preparation

1. **Bind inputs.** Use read-only loader and front-end outputs from the
   [same capture](../../../../contracts/continuous-assurance/corpus-interfaces.md#captured-snapshot-exchange).
   Check bindings, Markdown text and context bytes. The compiler cannot
   authenticate fabricated syntax facts without repeating the parse.
2. **Include the registries.** Compilation selection MUST capture the universal
   node and edge tables. Preserve their architecture specification path and
   headings because the registry reader uses both.
3. **Prepare once.** Follow the [build coordination rules](../../../../contracts/continuous-assurance/corpus-interfaces.md#build-coordination).
   Reuse decoded declarations, governing definitions and compilation across
   independent compiler and policy checks. Use the shared schema validator.
   Never acquire repositories, reread corpus or model files or parse Markdown here.
4. **Preserve attribution.** A schema-valid context identifies Perspectives
   and declaration locations even when layout, members or semantic prerequisites
   fail. Use the selected layout to locate files when available.

## Projection Behavior

### Declarations And Content

1. **Respect the layout.** Project system metadata as context nodes. Use
   the Corpus Layout for Facet paths and the Semantic Area Layout for titles,
   Aspects, fields and relationship rows. Reuse the configured front-end parser
   with invocation-local state. Supporting documents retain their capture roles.
   Code examples and navigation links declare no entities.
2. **Preserve authored meaning.** Follow the [instance field grammar](../../../../contracts/continuous-assurance/corpus-markdown-convention.md#aspect-content).
   Preserve decoded types and explicit evidence. Allow at most one Aspect
   of each kind per Facet. Keep record rows ordered within their Aspect,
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
including top-level field types. Reuse the shared structural model-definition
reader and `project_value_sets` to keep one interpretation of those declarations.
Semantic Area nodes take their identities from manifests and their titles from
the bound models. The common definition resolver also qualifies explanatory
sections and declared dependency authorization before publishing a usable model.
Use document-level headings for model titles and designated registry sections;
quoted and list-local examples retain their source facts without supplying
another governing title or section.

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

1. **Attribute failures once.** Retain source facts, ordered diagnostics,
   Perspective coverage and the prepared scope index in `CompilationResult`
   even when the graph is unavailable. Share the index across compilation,
   requested scope and availability. Partition each diagnostic collection
   once by identifier prefix and file-local interval trees, merging selected
   owners in original order. Keep invalid declarations for attribution only.
2. **Preserve affected scopes.** Attribute malformed members by enclosing
   Perspective directory. Apply shared metadata failures to all Perspectives
   unless a span identifies one declaration. Undecodable context supplies no
   trusted inventory. For colliding Perspectives, use the union of requested
   dependencies and governing areas for diagnostics. Missing graph declarations
   prevent availability.
3. **Distinguish absent and partial graphs.** Return `graph_facts=None` for
   an unusable source boundary, mixed capture or unusable graph envelope.
   Otherwise retain independently decoded records in a schema-conforming
   graph with `complete: false` on failure.
4. **Limit cascading errors.** Reject an unusable model as a unit. Stop only
   registration checks governed by that model and category. Continue independent
   references and other models. Check node kinds and unqualified predicates
   against the universal registry and qualified predicates against their area.
   Report catalog codes, subjects, locations and JSON Pointers.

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

Raise `SchemaConfigurationError` for a broken governing schema. Keep
[compilation, validation and publication decisions](corpus-compilation-criteria.md)
separate, including the limits of local-file provenance.

### Required Verification

1. **Exercise the full pipeline.** Use disposable Git repositories, copied
   local areas and real schema, Facet and Rego consumers. Compare actual output
   with independent expectations for facts, locations, failures, retained
   siblings, ordering, moves, capture stability and new areas.
2. **Separate decoding from policy.** A prohibited typed reference fails
   decoding. An invalid lifecycle transition can still yield a complete
   graph. The [verification diagram](verification.mmd) locates these checks.

A missing extraction rule belongs in the shared convention; a local
implementation cannot settle it by guessing from an area model's prose.
