# Domain Semantic Model

## Purpose and Scope

Domain retains the system's purpose as an organizing context for inferred intentions,
concepts, participant roles, capabilities, and independently applicable rules.
It describes why and what, without assigning production subsystems or
reconstructing full activities, lifecycles, authority models, or acceptance
arguments. Retain concise meanings and contributions that help a reader identify
subjects and follow their relationships. Investigate conditions only to establish
those identities, connections, or the bounded proposition actually retained.
A source-derived intention is always an inference, even when nearby code enforces
a related rule; its account does not need an inferential narrative.

Each Facet identifies one subject and contains exactly one of every Aspect kind
declared for it. Required Aspects explain source-supported knowledge; unfinished
subjects remain explicit in construction records. An empty heading or missing
edge is not a disposition. Apply the [discovery
basis](../discovery-and-review.md) to bound investigation and qualify retained
claims.

## Competency Questions

| Question | Concepts and relationships used to answer it |
| --- | --- |
| What activity does the system support, for whom, and within what scope? | Purpose and Scope: purpose and context. |
| Which independently useful effect does the system appear intended to achieve or preserve? | Intentions: intended outcome. |
| What does this concept mean, and which other concepts help define it? | Concepts: recognizable meaning, distinctions from adjacent concepts, and direct conceptual dependencies. |
| Who participates in the activity and what does each participant contribute? | Participants: role and contribution. |
| Which domain ability supports an outcome, and what does it contribute? | Required capabilities: capability description. |
| What rule holds or is inferred, for which subjects and conditions? | Rules: rule definition. |

## Facet Kinds

| Facet kind | Section | Modeling concern | Facet boundary | Label |
| --- | --- | --- | --- | --- |
| `domain:purpose-and-scope` | System purpose and scope | What activity does the system support, for whom, and within what scope? | One organizing purpose and scope for specific intentions. Separate purposes when their beneficiaries, situations, or exclusions require independent interpretation. | Purpose and Scope |
| `domain:intentions` | Intentions | Which independently useful effect does the system appear intended to achieve or preserve? | One desired effect with its beneficiary and necessary scope. Split effects needing independent reference, not the paths or configurations contributing to one effect. | Intentions |
| `domain:domain-concepts` | Concepts | What does this concept mean, and which other concepts help define it? | One independently useful domain meaning. Separate concepts when the same name denotes different things; runtime occurrence keys do not define this boundary. | Concepts |
| `domain:domain-participants` | Participants | Who participates in the activity and what does each participant contribute? | One system-specific participant in one role. Distinct participants can enact the same role when their actions, expectations or authority differ. | Participants |
| `domain:required-capabilities` | Required capabilities | Which domain ability supports an outcome, and what does it contribute? | One useful domain ability and its outcome. Separate abilities when consumers need to refer to their outcomes or conditions independently. | Required capabilities |
| `domain:domain-rules` | Rules | What rule holds or is inferred, for which subjects and conditions? | One independently applicable constraint. Separate meaningful constraints without turning enforcement branches or exception cases into a catalogue. | Rules |

## System purpose and scope

| Aspect kind | Meaning | Multiplicity |
| --- | --- | --- |
| `domain:purpose-and-scope:purpose-and-context` | The recurring situation, beneficiaries, and boundary organize specific intentions independently of implementation. | Exactly one per subject Facet. |

## Intentions

| Aspect kind | Meaning | Multiplicity |
| --- | --- | --- |
| `domain:intentions:intended-outcome` | A concise proposition identifies the desired effect and any scope needed to understand it; source evidence supports the inference without establishing accepted intent. | Exactly one per subject Facet. |

## Concepts

| Aspect kind | Meaning | Multiplicity |
| --- | --- | --- |
| `domain:domain-concepts:concept-definition` | The concept’s use and meaning distinguish it from adjacent concepts without reconstructing occurrence identity mechanics. | Exactly one per subject Facet. |

## Participants

| Aspect kind | Meaning | Multiplicity |
| --- | --- | --- |
| `domain:domain-participants:role-and-contribution` | A person or agent has a supported stake in using, shaping, operating, testing or securing the modeled system. The role-kind field takes one value from domain:participant-role. | Exactly one per subject Facet. |

## Required capabilities

| Aspect kind | Meaning | Multiplicity |
| --- | --- | --- |
| `domain:required-capabilities:capability-description` | The capability states useful work and its bounded outcome, independently of its implementation mechanism. | Exactly one per subject Facet. |

