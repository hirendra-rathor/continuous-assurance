# Semantic Object Schema Quality

Use this specialized profile with `representation-quality`, `schema-quality`,
and `modeling-and-representation` when a schema represents a durable semantic
unit. The semantic model or governing task supplies the meanings that the
schema represents.

## Semantic Authority And Discovery

Check the unit's boundaries, attributes, relationships, lifecycle differences,
evidence needs, and cross-object constraints against the accepted semantic
basis before fixing the contract shape. An incomplete model identifies a
modeling question; it does not authorize the schema author to add a semantic
unit or change its meaning. Return the gap to the owning modeling work and
follow its acceptance rules before treating revised meanings as accepted
contract semantics.

During authorized exploration, candidate schemas may help exercise emerging
meanings alongside populated examples. Follow
[Semantic Discovery And Area Boundaries](../modeling-and-representation.md#semantic-discovery-and-area-boundaries)
without requiring a complete semantic-model document first. Keep proposed
meanings distinct from accepted definitions and keep persistence, service,
agent-execution, and presentation architecture outside this semantic work.

## Internal Representation Fit

Choosing a schema for the outer contract does not choose the representation of
every concept inside it. Apply representation fit where the governing contract
leaves a nested representation open. Prefer named facets, nested objects,
bounded prose, or another simpler shape when consumers do not need graph
traversal. Do not reproduce a second node-and-edge model inside a schema merely
because relationships exist, especially when another artifact owns the
graph-shaped behavior.

## Producer-Facing Structural Grammar

When many typed records or relationships repeat the same identity, reference,
or qualifier mechanics, minimize the distinct structural forms a producer must
learn independently of the number of semantic types. Prefer reusable envelopes,
tagged reference shapes, closed discriminated branches, and stable
non-semantic navigation groupings when they preserve exact validation while
reducing authoring forms.

Do not obtain uniform syntax by erasing semantic predicates, direction,
symmetry, endpoint roles, cardinality, qualifier rules, or unresolved-position
semantics. An untyped collection, open attributes bag, or generic
source/target pair is not simpler when producers or validators must reconstruct
those distinctions from prose. Apply this factoring only where the governing
representation decision leaves the physical grammar open.

## Lifecycle-Dependent Shape

When a lifecycle transition changes the minimum meaningful semantic shape,
encode that difference instead of imposing active-state completeness on
proposed, deprecated, partial, or otherwise valid states. Preserve the
distinction between a universally available observation or problem statement
and optional explanation, classification, evidence need, or suggested action.

## Identity And References

Apply the independent-identity and canonical-reference-direction rules in
`modeling-and-representation`. Do not add identifiers, anchors,
relationship-level qualifiers, or reference tables merely to make every nested
value theoretically queryable. Excess identity increases cross-reference
validation and authoring cost without necessarily improving the knowledge
model.

A durable bidirectional semantic reference requires an explicit consistency
invariant and deterministic validation. Avoid bidirectional references when
they duplicate context already established by the containing artifact or when a
reverse view can be derived for query or navigation.

A relationship may omit an endpoint supplied by its containing root only when
the logical object permits exactly one such root and the relationship branch
fixes that root's exact endpoint role. The relationship remains explicitly
authored, validation must recover the omitted endpoint deterministically, and
every ambiguous or independently variable endpoint remains explicit.
Containment does not otherwise create or prove a semantic relationship.
