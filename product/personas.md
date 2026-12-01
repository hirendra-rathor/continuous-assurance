# Continuous Assurance Personas

## Purpose And Authority

This document defines the actors, roles, personas, and shared information needs
that Continuous Assurance product capabilities and software-system
specifications must serve. It is the authoritative specification for the product-wide
persona model. Perspective methodologies specialize these personas through
their own competency questions or information needs; they do not redefine the
actor kinds, roles, persona composition, or authority rules established here.

The linked Mermaid files are derived visual review surfaces. When a diagram and
this document disagree, this document governs and the diagram must be
reconciled.

## Participant Model

The participant model separates who is acting from the responsibility the actor
currently performs. The same role can be performed by a Human or an Assistant
without assuming that the two actor kinds require the same presentation or
possess the same authority.

| Term | Meaning |
| --- | --- |
| **Actor** | A concrete participant in specification, review, implementation, or related product work. |
| **Actor kind** | The category of an actor: **Human** or **Assistant**. |
| **Role** | The responsibility the actor presently performs: **Domain Modeler**, **Reviewer**, or **Implementer**. |
| **Persona** | One actor kind considered in one role, such as Human Reviewer or Assistant Implementer. A persona characterizes capabilities, constraints, and information needs; it is not a separate actor. |
| **Role assignment** | The association of a role with a concrete actor, including its scope, authority, decision rights, and any independence requirement. |
| **Role enactment** | The actor's performance of an assigned role during a bounded activity. |

The familiar term *coding assistant* may be used conversationally for an
Assistant enacting the Implementer role. **Assistant Implementer** remains the
canonical persona name because implementation includes specification
traceability, change analysis, and verification rather than code production
alone.

## Persona Composition

The product recognizes the complete Cartesian product of the two actor kinds
and three roles:

```text
{Human, Assistant} × {Domain Modeler, Reviewer, Implementer}
```

| Actor kind / role | Domain Modeler | Reviewer | Implementer |
| --- | --- | --- | --- |
| **Human** | Human Domain Modeler | Human Reviewer | Human Implementer |
| **Assistant** | Assistant Domain Modeler | Assistant Reviewer | Assistant Implementer |

The actor kind and role remain separately meaningful even though each cell has
a stable persona name. Product requirements apply to all six personas unless a
requirement explicitly narrows its consumer boundary.

## How Information Needs Compose

The three levels contribute different parts of an information need:

- **Actor kind** determines how information must be organized, presented, and
  navigated.
- **Role** determines the work to be performed and therefore the semantic
  content required.
- **Persona** combines the two into a concrete information experience.

Personas consume views over the same canonical body of product or
software-system knowledge for the work in scope. They do not own separate
descriptions of the system. A persona view may change selection, order,
emphasis, abstraction, or presentation, but it must not establish a competing
definition or hide material disagreement, uncertainty, or omitted coverage.

## Actor-Kind Information Needs

**Mind map:**
[`actor-information-needs.mmd`](actor-information-needs.mmd)

### Human

A Human needs progressive disclosure, stable terminology, concise rationale,
representative scenarios, and visible relationships among concepts. Decisions,
alternatives, uncertainty, and consequences must be explicit. The presentation
must reduce the context the Human has to retain in working memory while
preserving access to the detail needed for a consequential decision.

### Assistant

An Assistant needs structured, addressable concepts; explicit identities and
relationship meanings; precise definitions; and stable references among
requirements, specifications, source, and verification evidence. Assumptions,
unknowns, provenance, applicability, and authority boundaries must be explicit
enough that a later enactment can reuse the accepted knowledge rather than
reconstruct it probabilistically.

These needs primarily concern representation and navigation. They do not imply
that Humans and Assistants receive different underlying system truths.

## Role Responsibilities And Information Needs

**Mind map:**
[`role-information-needs.mmd`](role-information-needs.mmd)

### Domain Modeler