## Rules

| Aspect kind | Meaning | Multiplicity |
| --- | --- | --- |
| `domain:domain-rules:rule-definition` | A rule states a requirement or prohibition under the conditions where observed behavior supports that constraint on an intended outcome. The inference carries no Human approval. | Exactly one per subject Facet. |

## Value Definitions

### domain:participant-role

Classify a participant by the responsibility a person or agent exercises with
respect to the modeled system. The Facet title names the participant in that
system's language. One actor can exercise several responsibilities.

| Value | Meaning |
| --- | --- |
| `"End user"` | Uses the system to achieve the domain outcome, including an application author building on a framework. |
| `"System architect"` | Shapes the division of responsibilities and the boundaries that let parts of the system vary independently. |
| `"System implementer"` | Changes the modeled software and has a stake in the specific observable behavior its implementation must preserve. |
| `"Operator"` | Configures or runs the system in its operating environment and observes the effects of those actions. |
| `"Test author"` | Exercises the system under chosen conditions and needs to observe the outcome of a scenario. |
| `"AppSec engineer"` | Assesses whether the modeled system has been developed securely and identifies security issues in its design and implementation. |

## Relationships

| Predicate | Label | Source kind | Target kind | Meaning | Outgoing count | Scope | Cycles |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `domain:is-refined-by-intention` | is refined by | `domain:purpose-and-scope:purpose-and-context` | `domain:intentions:intended-outcome` | The purpose supplies the organizing situation and scope that the intention refines into a specific desired effect; neither grouping nor refinement establishes achievement. | Zero or more independently supported claims. | same-perspective | forbidden |
| `domain:builds-upon` | builds upon | `domain:domain-concepts:concept-definition` | `domain:domain-concepts:concept-definition` | The higher-level source concept derives part of its meaning directly from the target concept, either generally or in the form identified in Context. Name the constituent or defining idea the target supplies. | Zero or more independently supported claims. | same-perspective | forbidden |
| `domain:contributes-to-intent` | contributes to | `domain:required-capabilities:capability-description` | `domain:intentions:intended-outcome` | The ability contributes to the desired effect in the stated respect; contribution is not sufficiency. | Zero or more independently supported claims. | same-perspective | forbidden |
| `domain:requires-capability` | requires | `domain:domain-participants:role-and-contribution` | `domain:required-capabilities:capability-description` | The participant needs the system to provide this ability to carry out its role. The claim identifies the work or outcome that depends on it. | Zero or more independently supported claims. | same-perspective | forbidden |
| `domain:concerns-concept` | concerns | `domain:required-capabilities:capability-description`, `domain:intentions:intended-outcome` | `domain:domain-concepts:concept-definition` | The capability operates on or produces occurrences of the concept, or the intention concerns its stated condition or outcome; context identifies the supported involvement. | Zero or more independently supported claims. | same-perspective | forbidden |
| `domain:protects-intent` | protects | `domain:domain-rules:rule-definition` | `domain:intentions:intended-outcome` | The rule protects the effect against the condition named in context; it proves neither enforcement nor sufficient protection. | Zero or more independently supported claims. | same-perspective | forbidden |
| `domain:applies-to` | applies to | `domain:domain-rules:rule-definition` | `domain:domain-concepts:concept-definition`, `domain:domain-participants:role-and-contribution`, `domain:required-capabilities:capability-description`, `domain:purpose-and-scope:purpose-and-context` | The rule applies to the named subject under its recorded conditions; the target does not inherit a stronger rule. | Zero or more independently supported claims. | same-perspective | forbidden |
| `domain:has-stake-in-intention` | has a stake in | `domain:domain-participants:role-and-contribution` | `domain:intentions:intended-outcome` | The role has an evidenced interest in pursuing or benefiting from the desired effect within the stated scope; interest alone establishes neither authority nor responsibility for achieving it. | Zero or more independently supported claims. | same-perspective | forbidden |
| `domain:is-concerned-with-concept` | is concerned with | `domain:domain-participants:role-and-contribution` | `domain:domain-concepts:concept-definition` | The concept is materially relevant to the role's contribution or interest as stated in context; relevance establishes neither ownership nor every indirectly reachable concern. | Zero or more independently supported claims. | same-perspective | forbidden |

