# Subsystem Design Semantic Model

## Purpose and Scope

Subsystem Design retains components that implement or supply a local
responsibility, the useful work they offer, their correspondence to source,
and meaningful configuration controls. It connects
those subjects directly to architecture responsibilities, domain capabilities,
state, and interface exchanges without requiring assemblies, mechanisms, or
dependency subjects as intermediaries. Complete algorithms, lifecycle models,
protocol realizations, and failure/recovery analyses remain outside this modeler's
required scope. Identify capabilities through useful offered work rather than
configuration variants or every path. Configuration accounts retain the setting,
its behavioral use, and its consumers without a default or precedence analysis.

Each Facet identifies one subject and contains exactly one of every Aspect kind
declared for it. Required Aspects explain source-supported knowledge; unfinished
subjects remain explicit in construction records. An empty heading or missing
edge is not a disposition. Apply the [discovery
basis](../discovery-and-review.md) to bound investigation and qualify retained
claims.

## Competency Questions

| Question | Concepts and relationships used to answer it |
| --- | --- |
| Who performs this local job, who supplies its implementation, and where can it be examined? | Components: role and implementation. |
| What work can a consumer request, and where is that work implemented? | Local capabilities: recognizable offered work and implementation correspondence. |
| Which setting changes behavior, where is it used, and within what examined scope? | Configuration controls: configuration description. |

## Facet Kinds

| Facet kind | Section | Modeling concern | Facet boundary |
| --- | --- | --- | --- |
| `subsystem-design:components` | Components | Who performs this local job, who supplies its implementation, and where can it be examined? | One independently useful implementation responsibility. An external dependency covers the contribution consumed at its boundary. |
| `subsystem-design:local-capabilities` | Local capabilities | What work can a consumer request, and where is that work implemented? | One useful local unit of offered work with a bounded result and implementation correspondence. Several operations may offer the same capability; similar names need not do so. |
| `subsystem-design:configuration-controls` | Configuration controls | Which setting changes behavior, where is it used, and within what examined scope? | One meaningful setting or coupled group with a coherent interpretation and use. File boundaries and every constant do not create controls. |

## Components

| Aspect kind | Meaning | Multiplicity |
| --- | --- | --- |
| `subsystem-design:components:role-and-implementation` | The role kind identifies who supplies the local responsibility. The account explains when the component performs it, what it achieves, and where that contribution is realized or consumed. | Exactly one per subject Facet. |

## Local capabilities

| Aspect kind | Meaning | Multiplicity |
| --- | --- | --- |
| `subsystem-design:local-capabilities:capability-description` | The local capability identifies useful offered work, its basic result, and source correspondence. Scope is retained only where it distinguishes the work or a relationship. | Exactly one per subject Facet. |

## Configuration controls

| Aspect kind | Meaning | Multiplicity |
| --- | --- | --- |
| `subsystem-design:configuration-controls:configuration-description` | The control identifies a setting, the behavior it changes, and its consumers without requiring default, precedence, conversion, or validation analysis. | Exactly one per subject Facet. |

## Value Definitions

### subsystem-design:component-role

Classify this responsibility relative to the modeled implementation. A local
adapter and the external service it uses can run in the same process.

| Value | Meaning |
| --- | --- |
| `"internal"` | The modeled system implements this responsibility. |
| `"external dependency"` | A separately supplied implementation performs identifiable work that the modeled system relies on. Its consumed behavior is evidenced at a use, binding, or specialization site. |

## Relationships

| Predicate | Label | Source kind | Target kind | Meaning | Outgoing count | Scope | Cycles |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `subsystem-design:belongs-to-participant` | belongs to | `subsystem-design:components:role-and-implementation` | `architecture:architectural-participants:role-and-scope` | The local component belongs within the target responsibility boundary in the stated scope; this is not a runtime-hosting claim. | Zero or more independently supported claims. | cross-perspective | forbidden |
| `subsystem-design:offers-capability` | offers | `subsystem-design:components:role-and-implementation` | `subsystem-design:local-capabilities:capability-description` | The component offers the named local work within the stated conditions; the connection does not assign all callee responsibilities to it. | Zero or more independently supported claims. | same-perspective | forbidden |
| `subsystem-design:contributes-to-required-capability` | contributes to | `subsystem-design:local-capabilities:capability-description` | `domain:required-capabilities:capability-description` | The local work contributes the stated outcome to the domain ability without establishing complete satisfaction. | Zero or more independently supported claims. | cross-perspective | forbidden |
| `subsystem-design:uses-state` | uses | `subsystem-design:local-capabilities:capability-description` | `state-management:state-elements:state-definition` | The local work reads, changes, or relies on the state as stated in context; state meaning and authority remain with their owner. | Zero or more independently supported claims. | cross-perspective | forbidden |
| `subsystem-design:participates-in-exchange` | participates in | `subsystem-design:local-capabilities:capability-description` | `subsystem-interfaces:exchanges:exchange-behavior` | The local capability’s examined implementation contributes to the stated leg or role of the exchange; this does not assert full implementation, protocol coverage, or successful execution. | Zero or more independently supported claims. | cross-perspective | forbidden |
| `subsystem-design:used-by-component` | is used by | `subsystem-design:configuration-controls:configuration-description` | `subsystem-design:components:role-and-implementation` | The component reads or receives the control for the stated use; this establishes neither all uses nor value validation. | Zero or more independently supported claims. | same-perspective | forbidden |
| `subsystem-design:qualifies-capability` | qualifies | `subsystem-design:configuration-controls:configuration-description` | `subsystem-design:local-capabilities:capability-description` | The control changes the stated condition or result of the local work within the examined scope. | Zero or more independently supported claims. | same-perspective | forbidden |
| `subsystem-design:maintains-state` | maintains | `subsystem-design:components:role-and-implementation` | `state-management:state-elements:state-definition` | The component performs the stated creation, update, retention, or derivation responsibility for the state; reading it or calling its maintainer alone establishes no maintenance ownership. | Zero or more independently supported claims. | cross-perspective | forbidden |
| `subsystem-design:part-of` | is part of | `subsystem-design:components:role-and-implementation` | `subsystem-design:components:role-and-implementation` | The source component is a direct part of the target component's implementation. The claim identifies the responsibility it contributes and, for composition, the construction or binding that makes it part of the whole. | Zero or more independently supported claims. | same-perspective | forbidden |
| `subsystem-design:specializes` | specializes | `subsystem-design:components:role-and-implementation` | `subsystem-design:components:role-and-implementation` | The source inherits and refines the target's behavior. The claim identifies the inherited contract and the consequential refinement. | Zero or more independently supported claims. | same-perspective | forbidden |
| `subsystem-design:delegates-to` | delegates to | `subsystem-design:components:role-and-implementation` | `subsystem-design:components:role-and-implementation` | The source requests a named portion of its work from the target, which performs it. Independently evidenced delegation can run in both directions. | Zero or more independently supported claims. | same-perspective | allowed |

