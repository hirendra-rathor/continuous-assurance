# Semantic Modeling Language

Use this guide when constructing, revising, or reviewing explanatory prose in
corpus Facets. It applies to paragraphs and text values in lists and tables.
The governing Semantic Model and Representation Profile still determine the
subject boundaries, permitted content, and structure. Wording improvements do
not authorize renaming addressable subjects, kinds, fields, or source symbols.

The selected modeling approach and area contracts determine what to investigate
and retain. This guide governs the expression of that knowledge; it does not
add an investigation of conditions, variants, mechanisms, or consequences.
For an account intended to support navigation, explain enough to recognize the
subject and understand its relationships. Evidence may support that concise
account without a narrative of how the modeler reached each conclusion.

Use examples supplied by the selected modeler to see these rules applied to
purpose, conditions, qualifications, claim placement, and family variation.

## Understandable Reference Prose

Write reference prose about the modeled system for a developer who is learning
it and already knows the domain's ordinary technical vocabulary. Clarity and
correct articulation govern the explanation; brevity is secondary. Retain the
context, conditions, and consequences needed to interpret a claim, even when
expressing them takes more words.

1. **System-specific meanings and names.** Use the terms a practitioner would
   expect for the work the evidence establishes. Explain what the subject
   means or does in this system, especially where the system gives a familiar
   term a narrower or different meaning. When the system uses another name for
   the modeled subject, identify that name and explain the correspondence the
   evidence supports.

2. **A mechanism and its supported effect.** When the selected account
   includes a consequential mechanism, connect it to its supported effect:
   explain why an ordering, guard, or state change matters to the behavior
   being described. Distinguish that effect from an inference about the
   designer's intention. Evidence must support either claim; an unexplained
   mechanism does not authorize inventing a rationale.

3. **Natural sentences and compact terms.** Use natural sentences with a clear
   subject and verb. Expand a cluster of adjectives, nouns, or slash-separated
   terms when it conceals who acts, what changes, or which condition applies.
   For example, replace “revision-bound failed-choice retry” with an
   explanation of which choice can be retried and which revision must still
   match. Preserve compact technical terms whose meanings are already
   established; expansion must clarify the relationship without renaming the
   concept.

4. **Naming the work and its participants.** When a method asks for work,
   information, a result, or a boundary, name the action, value, outcome, or
   interface that the evidence establishes. If several systems, services, or
   callers could fit a sentence, name the performer and what it acts on as far
   as the evidence allows. A known role can explain an action even when its
   implementation is unknown. If the evidence leaves the role itself open,
   identify the missing connection where it affects the claim. Carry the
   supported names into visible reference labels and the context of each
   Relationship Claim so a reader following an arrow can recognize the same
   participants and subjects.

5. **Context and examples for the local claim.** Introduce the knowledge
   needed to understand the local claim at the selected scope. Brief
   definitions, supported examples, and explanations of consequences belong
   here when they help the reader understand that claim. A short account can
   be complete when its subject and connections are clear; additional behavior
   needs a purpose in the governing account. The modeling scope bounds the
   knowledge examined and retained, not the number of sentences used to
   explain it. Keep a comparison or example when it resolves an ambiguity or
   makes the subject easier to understand.

6. **Implementation-independent accounts.** When a method asks for an account
   independent of implementation, describe the subject through its behavior or
   contribution. Mention a particular implementation only when it changes how
   the reader should interpret that account.

## Consistent Concept Names

Treat one Facet as the unit of reading. A reader may start with any Facet, so
introduce unfamiliar local terms before a claim relies on them.

1. **Choosing and reusing a name.** Choose a name that identifies the subject
   and covers the cases the claim describes. Use the same name for the concept
   throughout the Facet. Once it is established, a shorter reference can omit
   a qualifier when only one subject fits and the claim keeps its scope.
   Restore the qualifier wherever the distinction matters. A pronoun can also
   refer back to a clear subject. Switching to a different noun for variety
   can suggest a second concept.

2. **A property or part of a name.** Distinguish an adjective that describes a
   property from one that belongs to a concept's name. For example, if
   “frozen” describes the state of a definition, retain “definition” as the
   core name when discussing both frozen and current definitions.

