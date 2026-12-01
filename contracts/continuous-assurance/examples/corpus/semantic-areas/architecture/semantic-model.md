# Architecture Semantic Model

## Purpose and Scope

This bounded model describes responsibility boundaries and the architectural
choices that govern them. Subsystem internals and complete interface protocols
belong to more detailed models. The examples describe a fictional queue system.

## Competency Questions

| Question | Concepts and relationships used to answer it |
| --- | --- |
| Who owns a responsibility? | Subsystem and its Responsibility Allocation. |
| Where does that subsystem's responsibility end? | Boundary and its explicit exclusions. |
| Which choice governs an allocation? | Decision and `architecture:governs`. |
| Which decision replaces an earlier choice? | Decision and `architecture:superseded-by`. |

## Facet Kinds

| Facet kind | Section | Modeling concern | Facet boundary |
| --- | --- | --- | --- |
| `architecture:subsystem` | Subsystems | Responsibility owners and their boundaries. | One subsystem; its internal implementation is outside this model. |
| `architecture:decision` | Decisions | Choices, rationale, and replacement. | One independently justified choice; review approval is a separate concern. |

## Subsystems

| Aspect kind | Meaning | Multiplicity |
| --- | --- | --- |
| `architecture:subsystem:boundary` | The responsibilities inside and outside one subsystem. | Exactly one. |
| `architecture:subsystem:responsibility-allocation` | Responsibilities and required outcomes assigned to the containing subsystem. | Exactly one. |

## Decisions

| Aspect kind | Meaning | Multiplicity |
| --- | --- | --- |
| `architecture:decision:choice` | One choice that can be justified and replaced independently. | Exactly one. |

## Value Definitions

### architecture:decision-disposition

This set describes adoption of a choice. It establishes neither implementation,
correctness, nor corpus review approval. An unknown disposition is a modeling gap.

| Value | Meaning |
| --- | --- |
| `"candidate"` | Proposed but not adopted. |
| `"adopted"` | Selected for the modeled architecture. |
| `"superseded"` | Previously adopted and replaced by another Decision. |

## Relationships

| Predicate | Label | Source kind | Target kind | Meaning | Outgoing count | Scope | Cycles |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `architecture:governs` | Governs | `architecture:decision:choice` | `architecture:subsystem:responsibility-allocation` | The choice constrains how the responsibility is fulfilled. | Zero or more. | same-perspective | forbidden |
| `architecture:superseded-by` | Superseded by | `architecture:decision:choice` | `architecture:decision:choice` | The target replaces the source choice. | Exactly one for a superseded source; zero otherwise. | same-perspective | forbidden |

A replacement has been adopted; it can itself later be superseded. A candidate
cannot replace an adopted choice. These claims are unconditional (`conditions`
is empty). Replacing a Decision requires reviewing the allocations it governs;
changing a Boundary requires reviewing that subsystem's allocations.

## Dependencies and Unresolved Knowledge

Architecture consumes the State and Transition concepts from
[Domain](../domain/semantic-model.md). Its subsystem
responsibilities and choices explain how the modeled system supports that
lifecycle behavior. Domain owns the behavior's meaning;
Architecture owns its allocation and design choices. The manifest declares
this dependency in the consuming-to-upstream direction.

Changes to consumed States or Transitions require reviewing the affected
responsibility allocations and choices. This bounded example records the area
and Perspective dependencies without defining a cross-area Relationship Claim
predicate.

Authors attach supporting evidence or leave an explicit evidence gap. Empty
evidence is permitted in this illustrative model, but required content must
be known before a Facet is complete. Observed behavior, inferred boundaries,
and intended choices must remain distinguishable in the explanation and review.