All predicates use the [package relationship
rules](../discovery-and-review.md#relationships): one directed claim, nonempty
context, evidence bound to the recorded source basis, and examined endpoints.
Zero outgoing claims are structurally permitted; the shared relationship rules
still require examination of applicable connections and explicit incomplete
coverage for unresolved correspondence. The table defines cycle rules. Reverse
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
| `subsystem-design:belongs-to-participant` | A token-index component performs the lookup job within the search participant's responsibility boundary. | Place the index under a user-interface participant solely because that participant calls search. | Reconsider this claim when component responsibility or participant composition changes. |
| `subsystem-design:offers-capability` | A token index offers lookup of indexed document identifiers under its stated matching conditions. | Assign every capability of the storage engine to the index merely because it uses that engine. | Reconsider this claim when the offered work or its implementing responsibility changes. |
| `subsystem-design:contributes-to-required-capability` | Local token lookup contributes candidate document identifiers to the domain search capability. | Treat candidate lookup as complete satisfaction of result ranking and presentation. | Reconsider this claim when the local result or required outcome changes. |
| `subsystem-design:uses-state` | Token lookup reads the inspected posting lists for the selected index occurrence. | Infer a state dependency solely because a field and operation share a source file. | Reconsider this claim when the read, write, or state meaning changes. |
| `subsystem-design:participates-in-exchange` | An inspected lookup entry point supplies candidate identifiers for the search response leg; context limits the claim to that contribution. | Infer complete request parsing, response delivery, or successful execution from that entry point. | Reconsider this claim when dispatch or implementation changes the examined contribution. |
| `subsystem-design:used-by-component` | A batch size control is read by an indexing component when dividing input into work batches. | Connect the control to a display component that neither reads nor receives it. | Reconsider this claim when the setting binding or consuming use changes. |
| `subsystem-design:qualifies-capability` | The inspected batch size control changes how much input an indexing call processes before returning its bounded progress result. | Infer that every accepted setting has been validated or that the control changes unrelated lookup behavior. | Reconsider this claim when the default, guard, or behavioral effect changes. |
| `subsystem-design:maintains-state` | The token-index component constructs and replaces posting lists for the selected index occurrence; context identifies that maintenance responsibility. | Assign maintenance to a display component that only reads search results, or infer architectural ownership by composing this claim with component membership. | Reconsider this claim when mutation, retention, or derivation responsibility changes. |
| `subsystem-design:part-of` | A compiler constructs a parser as its syntax-analysis stage. The parser is part of the compiler. | Infer that a shared error reporter belongs to every component that calls it. | Describe the part's role and the evidence of membership. Reverse navigation finds the compiler's parts from the same claims. |
| `subsystem-design:specializes` | A dialect parser inherits a base parser's expression rules and overrides how it reads operators. | Attribute that inheritance to the entire compiler. | Keep a symbol-level override in the implementation mapping when it applies to only one part of a broader component. |
| `subsystem-design:delegates-to` | An index builder asks a tokenizer to split a document before indexing its terms. | Infer delegated tokenization solely from an import. | Identify the work performed by the target and what the caller contributes. |

## Dependencies and Unresolved Knowledge

Domain owns capabilities and rules; Architecture owns participant
responsibility; State Management owns state meaning; Subsystem Interfaces owns
boundaries and exchanges. These direct dependencies remain explicit even where a
transitive path exists. Reconsider consumed claims when their meaning or
applicability changes. Missing allocation or correspondence stays qualified
without forcing a full upstream reconstruction.

The manifest fixes the accepted upstream releases. Apply the shared source-basis
rules when judging examination and completion. Keep discovered
contradictions visible. A gap does not waive required structural integrity, and
an evidence link does not settle truth or authority.