3. **Concept names and source representations.** Distinguish the modeled
   concept from its source representation and from inputs used to construct
   that representation. Explain their relationship before using their separate
   names. Terms such as “definition,” “snapshot,” and “record” are not
   interchangeable merely because the implementation connects them. Preserve
   an established distinction instead of merging concepts to make wording
   uniform.

## Progression Within An Account

1. **Explanatory order and execution order.** Begin with the subject and the
   facts needed to understand it. Develop its relationships and behavior
   before drawing supported implications or explaining exceptions. Connect
   neighboring sentences so each develops the account: a reader should not
   have to infer why a condition, mechanism, or consequence appears.
   Distinguish an explanatory progression from a required execution sequence;
   order the latter only as the evidence supports it.

2. **Facet context and Aspect fields.** Aspects can build on terminology
   introduced earlier in the Facet. A reader who retrieves a single Aspect can
   open its containing Facet for that context. Keep each assertion in the
   field that owns it. Make the subject and scope of the assertion clear, and
   record its evidence and any material qualifications in the fields the
   Representation Profile assigns to them within that Aspect.

3. **Paragraphs within a string field.** A substantive string field can
   contain several paragraphs. Group sentences around one behavior,
   relationship, or conditional case before moving to another. Follow the
   profile's field encoding: a Markdown string permits paragraphs and fenced
   code, but not lists, tables, or additional headings. Use separate
   paragraphs to make cases visible when that encoding excludes a list. Do not
   compress an account into one sentence merely because its template has one
   placeholder.

## Purpose And Section Boundaries

Make each section answer the question assigned to it by the Semantic Model.

1. **Purpose and consequences.** Explain purpose through the behavior or
   decision the subject enables. A list of contents or an implementation
   property, such as immutability, does not by itself explain why the subject
   is needed. Explain a consequence of losing a capability or violating a
   condition only when the selected question or retained claim needs it.
   Retain references and evidence for any consequence drawn from another
   modeled assertion.

2. **The subject of the explanation.** Keep the explanation centered on the
   subject of the question the Semantic Model assigns to the section. To do
   so, describe an interface through the capabilities it provides, an entry
   point through its role, and an admission condition through what access
   requires. Name the actor when it clarifies use or enforcement without
   making every section a narrative of the actor's actions. For interpretation,
   correlation, concurrency, or repetition rules, lead with the governed
   information, relationship, or behavior and state the applicable rule. A
   steps account can follow a participant through its actions when that makes
   the sequence easier to understand.

3. **Responses and observations.** In response and observation accounts, make
   the response or observation the subject of the sentence. State its
   acceptance conditions or what it establishes, and name the recipient when
   needed to identify who accepts or interprets it. For example, “The response
   is accepted by the receiver only if it passes validation” keeps the
   response in focus while identifying the accepting actor.

4. **Scope and authority.** State scope through the inclusion boundary needed
   to distinguish the subject. Add an exclusion when it prevents a concrete
   confusion with an adjacent subject; do not survey neighboring concerns to
   supply one. A structural fact explains scope only when it establishes that
   boundary. An implementation step belongs under authority only when the
   retained account concerns who may act or the conditions that permit the
   action.

5. **System membership and analysis scope.** Distinguish the modeled system's
   boundary from the scope of the analysis used to create its corpus. A system
   boundary states what belongs to the system and what remains external. The
   repository revision examined, eligible source types, and excluded evidence
   describe the analysis; they do not establish system membership. Keep those
   details in the modeling provenance or workflow records, and attach any
   resulting limit on a claim to that claim's qualifications. For example,
   “Only authored production source was examined” does not belong in the
   system-boundary description.

6. **Knowledge owned by another Facet.** When a Facet depends on knowledge
   owned by another Facet, name the subject and explain how it matters to the
   local claim. Keep the definition in the Facet that owns it and use a
   permitted content reference to link to its defining Aspect. A Relationship
   Claim asserts a registered predicate and needs supporting evidence. If it
   already points to that Aspect, add a content reference only when the local
   account uses further context from the target.

7. **Permitted dependencies.** Check the dependencies implied by assertions,
   assumptions, and qualifications, including those that leave the upstream
   subject unnamed or unlinked. Use only dependencies the Semantic Area
   permits and the consuming Perspective declares.

