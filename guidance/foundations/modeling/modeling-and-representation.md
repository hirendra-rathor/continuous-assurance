# Modeling And Representation

This foundation guides semantic discovery, modeling boundaries, evidence and
uncertainty decisions, and representation selection for durable system
knowledge. Apply it only when selected under
[Foundation Routing](../foundation-routing.md#selection-procedure), which owns
applicability and the exclusion for work that only uses established contracts.
Verification work selects it only when the governing workflow includes a
knowledge-modeling responsibility.

Apply `repository-invariants` before this foundation. After selecting a
representation, apply `representation-quality` and each applicable quality
profile when the representation has durable quality expectations.

## Knowledge And Workflow State

Apply the artifact-role and authored-versus-derived boundaries in
`repository-invariants`.

1. **Durable knowledge and workflow state.** Durable knowledge describes claims,
   concepts, relationships, models, conclusions, and explicit links to support.
   Progress, current tasks, run history, backlog, review status, and open
   process work belong in state or audit artifacts owned by the active workflow.

2. **Preserved evidence and claim support.** An evidence artifact preserves
   consulted source material or a runtime observation. A support link, support
   classification, or synthesis belongs with the durable claim or in the
   artifact contract that groups such claims; it does not turn the preserved
   evidence payload into authored knowledge.

## Semantic Discovery And Area Boundaries

Begin semantic discovery from the stated problem, consumer decision surface,
competency questions, and existing semantic authority.

1. **Discovery through populated examples.** During exploration, model one
   bounded part of the selected system and develop reusable meanings through its
   populated examples. Capture concept definitions, representation choices, and
   the reasoning for recognizing instances as those distinctions stabilize; a
   complete semantic model or schema is not a prerequisite to begin. Treat nouns
   and structures found in user interfaces, schemas, existing documents, or
   implementations as candidates to evaluate, not as a semantic model to
   transcribe. Use the model exercises below before claiming reuse.

2. **Established modeling and unresolved gaps.** Established modeling identifies
   instances using accepted definitions and local methods. When it exposes
   missing meaning or an unsuitable representation, return the gap to the work
   that owns that decision and follow its authorization and review gates.
   Continue unaffected modeling under the accepted contract; do not change
   reusable meanings merely to complete an instance or schema.

3. **Boundaries between semantic areas.** When a large model contains candidate
   responsibilities that differ materially in identity, evidence, lifecycle,
   ownership, review decision, or downstream query behavior, partition it into
   semantic areas. Each area `SHOULD` have one coherent governing concern,
   explicit non-goals and competency questions, and an explicit statement of the
   concepts it owns and the cross-concept relationships it is responsible for
   defining.

4. **Qualifiers and transformation mechanics.** Treat a concern as a
   cross-cutting qualifier rather than a peer semantic area when it only scopes
   concepts owned elsewhere. Keep an analysis method, queue, search frontier, or
   other transformation mechanic outside the domain concept system unless it
   becomes an independently reviewed declarative concept.

## Semantic Responsibilities

Keep these responsibilities distinct:

- ontology and semantic models define the concepts, occurrences,
  relationships, and claims that the system reasons about;
- taxonomy defines controlled classification axes and their allowed values;
- schemas operationalize an accepted representation through fields, identity,
  references, cardinality, and mechanically decidable integrity;
- modeling guidance explains how knowledge is discovered, bounded,
  represented, authored, and reviewed; and
- workflow state records execution progress and outcomes.

1. **Promoting controlled values or executable schemas.** A stable concept name
   does not make the concept a taxonomy value. A schema operationalizes selected
   semantics; it is not the primary discovery surface for those semantics.
   Promote a controlled value or executable schema only when a named consumer
   and separate authority decision require it.

2. **Closing a controlled vocabulary.** Close a controlled vocabulary only when
   its values and distinctions are stable enough to articulate and maintain;
   keep it open while legitimate cases are still being discovered.

## Modeling Unit Roles

Before sharpening boundaries, identify the primary role of each modeling unit
in the current claim. Roles may overlap; record another role only when it
changes identity, evidence, lifecycle, validation, or downstream use. A
workflow can express these roles as graph nodes, table rows, columns, schema
objects, prose sections, list items, matrix axes, or another representation.

- actor or responsible party: something that acts, decides, evaluates, mutates,
  observes, or owns responsibility;
- domain concept: an abstract idea, invariant, boundary, assumption,
  capability, property, or primitive in the domain;
- reusable kind: a type, category, operation shape, field family, interface,
  control, policy family, or other repeatable form;
- concrete occurrence: a specific object, event, configured control, observed
  state, environment, example, or case;
- attribute: a property or value associated with another modeling unit;
- relationship: an association, dependency, constraint, ordering, ownership,
  cause, reference, or other claim that connects modeling units; and
- measure or status: a value, state, classification, confidence level,
  freshness marker, or review result.

Artifact-specific schemas can name these roles differently. The load-bearing
question is whether the representation makes each unit's role clear enough for
a future workflow or reviewer.

## Concept Appropriateness

A concept is appropriate when its name, definition, representation, and
evidence describe the same piece of world knowledge. Check whether:

- the name reflects the modeled knowledge rather than a convenient workflow
  phrase;
- a qualifier, perspective, profile, or view name states what it qualifies or
  why it exists when a generic name would hide that attachment;
- the attributes belong to the modeled concept rather than to a neighboring
  concept, relationship, status, or workflow state;
- the definition would still make sense outside the artifact that introduced
  it;
- the concept is not broader, narrower, or more concrete than its evidence;
- the candidate is not a relationship, status, or attribute presented as a
  standalone concept; and
- the representation can support the questions consumers will ask about it.

If the name or attributes do not reflect the modeled knowledge, rename the
concept, move the misplaced attribute, split independent concerns, or
reclassify the unit. Do not accept an inappropriate concept only because the
surrounding representation is structurally valid.

## Concept Boundaries, Identity, And Scope

1. **Splitting or combining a concept.** When deciding whether to model a
   concept as one unit or split it, ask:

   - What identity would remain stable across examples?
   - Does the candidate combine independent concerns that need separate evidence?
   - Would downstream questions need to refer to only one part of the candidate?
   - Does a relationship, attribute, status, or representation choice already
     express the role that an adjective or compound phrase is trying to encode?
   - Is the candidate reusable knowledge, or is it specific to one bounded
     scenario, validation question, run, or example?

   Prefer a smaller concept when the parts have different evidence, lifecycle,
   responsibility, abstraction level, or downstream query behavior. Prefer a
   combined concept only when the combination is a recognized domain unit or
   when splitting would create artificial units that no workflow or consumer can
   use. Different evidence items do not by themselves create different semantic
   units; split only when the evidence supports independently meaningful claims,
   identities, applicability boundaries, lifecycles, or review decisions.

2. **Independent identity.** Model knowledge as a concept when consumers must
   reason about it independently, for example because it has its own attributes,
   evidence, lifecycle, status, relationships, or review decisions. Do not hide
   such knowledge inside a relationship label, table column, or prose phrase
   merely because the current representation makes that convenient. Conversely,
   do not promote a relationship, status, attribute, nested value, or qualifier
   into a standalone concept or give it an identifier unless a consumer,
   evidence record, workflow, or review decision must address it independently.

3. **Aggregate or root concepts.** Introduce an aggregate or root concept only
   when it supplies a real shared boundary, identity, reference target,
   navigation surface, lifecycle, or relationship need for its members. Do not
   add one merely to make a hierarchy or diagram look tidy, and do not
   instantiate arbitrary children merely to demonstrate the aggregate.

4. **Inherited scope and lower-level overrides.** Place applicability, scope,
   and other shared semantic context at the highest modeled boundary across
   which the value remains invariant. Descendants inherit that context. Add a
   lower-level qualifier or override only when the lower-level unit can vary
   independently in a way that changes meaning, evidence, validation, or
   downstream behavior and an author can produce that value reliably.

5. **Canonical authoring duties and optional analysis.** Do not add ownership
   registries, reverse references, prioritization, rankings, diagnoses,
   remediation proposals, or other analytical duties merely because they might
   help a future query or derived view. Query convenience alone does not make an
   authoring burden part of the canonical semantic contract. Separate a
   universally available observation or problem statement from optional
   explanation, classification, evidence need, or suggested action when a
   producer can legitimately provide the former without the latter. An
   operational projection may carry query-oriented fields separately for its
   named consumer.

## Relationship Modeling

A relationship is a claim that connects modeling units. It does not have to be
a graph edge; it may appear as a foreign key, table column, matrix cell,
sequence order, hierarchy, schema reference, prose statement, or graph edge.

1. **Concept and relationship boundaries.** Develop and review concept and
   relationship boundaries together. A relationship may reveal that an endpoint
   must be split, merged, renamed, reclassified as an attribute, or represented
   as an aggregate. Do not preserve the original concept list merely because it
   was drafted first.

2. **One predicate or several.** When deciding whether to represent one rich
   relationship or multiple smaller relationships, ask:

   - Are multiple predicates or claims hidden in one relationship?
   - Would the claims have different evidence, confidence, lifecycle, or review
     status?
   - Would a consumer need to query, compare, or review them independently?
   - Does one claim express containment, another authority, another causality, and
     another sequence?
   - Does the representation need an intermediate concept, relationship table,
     matrix axis, event, state, or prose explanation because the connected units
     are too far apart in abstraction level?

   Split a relationship when it contains materially distinct predicates, its
   claims differ materially in evidence, confidence, lifecycle, or review
   decision, or a consumer must review or query them independently. Otherwise
   keep one predicate and model detail that refines the same claim as
   relationship attributes.

3. **Relationships as first-class modeling units.** If a relationship needs
   independent attributes, evidence, confidence, lifecycle, or review status,
   apply the concept-boundary test and represent it as a first-class modeling
   unit when independent reasoning requires that boundary.

## Relationship And Reference Direction

1. **Direction of the predicate.** When a representation has direction,
   dependency, or ordering, declare the semantic direction convention in the
   governing artifact contract. Express each directed relationship as a clear
   subject-predicate-object claim and apply the convention consistently. Unless
   a domain contract requires another orientation, prefer these defaults:

   - responsible parties own responsibilities;
   - mechanisms realize capabilities;
   - actors perform operations;
   - controls constrain outcomes;
   - evidence supports claims;
   - assumptions qualify conclusions; and
   - states transition to later states under stated conditions.

2. **Canonical reference direction.** Choose one canonical semantic reference
   direction that follows composition, ownership, or consumption. Prefer
   references from the unit that consumes or composes a target and derive
   reverse traversal in indexes, operational projections, or query tooling. Add
   a durable back-reference only when the referenced unit must independently
   preserve that connection for a named consumer.

3. **When a predicate cannot clearly connect its endpoints.** If a predicate
   cannot clearly connect two units at their current abstraction levels, add a
   source-backed intermediate concept, state, relationship table, or sequence
   step, or choose a representation that does not require that direction. Do not
   invent an intermediate unit merely to make an arbitrary orientation look
   natural.

## Evidence, Uncertainty, And Authority

1. **Support classifications for descriptive claims.** Apply the support
   categories in `repository-invariants` to descriptive claims. Record the
   applicable support classifications on each durable claim or through an
   explicit grouping rule in the artifact contract.

2. **Claim status and unresolved evidence.** Present a claim as an accepted
   source-backed fact only when exact support exists. Prefer candidate status
   for adjacent-support and unknown claims when the artifact contract provides
   it. Otherwise use a contract-defined open-question, backlog, or residual-risk
   location. If the contract defines no disposition, do not add the claim as
   accepted durable knowledge; record the unresolved evidence gap in the
   appropriate state artifact or handoff. When exact support and contradiction
   coexist, keep both visible and qualify the claim under the artifact's
   confidence or status contract until the active workflow resolves the conflict
   or returns the applicable human-decision outcome.

3. **Authority for normative decisions.** A normative modeling or representation
   decision records its decision authority, rationale, applicability, and
   lifecycle or status instead of using evidence support as a substitute for
   authority. Any descriptive premise used to justify that decision still
   requires support classification.

4. **Consulted sources and conformance inputs.** Semantic provenance names only
   sources that the active workflow consulted directly for a claim. An upstream
   source cited or summarized by a directly read artifact is a transitive
   pointer, not a consulted source. Keep semantic evidence provenance separate
   from conformance inputs such as governing instructions, schemas, and
   vocabularies so consumers can distinguish why content is believed from why
   its shape complies.

## Representation Fit

Representations serve three purposes: explain modeled knowledge to humans,
create review surfaces where humans can provide input, and steer agents toward
the stated goal by making the expected structure explicit.

1. **Detail for downstream decisions and human review.** When one semantic model
   serves both human reviewers and downstream agents, preserve the semantic
   detail required for downstream decisions. Reduce review burden with a focused
   review order, summary, register, or visual projection instead of deleting
   semantics that downstream agents need.

2. **Authority across review surfaces.** When prose, registers, diagrams, or
   other review surfaces expose the same model, identify the authoritative
   semantic representation and how subordinate surfaces reconcile with it. A
   subordinate surface may omit detail for navigation, but it must not hide
   disagreement, uncertainty, or unresolved relationships or establish a
   competing semantic definition.

3. **Choosing a form for the modeled knowledge.** For representation choices
   left open by the governing task or accepted contract, compare the populated
   examples against the consumer's decision surface and choose the form that
   matches the knowledge shape:

   - use prose for synthesis, explanation, rationale, or a human decision package;
   - use a list or register for a named set of items with concise metadata, status,
     responsibility, or review state;
   - use a table for comparison across a stable set of attributes;
   - use a matrix for coverage, cross-product comparison, compatibility, or
     pairwise fit;
   - use a sequence, timeline, or ordered list when order, lifecycle, or temporal
     progression is central;
   - use a state machine for valid states, transitions, guards, and invalid
     transitions;
   - use a hierarchy or taxonomy for parent/child classification or controlled
     vocabulary;
   - use a graph for identity, many-to-many relationships, traversal, dependency,
     influence, or path reasoning;
   - use a causal graph for cause, effect, intervention, and counterfactual
     reasoning; and
   - use a schema for machine validation, stable contracts, or repeated
     production.

4. **Graph structure and downstream traversal.** Do not force graph structure
   onto knowledge that is primarily prose, comparison, checklist, sequence, or
   classification work. Do not leave relationship-heavy or path-heavy knowledge
   as prose when downstream workflows must traverse, validate, or compose those
   relationships.

5. **Quality checks after selection.** After selection, use
   `representation-quality` and its profiles to assess the chosen form. If those
   checks reveal hidden ordering, unstable comparison axes, bundled prose,
   disconnected graph components, or another mismatch with the consumer's
   decision surface, rerun this fit test rather than add compensating structure.

## Competency Questions And Model Exercises

1. **Answers to competency questions.** Use competency questions to test whether
   a semantic model can support its named consumers. Map each question to the
   concepts and relationships that represent its answer. Exclude an unanswered
   question explicitly or retain it as a precise open decision.

2. **Representative scenarios.** Exercise a candidate model with a
   representative scenario: one bounded situation or question from the problem
   domain that the concepts and relationships must express. Include materially
   distinct nominal, blocked or absent, unknown or unsupported, and
   failure-oriented cases when those states can change interpretation. Use a
   second domain situation when needed to show that the model generalizes.

3. **Review of cataloged concepts.** A concept that appears in the catalog but
   cannot participate in a competency question, relationship, evidence boundary,
   or exercised case remains a candidate for merge, reclassification, or
   deferral.

## Reusable And Scenario-Local Knowledge

A scenario is a bounded question, setup, environment, example, or case used to
answer a specific problem.

1. **Scenario-local claims.** Treat a claim as scenario-local when changing or
   removing the scenario's question, object names, grants, environment, run
   conditions, or validation setup can change the claim's truth. Keep that claim
   in a bounded scenario artifact.

2. **Generalization and authority to incorporate a claim.** Before generalizing
   a scenario-local claim, state the generalized claim, the conditions under
   which it holds, excluded cases, and direct support independent of the
   originating scenario. The target artifact's authority and review contract
   must authorize incorporation; evidence sufficiency alone does not authorize a
   mutation or replace a required human gate.

## Relationships Across Semantic Models

1. **Concepts, relationships, and compatibility across models.** When
   independently authored semantic models refer to one another, each model
   `SHOULD` identify:

   - the concepts it defines;
   - each neighboring concept it references and the model that owns that concept's
     definition;
   - relationships involving its concepts and neighboring concepts, including
     meaning and direction;
   - semantic identity, reference, evidence, and applicability expectations;
   - unresolved term mappings and provisional assumptions; and
   - semantic compatibility status with each neighboring model.

2. **Concept ownership and incompatibilities.** The model that owns a concept
   owns its definition. A neighboring model may reference that concept, state a
   relationship involving it, or record a provisional assumption, but it must
   not silently redefine or edit the owned concept. Route an incompatibility to
   the owning model or a separately scoped integration decision.
