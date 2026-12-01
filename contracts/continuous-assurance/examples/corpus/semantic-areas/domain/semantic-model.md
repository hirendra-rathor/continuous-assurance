# Domain Semantic Model

## Purpose and Scope

This bounded model describes a logical lifecycle: its states, completion, and
permitted changes. It supports reasoning about domain behavior independently
of implementation mechanisms. The example describes a fictional work lifecycle.

## Competency Questions

| Question | Concepts and relationships used to answer it |
| --- | --- |
| Which states can work occupy? | States in its Lifecycle. |
| Which states complete the lifecycle? | Each State's terminal property. |
| What enables a change, and where does it lead? | Transition, its trigger, and its source and target States. |
| Which changes need review after a State changes? | Transitions that reference that State. |

## Facet Kinds

| Facet kind | Section | Modeling concern | Facet boundary |
| --- | --- | --- | --- |
| `domain:lifecycle` | Lifecycles | Logical states and permitted changes. | One lifecycle; its states and transitions do not belong to another lifecycle. |

## Lifecycles

| Aspect kind | Meaning | Multiplicity |
| --- | --- | --- |
| `domain:lifecycle:state` | One distinguishable condition in the lifecycle. | Exactly one. |
| `domain:lifecycle:transition` | One permitted change enabled by an event. | Zero or one. |

A Transition preserves source-to-target direction. It cannot leave a terminal
State or connect different Lifecycles. A lifecycle may contain cycles among
nonterminal States.

## Value Definitions

This model has no closed string value sets. `terminal` is a native boolean;
an unknown value or the string `"false"` is not a boolean.

## Relationships

| Content reference | Source | Target | Meaning and constraint |
| --- | --- | --- | --- |
| `from` | Transition | State | Starting State in the same Lifecycle; it must be nonterminal. |
| `to` | Transition | State | Resulting State in the same Lifecycle. |

These references belong to Transition content and declare no additional
Relationship Claims. Changing a State requires reviewing its referencing
Transitions. An active-to-done change is valid; a change out of done is invalid
when done is terminal.

## Dependencies and Unresolved Knowledge

This example consumes no upstream Semantic Area. All reference targets are
States defined within the same Lifecycle. Implementation choices and their
architecture remain outside this model.

Required content must be known before a Facet is complete; omission and null
cannot substitute for a State or trigger. Authors supply evidence or an explicit
evidence gap. Empty evidence is permitted for these illustrative claims, without
establishing that the modeled lifecycle describes an existing system.