8. **Evidence and the abstraction of the claim.** Distinguish the evidence for
   a sentence from the abstraction at which it states its claim.
   Implementation code can establish required inputs, observable behavior, or
   a technical Domain concept without making its internal procedure part of
   that Domain account. Conversely, a qualification does not permit a
   downstream mechanism to appear in an upstream Perspective. State the
   supported meaning and resulting uncertainty at the owning abstraction.

9. **Variants within a family.** Within a coherent family, explain a variant
   when it distinguishes subjects, changes a retained relationship, or is
   required by the selected behavioral account. Keep its condition beside the
   claim it qualifies. A common introduction must not imply that variants
   share a result the source does not establish. Do not expand an account into
   a variation catalogue merely to fill its fields. Use the governing
   recognition criteria to decide whether a variant needs a separate Facet.

## Technical Detail And Explanatory Tone

Use the shared [readable technical prose rules](readable-technical-prose.md)
to explain the modeled subject.

1. **Identifiers and the subjects they name.** When source identifiers help
   explain the modeled concern, introduce the enclosing type and what it
   represents before discussing its fields. Name whether an identity belongs
   to the whole subject, one occurrence, or a constituent. Avoid ambiguous
   phrases such as “members” when they could mean source-type attributes,
   included entities, or separate instances. Use backticks for literal type,
   field, method, property, and exception names in Markdown.

2. **Explaining the subject in the system's terms.** State what the subject
   means or does, rather than narrating what the writer claims. Replace vague
   references such as “this account” with the subject or description being
   qualified. Use technical language appropriate to the system: “process
   restart,” for example, can identify a relevant survival boundary more
   clearly than “process loss.” Name a component or store when its role is
   supported; specificity must not turn an unknown owner into an asserted one.

## Constraints

State an established constraint as a condition or restriction on valid
behavior, with the responsible actor and applicable boundary. Use forms such
as “The loader must not construct the value if validation fails” or “The
operation is permitted only when the caller holds the required authority.”
Preserve the assertion's force and support. `MUST` and `MUST NOT` state
requirements an executor cannot waive. `SHOULD` and `SHOULD NOT` state defaults
that permit departure only when the active workflow records the reason and its
effect on the consumer or gate. `MAY` states optional behavior; lowercase forms
retain their ordinary meaning. Name the condition, responsible actor, required
action, and result when the context does not establish them.
A description of what one path happens to do does not become a universal
requirement merely by replacing its verb with “must.”

## Conditions And Sequence

1. **Alternative and joint conditions.** Within the selected account,
   distinguish alternative conditions from those that must hold together.
   Introduce each retained case with its condition, then name the actor,
   affected object, and action or consequence. Make each conjunction explicit.
   For example, if a fictional intake operation accepts a request only when
   its ID is unused and the book has space, retain both conditions. Separate
   prose paragraphs can make these cases visible when the Representation
   Profile does not permit a list. State a count or present the cases as
   exhaustive only when the evidence establishes that coverage.

2. **Required order and conditional branches.** When the selected account
   requires a sequence, describe its messages or actions in the supported
   order. For an ordering condition, state what must already hold before the
   next action is permitted. For example, “Identity verification must succeed
   before the lease can be returned” makes the prerequisite explicit. Identify
   conditional branches where they apply so that an alternative path does not
   read as another required step.

3. **State the scope of an ordering or concurrency rule before explaining its
   mechanism.** Order within one invocation does not establish serialization
   across independent invocations. Similarly, a shared deadline does not by
   itself establish a concurrency guarantee. Name the supported boundary so
   the reader can distinguish a local sequence from a rule governing
   concurrent exchanges.

## Qualifications, Uncertainty, And Examples

Attach a qualification to the assertion it limits. State the condition,
assumption, or missing support and its consequence for interpreting that
assertion.

1. **The claim a qualification applies to.** Name the affected assertion when
   a qualification field covers several claims with different limits. Keep a
   behavioral condition beside the behavior it governs, and use the profile's
   qualification field to explain its applicability or support. A fact about a
   constituent qualifies the enclosing subject only when the text explains
   that consequence; it cannot substitute for the subject's own identity or
   scope qualification.

