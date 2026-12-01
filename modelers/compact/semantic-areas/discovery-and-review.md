# Discovery and Review

## Investigation Boundary

Begin with the invocation's source boundary, recorded evidence basis, and
required subject scope. The shared [completion
contract](../../shared/system-model-completion.md#compact-completion)
distinguishes source inventory, subject examination, and detailed behavioral
coverage. These local methods govern the examination of a selected subject; they
do not invent a second coverage ledger or replace the invoking workflow's
construction records.

1. **What to retain about each subject.** The compact graph orients a Human to
   recognizable subjects and their connections without requiring an Assistant
   to reconstruct that navigation. Investigate each subject until its identity,
   purpose or responsibility, basic meaning, and useful source correspondence
   are supported. Retain that short account with evidence. The modeler need not
   explain the reasoning that led to every interpretation.

2. **Following source to subjects and connections.** Use calls, bindings, state
   operations, and test scenarios to discover subjects and connections. Before
   tracing a branch or collaborator further, ask what the next read could
   change about this Perspective's account. Follow it if it could reveal a
   subject, clarify its identity or meaning, establish a relationship or its
   direction or conditions, or resolve uncertainty about the evidence for a
   claim. When the available evidence answers the question, move to the next
   open question.

3. **Subject depth and relationship completeness.** Stop elaborating a subject
   once its local competency question is answered at this navigational depth.
   Still complete every required relationship examination before handoff,
   including searches that reveal additional necessary subjects. Reduced depth
   does not permit sampling connections or stopping at the first plausible
   endpoint.

4. **Conditions, Domain rules, and omitted detail.** Conditions that
   distinguish subjects or qualify a retained connection remain necessary; a
   condition catalogue does not. Routine cataloguing of occurrence keys,
   implementation steps, variant combinations, permission checks, rejection
   cases, and failure or recovery paths is outside this account. Still
   recognize independently useful Domain rules in validation, permission,
   selection, or mutation behavior under the rule method. Reducing enforcement
   analysis must not remove the examination needed to identify a rule or its
   connections.

5. **Contradictory or unsupported claims.** A discovered contradiction must be
   resolved or qualified; it cannot be relabeled as deliberately
   uninvestigated. Narrow an unsupported claim rather than expanding the
   investigation to justify a stronger claim with no navigation use.

6. **Unexamined subjects.** When a required subject cannot be examined, record
   the missing source or meaning, its owner or investigation route, and the
   effect on the account. Do not narrow the declared scope retrospectively or
   count that subject as examined.

7. **Examples and ownership of detail.** Use a brief example when it answers a
   question the description would otherwise leave open. Prefer an already
   modeled participant or component at the level being explained. Keep the
   detailed account with the subject that owns it.

A later question requiring omitted detail requires new source inspection, whose
evidence remains distinct from the existing corpus.

## Subjects and Occurrences

Read each method's Information Needed as the basis for identifying and
explaining its subject.

1. **Inputs for subject discovery.** During construction, start with the
   completed prerequisite groups selected by the
   [construction workflow](../workflows/system-model-construction/main.md#perspective-groups)
   and inspect eligible source where those accounts do not answer the question.
   Subjects discovered together within one group can inform each other; they
   need not be completed in a fixed order. Reuse an earlier account only at the
   scope its evidence supports. Reconciliation and maintenance use the existing
   subjects within their invoking workflow's scope.

2. **Construction inputs and permitted targets.** Construction inputs do not
   set the direction of authored dependencies or claims. For example,
   Architecture synthesizes from State and Subsystem, while an Architecture
   claim about a domain capability points to Domain. Reading a prerequisite
   account for synthesis does not authorize a reverse dependency or content
   reference. Follow the Semantic Model and manifest for permitted targets.

3. **Subject prerequisites and connection obligations.** Keep identities from
   unconstructed later groups out of subject prerequisites; the construction
   workflow assigns those deferred connections to the group that establishes
   the later endpoint. Local stopping criteria apply to the connections due in
   the active group, without waiving unfinished work in that or earlier groups.

4. **Grouping candidates into Facets.** Inspect the local recognition method
   before grouping candidates. Use one Facet for one independently useful
   subject at the selected Perspective's level. Split when combining candidates
   would hide different meanings, responsibilities, or independently useful
   relationship endpoints. Different branches, configurations, source
   locations, or runtime occurrences alone do not require separate Facets.
   Reuse a subject across supported connections; do not create one Facet per
   source symbol or duplicate an upstream definition. State a holder or scope
   only when it distinguishes the subject or a connection. Runtime keys and
   occurrence equality rules are not a separate discovery obligation.

5. **Unresolved correspondence and in-scope endpoints.** A missing upstream
   identity need not trigger reconstruction of an entire Perspective. Retain
   the supported local meaning, identify the unresolved correspondence and its
   consequence, and leave the unsupported edge unauthored. A necessary in-scope
   endpoint must be investigated by its construction owner; its absence leaves
   relationship coverage incomplete until the owning obligation is discharged.

Ordinary references locate consumed knowledge; only registered predicates
assert typed relationships.

## Source Basis and Unfinished Knowledge

The compact model reconstructs the design from its declared source. That basis
applies to every account; do not repeat that Human input was unavailable or label
every Aspect as observed or inferred. Intentions remain interpretations of the
system’s behavior. Explain a material uncertainty in the subject field it affects, or
in optional qualifications when it concerns the account as a whole.

1. **Supported accounts and unfinished subjects.** Retain only accounts with
   inspected source support. A supported account may explain a missing
   correspondence or a bounded absence when the evidence supports that
   statement. Required subjects without such support remain in the existing
   construction record with their missing basis, owner, and completion
   consequence; do not create unsupported placeholder Facets. An unfinished
   examination cannot count as completed, and omission does not establish
   absence.

2. **Scope of optional qualifications.** Qualifications are optional and
   subject-specific. Do not inventory conceivable limits, uninvestigated paths,
   or future questions.

3. **Retained propositions and consistency checks.** Preserve conditions and
   known contradictions that affect a retained proposition; do not perform
   systematic design-conflict or consistency analysis of the underlying
   software for compact construction. Reconciliation still checks the model’s
   own identity, terminology, meaning, support, and relationship consistency.

## Evidence

Use Source References under the selected Corpus Layout and the invocation’s evidence
basis, with supported file and range or symbol locators. Cite only inspected material
that supports the account or relationship at its stated scope. Every retained Aspect
and relationship requires evidence. Substantive fields explain the subject; a topic
label, blank field, or `None.` does not do so.

1. **When to stop collecting citations.** Stop collecting citations once the
   inspected evidence supports the claim and its material conditions. One
   search can establish several connections. For example, reuse a registration
   table for each handler binding it establishes. Check alternate registrations
   or overrides that could add a handler or change when one is selected. Each
   supported connection still needs its own claim, and outstanding questions
   about subjects, relationships, or contradictory evidence still need
   examination.

2. **Retained evidence and maintenance.** Retain useful evidence already
   inspected, especially when another implementation file adds distinct support
   or helps locate affected knowledge during maintenance. Evidence citations do
   not enumerate every source change that could affect a claim. The
   [maintenance procedure](../../shared/system-model-maintenance/main.md#procedure)
   examines changed and new source beyond direct evidence matches.

3. **Source navigation and implementation correspondence.** Do not author
   entry-point fields, guided source links, or exploration plans. A consuming
   Assistant uses the Human’s question, model relationships, and evidence to
   plan its investigation when requested. An implementation correspondence
   explains which source element realizes which responsibility; retain that
   meaning without duplicating evidence locations as navigation prose.

## Relationships

Read every registered relationship as source, predicate, target. Author it at
its source area's owner. Cite evidence for that connection, and state the
connected proposition, applicability, supported extent, and limits in Context;
Conditions is `None.` under these profiles. Keep the claim key while its
proposition survives. A reference or compatible endpoint kind alone supplies no
semantic support.

1. **Supported claims and unresolved correspondence.** Registered claims
   connect source-supported accounts. An unresolved correspondence remains
   explicit in the relevant subject account or construction record; ordinary
   references may supply context without asserting that relationship.

2. **Relationship completeness.** An open outgoing count permits zero
   applicable claims; it does not permit skipping the required examination.
   Apply
   [relationship completeness](../../shared/system-model-completion.md#relationship-completeness)
   for the declared scope, including the conditions under which an omitted edge
   can be interpreted as absence.

3. **Perspective and repository boundaries.** Cross-Perspective claims require
   the direct declared Perspective dependency and compatible area releases.
   Cross-repository claims are outside this package's predicates.

4. **Authored direction and reverse navigation.** Author one direction for each
   relationship. Reverse navigation may present an existing claim from its
   target while preserving its identity, evidence, and qualifications; do not
   author a duplicate inverse. An inverse view cannot supply a missing
   canonical claim, and no transitive claim follows automatically.

5. **Communication views from interface bindings.** Interface endpoint bindings
   can support a derived architectural communication view by joining their
   provider and consumer participants. That view must preserve endpoint roles
   and exchange limits and must not add an authored Architecture dependency on
   Interfaces.

6. **Limits on claim strength.** Exchange participation does not assert
   complete implementation; intended test targeting does not assert actual
   checking, execution, proof, or adequacy.

7. **Re-evaluating claims and their consumers.** When source, endpoint meaning,
   applicability, or governing releases change, re-evaluate affected claims and
   consumers. Qualify, narrow, revise, or withdraw unsupported claims.

Evidence and acceptance do not propagate across links.

## Review

Run deterministic package and corpus checks before semantic review. Apply each
method's criteria to the inspected source. Use the
[Vocabulary Use review checks](../../shared/vocabulary/main.md#reconcile-and-review),
then assess whether each subject is recognizable, its short account supports Human
navigation, relationships are complete within the declared scope and retain their
stated strength, and stopping decisions leave no unsupported premise. Do not demand
details excluded by this navigation purpose merely to make an Aspect fuller.
A passing policy establishes conformance, not truth, completeness, or Human
acceptance.
