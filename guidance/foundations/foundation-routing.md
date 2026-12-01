# Foundation Routing

Use this router to select the smallest foundation set that governs the active
work. It owns foundation applicability, dependencies, and load order; it does
not add obligations to the selected foundations. Each identifier is its file
stem.

## Canonical Foundations

| Identifier | Path | Select for |
| --- | --- | --- |
| `repository-invariants` | `guidance/foundations/core/repository-invariants.md` | Creating, revising, reviewing, or reasoning about repository-managed artifacts or instructions. |
| `artifact-lifecycle-and-review` | `guidance/foundations/governance/artifact-lifecycle-and-review.md` | An artifact or workflow that explicitly adopts this lifecycle and review-status protocol. Its presence in this directory does not make lifecycle metadata universal. |
| `engineering-method` | `modeler-factory/guidance/method/engineering-method.md` | Creating, revising, reviewing, packaging, or retiring workflows or deliberately shared workflow machinery. |
| `modeling-and-representation` | `guidance/foundations/modeling/modeling-and-representation.md` | Discovery, definition, reconciliation, or evaluation of concepts, relationships, evidence, uncertainty, scenarios, or representation fit that a more-specific authority has not settled. |
| `representation-quality` | `guidance/foundations/modeling/representation-quality.md` | The quality of an already selected durable representation as a review surface or contract. |

## Dependency Rules

`repository-invariants` has no foundation dependency; every other foundation
depends on it. `representation-quality` does not otherwise require
`modeling-and-representation` unless the task owns the semantic decisions
identified above or a selected profile requires it.

After selecting `representation-quality`, use its
[Profile Selection](modeling/representation-quality.md#profile-selection)
section for the generic and specialized profiles, their dependencies, and the
rules for selecting multiple profiles. That section owns the profile catalog.

## Selection Procedure

If an explicit workflow governs the task, follow its required-reading section.
The workflow selects foundations for its execution; do not add foundations
merely because they were used to design that workflow.

When no explicit workflow owns the task, select every foundation whose
condition in the table applies, then include its dependencies.

Read selected foundations before workflow- and artifact-specific contracts,
including the most specific project, schema, vocabulary, validator, and task
instructions, so their abstraction levels remain visible.

Selection follows decision ownership, not whether the task reads or writes a
file or whether the file happens to contain prose, records, tables, or graph
structures. Populating, validating, reading, or reviewing a schema-governed
instance does not by itself select `modeling-and-representation`,
`representation-quality`, or a representation profile. Select them when the
runtime is explicitly delegated a semantic or representation decision left
open by its semantic model, schema, template, vocabulary, or other specific
contract.

A schema for a semantic object selects
`modeling-and-representation`, `representation-quality`,
`schema-quality`, and `semantic-object-schema-quality`. A schema for
transport, persistence, indexing, API exchange, or rendering normally selects
only `representation-quality` and `schema-quality` in addition to
`repository-invariants`.

## Precedence And Ownership

More specific governing instructions specialize shared foundations and may
override them only where the repository routing and obligation model permit.
Human task direction and the most specific applicable `AGENTS.md` remain
authoritative.

Keep each shared rule at one canonical owner. Place it at the broadest existing
owner deliberately consumed by every intended consumer, but no broader. A
downstream workflow or contract should reference that owner and state only the
narrower procedure or exception it owns. When two selected foundations appear
to assign the same rule differently, stop treating the conflict as an implicit
precedence choice: identify the canonical owner and repair or report the
duplicate through the governing workflow.

Workflow Design and Workflow Machinery Review are executable workflow-
development workflows, not additional foundations. The specialist Knowledge
Workflow-Pair Review and Instruction Capture workflows likewise own procedures
for their narrower results; their smaller consumer counts do not justify
promoting those procedures into this shared set.