The Domain Modeler translates real-world concerns into authoritative system
intent. The role establishes relevant domain phenomena, desired outcomes,
participant authority, constraints, hazards, policies, assumptions,
unacceptable outcomes, and tolerated trade-offs. It may establish a mechanism
when that mechanism is part of the required behavior rather than a delegated
realization choice.

The role needs:

- the real-world participants, processes, environmental constraints, and
  failure conditions that bound the system;
- the desired outcomes and their business or operational significance;
- the assumptions and representative situations that qualify each outcome;
- hazards, obligations, prohibited outcomes, alternatives, and tolerated
  trade-offs; and
- accepted decisions, unresolved questions, delegated decisions, and excluded
  scope.

### Reviewer

The Reviewer determines whether specifications and available evidence justify
the claims made about the system and whether a proposed change preserves those
claims. The review follows each claim through its canonical owner, downstream
refinements, realization, and verification without transferring authority
among those perspectives.

The role needs:

- the claim under review, its canonical owner, why it matters, and the
  conditions under which it is expected to hold;
- the responsibility assignments, contracts, state meanings, subsystem mechanisms,
  assumptions, and invariants on which the claim depends;
- representative success, failure, recovery, concurrency, and limitation
  situations;
- implementation and verification evidence, including known coverage gaps;
  and
- the proposed change's effect on the reasoning chain, remaining uncertainty,
  and residual risk.

### Implementer

The Implementer realizes accepted specifications in software, maintains
traceability between specification claims and implementation evidence, and
returns missing or contradictory decisions to their canonical owner rather
than resolving them silently in code.

The role needs:

- accepted outcomes, responsibilities, authority boundaries, constraints, and
  applicability conditions;
- the architecture owner, permitted dependencies, and runtime placement for
  the affected capability;
- applicable boundary contracts, state semantics, subsystem mechanisms, and
  invariants;
- lifecycle, concurrency, retry, failure, recovery, and compatibility
  behavior;
- relevant source, configuration, schema, deployment, and test locations; and
- the evidence and acceptance conditions that the implementation must satisfy,
  together with unresolved decisions that block realization.

## Persona Information Needs

| Persona | Distinctive emphasis |
| --- | --- |
| **Human Domain Modeler** | A decision-oriented view of outcomes, situations, assumptions, policies, alternatives, trade-offs, and consequences. Realization detail appears when it can change a domain decision. |
| **Assistant Domain Modeler** | A structured, source-aware domain model with explicit terminology, identities, relationships, evidence, assumptions, contradictions, and decision boundaries. Proposals remain distinct from accepted decisions. |
| **Human Reviewer** | A navigable explanatory chain from a claim and its rationale through responsibility assignments, contracts, design, realization, and evidence. Representative situations and a focused change-impact summary reduce reconstruction work. |
| **Assistant Reviewer** | An addressable model of the accepted review scope for repeatable consistency and impact analysis, with stable identities, typed dependencies, provenance, implementation anchors, verification evidence, limitations, and change deltas. |
| **Human Implementer** | A bounded implementation view with accepted intent, ownership, contracts, lifecycle and failure explanations, examples, source locations, and acceptance conditions, without requiring the entire Corpus in working memory. |
| **Assistant Implementer** | Precise identities, relationships, preconditions, state meanings, invariants, contracts, implementation anchors, validation expectations, and constraints on change. Missing decisions and ambiguities remain explicit rather than being silently inferred. |

## Role Assignment, Decision Authority, And Independence

The persona determines what information experience supports the work. The role
assignment determines what a concrete actor may decide, accept, or change.
Actor kind, role enactment, or access to information does not independently
confer authority.

An actor may enact different roles over time, but each assignment must make the
change in scope and authority explicit. When acceptance is reserved for a
Human, an Assistant Domain Modeler may analyze the domain and propose a decision
without accepting it. When independent review is required, an actor reviewing
its own implementation does not satisfy that requirement merely because it
enacts the Reviewer role after enacting the Implementer role.

## Perspective Specialization

Each specification perspective defines the questions or information needs its
artifacts must answer for these personas while preserving the shared identities
and authority rules.
