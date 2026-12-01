# State Management Semantic Model

## Purpose and Scope

State Management retains maintained or derived state useful at the level of
subsystem responsibilities and interfaces: its meaning, purpose, coarse shape,
and state implementation. A state subject may be a collection, record, resource,
or condition; individual fields and variables need no separate Facet unless
their meaning and relationships are independently useful at this level. Domain
concepts remain upstream meanings; architecture participants remain the owners
of their general responsibilities. This area does not require a complete
transition system, authority allocation, persistence mechanism, synchronization
protocol, or recovery model.

Each Facet identifies one subject and contains exactly one of every Aspect kind
declared for it. Required Aspects explain source-supported knowledge; unfinished
subjects remain explicit in construction records. An empty heading or missing
edge is not a disposition. Apply the [discovery
basis](../discovery-and-review.md) to bound investigation and qualify retained
claims.

## Competency Questions

| Question | Concepts and relationships used to answer it |
| --- | --- |
| What does this state mean, what is its coarse shape, and where is it represented and used? | State elements: state definition, state implementation. |

## Facet Kinds

| Facet kind | Section | Modeling concern | Facet boundary |
| --- | --- | --- | --- |
| `state-management:state-elements` | State elements | What does this state mean, what is its coarse shape, and where is it represented and used? | One state subject independently useful for understanding subsystem responsibilities or interfaces. Several representations may describe it; its coarse shape does not enumerate occurrence keys or every field. |

## State elements

| Aspect kind | Meaning | Multiplicity |
| --- | --- | --- |
| `state-management:state-elements:state-definition` | The state meaning and purpose identify the information, resource, or condition used by the system. Scope distinguishes subjects or connections when needed. | Exactly one per subject Facet. |
| `state-management:state-elements:state-implementation` | Each logical structure is paired with its inspected representation. A separate operations field identifies the work that creates, changes, derives or reads the state. | Exactly one per subject Facet. |

## Value Definitions

This area declares no controlled value sets. Subject names and explanations use
open vocabulary under the shared [source-basis rules](../discovery-and-review.md#source-basis-and-unfinished-knowledge).

## Relationships

| Predicate | Label | Source kind | Target kind | Meaning | Outgoing count | Scope | Cycles |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `state-management:represents-concept` | represents | `state-management:state-elements:state-definition` | `domain:domain-concepts:concept-definition` | The state represents the stated portion of the domain concept at the scope stated in context; it does not redefine domain identity. | Zero or more independently supported claims. | cross-perspective | forbidden |
| `state-management:maintained-by` | is maintained by | `state-management:state-elements:state-implementation` | `architecture:architectural-participants:role-and-scope` | The participant performs the examined maintenance operations on this state; this does not establish exclusive ownership or decision authority. | Zero or more independently supported claims. | cross-perspective | forbidden |
| `state-management:used-by-participant` | is used by | `state-management:state-elements:state-implementation` | `architecture:architectural-participants:role-and-scope` | The participant uses or observes the state in the stated way; access alone does not establish maintenance responsibility or authority. | Zero or more independently supported claims. | cross-perspective | forbidden |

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
| `state-management:represents-concept` | A registry's inspected lease record represents a resource lease tracked by that registry. | Treat a pending lease request as a granted resource lease merely because both name the same resource. | Reconsider this claim when the state meaning, the represented domain meaning, or the scope needed for their correspondence changes. |
| `state-management:maintained-by` | A lease management participant performs the inspected expiry update on the retained lease record. | Infer exclusive authority over every lease mutation from that one update path. | Reconsider this claim when a writer or maintenance operation changes. |
| `state-management:used-by-participant` | A work dispatch participant reads the retained lease expiry before assigning a job. | Infer lease-maintenance responsibility from that read alone. | Reconsider this claim when a read path or the interpretation of the state changes. |

## Dependencies and Unresolved Knowledge

Domain supplies consumed concept and rule meanings. Architecture
supplies the participants that use or maintain state. Reconsider state
correspondence and any scope needed to identify the subject or its connections
when those upstream meanings change, even if their identities are unchanged.
A representation or operation can be described
before all upstream correspondence is resolved; retain the missing identity or
responsibility as a qualified gap.

The manifest fixes the accepted upstream releases. Apply the shared source-basis
rules when judging examination and completion. Keep discovered
contradictions visible. A gap does not waive required structural integrity, and
an evidence link does not settle truth or authority.