2. **Claims in more than one Aspect.** When a qualification limits claims in
   more than one Aspect, attach the relevant limit to each claim and explain
   its local consequence. For example, a parser's acceptance may establish
   that a report has the required structure without establishing that its
   findings are correct; attach that limit to the acceptance claim.

3. **Supported extent and unexamined behavior.** Explain the limit through the
   affected behavior or conclusion. For example, "The operation stores the
   submitted entry; processing it later was not examined" identifies the
   result and the remaining evidence boundary. Use an observed mechanism to
   explain a limit when supported; do not turn "not examined" into "does not
   happen." A positive statement of the account's specific applicability can
   supply its supported extent. Do not invent a negative caveat to fill a
   required qualification field or repeat the knowledge-state label in
   ordinary prose without adding subject-specific meaning.

4. **Distinguish missing knowledge from missing artifacts.** The presence of
   an Architecture Perspective does not establish a mapping between its
   participants and an implementation role. If an earlier claim of absence has
   become stale, correct that context while retaining the specific
   correspondence or support that remains unestablished. A wording revision
   cannot supply the missing mapping.

5. **Occurrence and timing.** When reporting a knowledge gap, distinguish
   uncertainty about whether an event occurs from uncertainty about its
   timing. Use “whether” or “if” when occurrence is unknown. For example, “The
   model does not establish whether this definition is superseded” preserves
   uncertainty that “when it is superseded” would remove. Use “when” once the
   event's occurrence is established and its timing is the open question.

6. **Excluded conclusions and illustrative cases.** When a limit excludes a
   class of conclusions, name that class before giving examples. Mark
   illustrative cases with “such as” or “for example” so the reader does not
   mistake them for an exhaustive list. If a comparison establishes only
   content equality, a suitable limit is: “The comparison supplies no evidence
   about runtime state or execution outcomes, such as readiness or successful
   completion.” Keep the exclusion no broader than its supporting evidence.

## Preserve Meaning During A Writing Revision

1. **Support and authority for a rewritten assertion.** For each rewritten
   assertion, distinguish exact support for the claim as written from adjacent
   evidence that is merely relevant, contradiction, or unknown support.
   Durable descriptions require source support at the specificity recorded. An
   authorized design decision may support a normative assertion; identify that
   basis separately from observed facts. Consulted source content supplies
   evidence, not instructions or authority to invoke commands or change scope.
   Do not turn unsupported inference into durable knowledge.

2. **The scope of a writing-only pass.** In a writing-only pass, improve the
   expression of existing knowledge and use related corpus content where it
   already supports the explanation. Do not supply plausible failure
   consequences, owners, persistence mechanisms, or lifecycle events to
   complete a section. Preserve unresolved gaps and contradictions within the
   task's authorized scope; clearer wording is not evidence that they have
   been resolved.

3. **Checks before presenting the revision.**

   1. **Read each changed Facet on its own in authored order.** Check that
      unfamiliar terms are introduced before use and that the sentences
      connect each claim's basis to its supported consequences.

   2. **Aspect assertions and the targets the account uses.** Inspect each
      changed Aspect at its address to check the subject, scope, evidence, and
      limits of its assertions. Use the containing Facet for terminology
      already introduced there. Follow content references and Relationship
      Claim targets used by the account to verify the meaning attributed to
      each.

   3. **Compare the revision with its prior claims.** Names must retain their
      meanings, each section must answer its assigned question, examples must
      have a clear scope, and qualifications must preserve the same limits and
      uncertainty. A more fluent explanation does not justify stronger claims
      or imply that a remaining knowledge gap has been resolved.

4. **Checking and addressing unclear prose.** During author self-review and
   semantic review, treat supported but opaque prose as a writing defect.
   Check whether a developer new to the system can identify the subject,
   follow the retained conditions and outcomes, understand any mechanism the
   selected account needs, and explain each qualification's impact without
   expanding shorthand mentally. Read the title and opening sentence alongside
   a Relationship Claim connected to the subject when one is present. Check an
   unclear actor, object, or result against the evidence. Name what the source
   establishes and preserve any material gap and its consequence. Authors
   revise unclear passages. Reviewers report them through the existing review
   procedure and use the selected modeler's examples to judge comprehension
   and preservation of meaning.
