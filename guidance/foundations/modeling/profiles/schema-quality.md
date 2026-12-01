# Schema Quality

Use this profile with `representation-quality` when a schema is itself being
authored or reviewed as a representation contract. Producing or reviewing an
instance that merely conforms to an existing schema does not select this
profile. Add `semantic-object-schema-quality` when the schema defines a durable
contract for world knowledge.

Apply the repository-wide serialization and validation-integration rules in
`repository-invariants` before the criteria below.

## Schema Role And Boundary

Identify the schema's role before applying more specific criteria:

- a semantic object schema defines a durable contract for a concept or another
  unit of world knowledge; or
- an operational or presentation schema defines data shaped for transport,
  persistence, indexing, backend processing, API exchange, or rendering.

The schema-wide criteria apply to both roles. Operational and presentation
schemas may intentionally denormalize, repeat references, add indexes, or carry
processing and rendering state for their named consumers. Keep those concerns
out of a canonical semantic object contract, or declare the mixed boundary
explicitly when one schema must serve both roles.

Within this profile and its specializations, an instance producer is a human,
agent, workflow, service, or program that creates or edits data intended to
conform to the schema; it is distinct from the schema author. References to a
producer below use this meaning.

## Field And Constraint Purpose

Every field, reference, identifier, and constraint creates producer work and a
consumer expectation. The schema author `SHOULD` be able to name at least one
concrete reason for each:

- it is required to state or validate the declared contract;
- a named consumer, reviewer, renderer, or processing step uses it;
- it provides identity needed for reference, update, or lifecycle management;
  or
- an independently inspected instance would otherwise lose context that the
  contract promises to preserve.

Transport, storage, query, processing, and rendering needs are valid reasons
when the schema is explicitly designed for those roles. Do not present such
fields as inherent properties of a semantic concept when they belong only to an
operational or presentation representation.

## Requiredness And Absence

Required fields `SHOULD` reflect load-bearing contract needs rather than
convenient completeness. Require a field only when it is meaningful and
determinable for every valid instance in the applicable mode or state. When a
state transition changes the minimum useful shape, use conditional constraints
or an artifact-specific validator instead of imposing one state's completeness
on every instance.

Define one omission meaning for each field:

- use an optional collection with a positive minimum size when omission means
  unknown, not supplied, or not applicable and an explicit empty collection
  would add no distinct meaning;
- permit or require an explicit empty collection when a consumer must represent
  or distinguish an observed zero-member result;
- do not use omission for both unknown and observed zero in the same mode; and
- make minimum size, maximum size, uniqueness, and conditional cardinality
  express actual contract boundaries rather than habitual boilerplate.

## Vocabularies, Names, And Descriptions

Apply the canonical-vocabulary ownership rules in `repository-invariants`. When
the schema operationalizes a taxonomy, also apply the semantic distinctions in
`modeling-and-representation`.

1. **Closed enumerations.** A schema `SHOULD NOT` close an open owning
   vocabulary merely for local validation convenience. Encode a closed
   enumeration only when the owning vocabulary contract declares the applicable
   values exhaustive.

2. **Structural discriminators and semantic vocabularies.** Distinguish a
   managed semantic vocabulary from a schema-local structural discriminator.
   Keep a finite value set local to the schema when its sole responsibility is
   to select mutually exclusive schema branches and it has no independent
   semantic definition, owner, lifecycle, or consumer. Use an owned vocabulary
   when the values carry independently consumed domain meaning. A finite `enum`
   or `const` set does not by itself justify a vocabulary artifact.

3. **Scope of definitions and descriptions.** Vocabulary definitions and field
   descriptions `SHOULD` cover the full intended meaning without introducing an
   unsupported threshold, single cause, or future capability. Avoid qualifiers
   that exclude legitimate cases, such as requiring a particular depth of
   review when any review changes the status.

4. **Names in the domain vocabulary.** Use names that are specific within the
   repository's domain vocabulary and avoid overloaded terms whose meaning
   shifts among identity, authorization, evidence, and other contexts.

5. **Field meaning and workflow actions.** Describe what a field means or
   records. Do not attribute system or workflow agency to a passive field. For
   example, a suggestion field records a proposed action. A separately gated
   workflow may later apply it.

## Rigor, References, Examples, And Validation

Choose the rigor level deliberately. Structural shape, required fields, value
vocabulary, lexical pattern, conditional cardinality, and cross-file
relationship checks are different kinds of rigor.

1. **Lexical patterns and size boundaries.** Use regular expressions for stable
   lexical shapes such as identifiers, slugs, dates, prefixes, or version
   strings. Do not use regexes to hide semantic rules that belong in enums,
   structured fields, cross-file validators, or review workflows. When a value
   has both a lexical shape and a meaningful size boundary, define both.

2. **Review and test coverage of constraints.** Make non-obvious rigor
   reviewable. State the semantic invariant behind conditional branches,
   compound alternatives, and cross-field exclusions in the schema description
   or adjacent contract. Cover important accepted and rejected cases with
   focused tests.

3. **Repeated constraints.** Reuse the same local definition or shared schema
   for repeated constraints so equivalent fields do not drift within a schema
   family.

4. **Re-encoded schema rules and runtime integrity checks.** When a loader,
   validator, generator, or runtime registry re-encodes a schema-owned finite
   set, discriminated branch map, identity tuple, or cardinality table, derive
   it from the schema where practical or test exact parity with the canonical
   owner. Runtime integrity checks must use the complete declared identity and
   reference address. Include valid same-spelling identities from distinct
   namespaces and every affected valid union branch in focused tests when the
   contract permits them.

5. **Direction of table-style and record references.** Table-style and record
   references `SHOULD` point from the dependent record to the referenced record
   unless the artifact contract defines another canonical direction. Derive
   reverse traversal unless a named consumer requires a durable back-reference.

6. **Schema reference resolution.** JSON Schema `$ref` values MUST be valid URI
   references resolved against the active schema base URI. A schema's `$id` may
   establish or change that base. Follow the owning schema family's documented
   identifier and resolution convention. A human-readable repository path
   MUST NOT be assumed to be a valid `$ref`.

7. **Example size and composition.** When schemas carry examples, prefer the
   smallest valid standalone examples that make the object shape
   understandable. A schema family's examples do not need to compose into a
   complete scenario unless the workflow is testing composition.

8. **Validation of embedded examples.** Every embedded example MUST validate
   against its schema so examples cannot drift from requiredness, cardinality,
   or conditional rules.

9. **Example placement and composition tests in split schemas.** For one
   logical contract split across a root and component schemas, place each
   example at the narrowest physical schema that owns the illustrated fields.
   The root MUST NOT copy complete component examples merely to present a
   composite object. If significant root-only fields need illustration, attach
   their example to a property or subschema boundary against which that
   root-only projection is valid. Verify full composition mechanically in
   focused tests instead of keeping a second durable copy of component example
   data in the root.

Pair deterministic schema checks with semantic review when the schema cannot
prove that a claim is true, appropriately scoped, or useful to its consumer.
Schema validity does not establish representation quality. A valid instance can
still be vague, hard to review, unsupported, or poorly matched to its consumer.
