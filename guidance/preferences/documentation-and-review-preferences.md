# Documentation And Review Preferences

Apply this category only when selected by
[Engineering Preference Routing](preference-routing.md). The router owns its
scope, precedence, and exclusions.

## Behavioral Explanation

### Preserve Modeled Identities In Prose

When an explanation names actors, systems, subsystems, stores, zones,
boundaries, or failure domains, make each grammatical subject correspond to an
actual modeled unit. Do not manufacture a new identity by stacking qualifiers
or names taken from distinct units into one compact noun phrase. When units
have different authority, lifecycle, or responsibility, name them separately
and state their relationship in a separate clause or sentence. Use a compound
name only when the governing vocabulary defines that compound as one real
unit.

### Match Nouns And Predicates To Semantic Kinds

Choose a canonical noun that says what the modeled unit is: for example, a
participant, resource, operation, event, observation, or outcome. Then use
predicates that make a natural and type-correct claim about that kind. A
participant may invoke an operation, mutate or observe a resource, emit an
observation, or cause an outcome; it does not mutate an outcome or make a
boundary perform the operation. Treat an incompatible noun and predicate as a
semantic-kind mismatch in the model, not merely awkward prose. When a sentence
requires an unusual reading of an ordinary noun to make its predicate fit,
rename the unit or separate the resource, operation, and outcome instead of
explaining away the mismatch.

### Map Implementation Behavior To Concrete Artifacts

For implementation-focused explanations, connect modules and files to their
roles in the flow, the contracts and state they read, the validations they
invoke, and the outputs or mutations they own. A reviewer should be able to
trace the design into the repository without guessing where behavior lives.
When introducing a credential or runtime state object, explain its purpose and
owner, including the authority it grants or the state it groups.

### Match Explanatory Detail To The Review Decision

Include implementation topology, fields, and vocabulary only when they can
change the decision the artifact supports. When the active review concerns
top-level actors, types, or relationships, keep lower-level detail in its owning
contract or focused view rather than repeating it in the overview.

- Keep a component's requirements in its owning design and reference that design
  from consumers.
- Describe reusable capabilities by their intended responsibilities. Use the
  motivating use case to illustrate the capability without limiting its purpose.
- Follow [Product Documentation](../product-documentation.md#separate-navigation-development-instructions-and-operation)
  for README scope and the placement of development instructions and operating
  procedures. Keep exploration procedures and trial evaluation criteria in
  their owning exploration; production documentation may link to relevant
  evidence without adopting its workflow.

### Encode Mechanically Decidable Distinctions In Structure

When a Markdown artifact is intended for deterministic extraction or
cross-reference checking, encode each mechanically decidable distinction in
stable headings, field names, or columns. Prefer one semantic row kind per
table. When several kinds must remain together because the Human reviews them
as one comparison, include a closed `Kind` column and define its allowed values
in the governing artifact contract.

Represent directed relationships with explicit source and target fields or
with direction-specific sections whose headings are part of the contract. Do
not require a parser to infer direction, ownership, or classification from a
free-form `Role` cell, an edge label embedded in prose, or the grammatical
subject of a description. Use prose to explain purpose, rationale, and limits
after the structured fields have made the mechanically decidable facts
unambiguous.

## Visual Review Surfaces

### Use Diagrams As Progressive Review Surfaces

When sequence, state, ownership, or object relationships are materially harder
to review in prose, develop focused diagrams before expanding every step into
text. Keep one-off explanations in the conversation and persist standalone
sources only for a reusable engineering explanation or a downstream visual
consumer. Let distinct review questions determine the durable diagram set, and
use a compact overview to connect focused views when several are needed.

### Produce Review Diagrams With Substantial Code

When code introduces or materially changes module responsibilities,
cross-component flows, authority boundaries, state transitions, or failure and
recovery in ways that are not readily reviewable from the diff, create or update
focused standalone Mermaid diagrams and their human-facing index as part of the
implementation. Produce them proactively when they add a durable review surface,
not for a routine local change that prose or code already makes clear.

### Keep Diagram Indexes Focused On Review Navigation

For a durable set of multiple diagrams, limit each index entry to its link and a
terse purpose rather than restating behavior already visible in the diagram.
Use a compact table with columns for the review lens, why that lens matters, and
the subset and order of diagrams to inspect together for that use case. Keep the
index in Markdown unless a concrete automation consumer requires a
machine-readable catalog.

## Durable Review Artifacts

### Present Negative Coverage By Hazard Class

When documentation or a review surface presents negative coverage for a
validator or protocol, group cases by hazard class so omissions are inspectable.
Describe each case by the distinct risk it establishes rather than only by the
syntactic branch it traverses.

### Avoid Redundant Descriptive Naming

For short-lived branches or operational objects whose authoritative tracker or
repository already supplies their purpose, prefer a concise stable key over
duplicating the full description in names and metadata. Retain descriptive
naming when the name is the consumer's primary source of context.