All predicates use the [package relationship
rules](../discovery-and-review.md#relationships): one directed claim, nonempty
context, evidence bound to the recorded source basis, and examined endpoints.
Zero outgoing claims are structurally permitted; the shared relationship rules
still require examination of applicable connections and explicit incomplete
coverage for unresolved correspondence. Predicate cycles are forbidden. Reverse
navigation uses an existing claim; no duplicate inverse or composed claim is authored.

When an endpoint meaning, its applicability, or supporting source changes,
reconsider each affected claim and its consumers; retain, narrow, revise, or
withdraw the claim on that basis.

| Content reference | Source | Target | Meaning and constraint |
| --- | --- | --- | --- |
| `references` | Every local Aspect. | An Aspect in this area or a declared upstream area. | Consume its meaning without copying it or asserting an undeclared predicate. |

### Predicate Examples and Maintenance

These hypothetical contrasts illustrate the declared meanings. Establish their
premises from the source of the system being modeled before authoring a claim.

| Example | Valid | Invalid | Guidance |
| --- | --- | --- | --- |
| `domain:is-refined-by-intention` | Appointment scheduling supplies the calendar and beneficiary scope for the more specific intention to preserve exclusive scheduled occupancy of a room. | Treat the organizing purpose as a specific intention, or infer that grouping an intention under a purpose establishes its achievement. | Reconsider this claim when the organizing scope or the specific effect changes. |
| `domain:builds-upon` | A room reservation assigns a room for a time interval. Record a claim to the room for the space reserved and another to the interval for the period of occupancy. A recurring reservation also uses a recurrence rule to define the later intervals. | Link the room to the interval merely because both occur in a reservation, or add a direct claim solely because a path exists through another concept. | Recheck incoming and outgoing claims when either definition, the applicable form, or its evidence changes. Preserve independent concepts when examination finds no direct dependency. |
| `domain:contributes-to-intent` | Checking a requested interval for overlaps contributes to avoiding conflicting room reservations within one calendar. | Treat an overlap check as sufficient to ensure exclusive physical use of the room. | Reconsider this claim when the capability result or the conditions supporting its contribution change. |
| `domain:requires-capability` | A scheduling clerk needs the system to reserve a room for a requested interval so the clerk can confirm the booking. | Infer that an auditor needs to reserve rooms because it receives booking records. | Reconsider this claim when the role’s purpose or the ability it needs changes. |
| `domain:concerns-concept` | The reservation capability creates a reservation occurrence for a room and time interval within the stated calendar. The intention to preserve exclusive occupancy concerns the room and reservation concepts under that same scope. | Connect reservation creation to an attendance record without evidence that it creates or uses one. | Reconsider this claim when capability inputs, results, or the intention's subjects and applicability change. |
| `domain:protects-intent` | A rule prohibiting overlapping accepted reservations protects exclusive scheduled occupancy against competing bookings in the stated calendar. | Claim the rule guarantees exclusive occupancy across independent calendars or establishes enforcement by itself. | Reconsider this claim when a guard, exception, or bypass changes the protection actually observed. |
| `domain:applies-to` | A maximum-duration rule applies to reservations for a particular venue. A separate eligibility rule can apply to the scheduling clerk role under its stated conditions. | Apply the venue rule to every reservation in every organization, or target a source class merely because its name includes reservation. | Reconsider this claim when the rule condition, exception, or target scope changes. |
| `domain:has-stake-in-intention` | A scheduling clerk seeks a conflict-free reservation outcome when submitting a booking; the inspected interaction supports that inferred interest. | Assign authority to override conflicts merely because the clerk benefits from a booking, or infer a stake from every capability reachable through a call. | Reconsider this claim when the role's contribution, benefit, or desired effect changes. |
| `domain:is-concerned-with-concept` | A scheduling clerk supplies and reviews reservation details in the examined booking interaction. | Infer that the clerk owns every reservation or is concerned with an unrelated payroll concept because the same application stores both. | Reconsider this claim when the role's interaction with the concept changes. |

## Dependencies and Unresolved Knowledge

This area consumes no other Semantic Area. Source evidence may establish a
realized rule or support an inferred purpose; it cannot confer Human approval.
Missing domain correspondence remains a qualified gap at the consuming subject.

The manifest fixes the accepted upstream releases. Apply the shared source-basis
rules when judging examination and completion. Keep discovered
contradictions visible. A gap does not waive required structural integrity, and
an evidence link does not settle truth or authority.
