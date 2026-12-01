# Subsystem Interfaces Semantic Model

## Purpose and Scope

Subsystem Interfaces retains meaningful boundaries between participants, their
endpoint roles, and exchanges with supported meaning, direction, and source
correspondence. Retain communication meaning and participant roles without
reconstructing the receiver’s downstream behavior. A call within one process can
cross such a boundary. The area
does not require full message schemas, delivery protocols, correlation state
machines, version negotiation, or failure and recovery reconstruction.

Each Facet identifies one subject and contains exactly one of every Aspect kind
declared for it. Required Aspects explain source-supported knowledge; unfinished
subjects remain explicit in construction records. An empty heading or missing
edge is not a disposition. Apply the [discovery
basis](../discovery-and-review.md) to bound investigation and qualify retained
claims.

## Competency Questions

| Question | Concepts and relationships used to answer it |
| --- | --- |
| Which boundary is crossed, and which participants supply and use its service or information? | Interfaces: interface definition. |
| What is communicated across an interface, in which direction, and where is that exchange represented? | Exchanges: meaning, direction, and source correspondence. |

## Facet Kinds

| Facet kind | Section | Modeling concern | Facet boundary |
| --- | --- | --- | --- |
| `subsystem-interfaces:interfaces` | Interfaces | Which boundary is crossed, and which participants supply and use its service or information? | One independently meaningful boundary contract or surface with coherent endpoint roles. A source file or transport alone does not define it. |
| `subsystem-interfaces:exchanges` | Exchanges | What is communicated across an interface, in which direction, and where is that exchange represented? | One exchange meaning or coherent family under one interface. Split when direction, information meaning, or independently useful endpoints differ; a conditional variant alone need not create another exchange. |

## Interfaces

| Aspect kind | Meaning | Multiplicity |
| --- | --- | --- |
| `subsystem-interfaces:interfaces:interface-definition` | The interface boundary and endpoint roles establish who supplies and who uses the offered work or information, without asserting a complete protocol. | Exactly one per subject Facet. |

## Exchanges

| Aspect kind | Meaning | Multiplicity |
| --- | --- | --- |
| `subsystem-interfaces:exchanges:exchange-behavior` | The exchange identifies the work or information crossing the boundary, its direction, and useful source correspondence. Conditions distinguish exchange meanings or qualify connections when needed. | Exactly one per subject Facet. |

## Value Definitions

### subsystem-interfaces:interface-kind

Select the most specific contract that the consumer uses at this boundary.
The same protocol can carry several kinds of interface. For example, HTTP
can carry a GraphQL query or an RPC method invocation.

| Value | Meaning |
| --- | --- |
| `"API"` | The caller requests an operation offered by the provider's language-level contract. The provider can be an object supplied to the caller. |
| `"callback"` | The caller exposes a point in its operation where another party can supply behavior. When the caller reaches that point, it invokes the supplied function or handler with the agreed arguments. |
| `"command line"` | A caller supplies commands and arguments to a command entry. |
| `"RPC"` | A client invokes a named remote procedure through its method contract. |
| `"HTTP API"` | A caller uses an HTTP endpoint whose contract has no more specific supported form in this set. |
| `"REST-style HTTP API"` | The HTTP contract addresses resources and uses HTTP operations to inspect or change them. |
| `"GraphQL"` | A client selects fields or invokes operations against a GraphQL schema. |
| `"messaging"` | Senders and receivers interact by publishing, subscribing to, sending, or consuming messages through a channel. |

### subsystem-interfaces:process-locality

Record the supported crossings. When the same interface has both arrangements,
identify the applicable callers in the boundary account. Omit locality when
the source leaves placement unresolved.

| Value | Meaning |
| --- | --- |
| `"in-process"` | Both ends of the examined interaction execute in the same process. |
| `"cross-process"` | The interaction crosses a process boundary, on the same machine or across machines. |

## Relationships

| Predicate | Label | Source kind | Target kind | Meaning | Outgoing count | Scope | Cycles |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `subsystem-interfaces:binds-provider` | is provided by | `subsystem-interfaces:interfaces:interface-definition` | `architecture:architectural-participants:role-and-scope` | The target participant supplies the interface work or information in the role and scope stated by context; this does not establish every exchange implementation. | Zero or more independently supported claims. | cross-perspective | forbidden |
| `subsystem-interfaces:binds-consumer` | is consumed by | `subsystem-interfaces:interfaces:interface-definition` | `architecture:architectural-participants:role-and-scope` | The target participant uses the interface work or information in the role and scope stated by context; this does not imply authority or successful execution. | Zero or more independently supported claims. | cross-perspective | forbidden |
| `subsystem-interfaces:uses-interface` | uses | `subsystem-interfaces:exchanges:exchange-behavior` | `subsystem-interfaces:interfaces:interface-definition` | The exchange communicates through the stated interface and uses its endpoint roles; a missing binding remains a gap, not an invented interface. | Zero or one distinct interface; unresolved correspondence stays explicit. | same-perspective | forbidden |
| `subsystem-interfaces:carries-concept` | carries | `subsystem-interfaces:exchanges:exchange-behavior` | `domain:domain-concepts:concept-definition` | The exchange communicates information about the identified domain concept in the stated role and direction; it does not transfer ownership of its meaning. | Zero or more independently supported claims. | cross-perspective | forbidden |
| `subsystem-interfaces:carries-state` | carries | `subsystem-interfaces:exchanges:exchange-behavior` | `state-management:state-elements:state-definition` | The exchange communicates the specified state information under the conditions stated in context; it does not imply that all state is exposed or that a write occurred. | Zero or more independently supported claims. | cross-perspective | forbidden |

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
| `subsystem-interfaces:binds-provider` | A pricing participant supplies the rate-lookup work offered at an inspected pricing interface. | Bind a requester as provider merely because it sends the lookup arguments. | Reconsider this claim when the supplied interface work or participant binding changes. |
| `subsystem-interfaces:binds-consumer` | An event dispatcher consumes a subscriber's notification handling work while sending the event arguments to that subscriber. | Assume the consumer must receive the data or provide the callback implementation. | Reconsider this claim when the consuming role or participant correspondence changes. |
| `subsystem-interfaces:uses-interface` | A rate query and its answer cross the identified pricing interface as one bounded exchange. | Bind the same exchange occurrence to two independent pricing boundaries because their parameter names match. | Reconsider this claim when the crossing or exchange meaning changes. |
| `subsystem-interfaces:carries-concept` | A quote request communicates a product identity and requested quantity, with those portions named in context. | Infer that the request communicates a completed purchase merely because it names a product. | Reconsider this claim when the communicated information or concept identity changes. |
| `subsystem-interfaces:carries-state` | A progress notification communicates the inspected completion count from one job's recorded status. | Claim that receiving the notification transfers the complete job state or establishes durable storage. | Reconsider this claim when the payload or represented state scope changes. |

## Dependencies and Unresolved Knowledge

Domain owns referenced concepts; Architecture owns participant
identities and responsibilities; State Management owns referenced state meaning
and any scope needed for a retained connection. Reconsider endpoint bindings,
exchange interpretation, and carried-state correspondence when those meanings
change. The provider and
consumer bindings support derived architectural communication views. No reverse
Architecture dependency is authored, and an interface binding does not create a
new architectural participant.

The manifest fixes the accepted upstream releases. Apply the shared source-basis
rules when judging examination and completion. Keep discovered
contradictions visible. A gap does not waive required structural integrity, and
an evidence link does not settle truth or authority.
