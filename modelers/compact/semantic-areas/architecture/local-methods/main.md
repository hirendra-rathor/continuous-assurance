# Architecture Local Methods

Separate logical responsibility from the execution arrangement that carries it.

## Working Basis

Apply the [discovery basis](../../discovery-and-review.md#subjects-and-occurrences)
to distinguish construction inputs from relationship targets. The invoking
workflow owns prerequisites, sequencing, and completion.

1. **Construction evidence and when to read further.** During construction,
   start from the components, exchanges, and state uses examined by State and
   Subsystem. Reuse their eligible evidence where it establishes an
   architectural responsibility, system boundary, or runtime placement.
   Read further eligible source for a question those accounts leave unresolved,
   including a missing connection or conflicting evidence.

   For example, if a callback's execution unit is unclear, inspect the dispatch
   site to establish whether the caller runs it inline or hands the work to
   another unit.

2. **Vocabulary for participant responsibilities.** Read the
   [shared Architecture glossary](../../../../shared/vocabulary/architecture.md)
   and apply [Vocabulary Use](../../../../shared/vocabulary/main.md) before
   recognizing, describing, or reviewing participant responsibilities.

## Granularity and Investigation

Use the table below to select the method for the subject's Facet kind.

| Facet method | Apply the subject boundary | Bound the inquiry |
| --- | --- | --- |
| [System context](system-context.md) | Choose membership by responsibility and setting; a repository or package boundary alone is insufficient. | Establish what is internal and the relevant surroundings without building a complete dependency inventory. |
| [Architectural participants](architectural-participants.md) | Separate independently assigned responsibilities; shared modules or processes do not require one participant. | Explain the role and examined source correspondence without reconstructing every component or authority path. |
| [Runtime units](runtime-units.md) | Group executions with a common form, placement, and hosting meaning; runtime occurrence keys are unnecessary. | Establish execution form, supported placement, and hosting; follow details only to settle an identity or connection question. |
