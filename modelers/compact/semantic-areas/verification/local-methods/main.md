# Verification Local Methods

Identify available tests, their kinds and intended subjects, and their source
locations without analyzing assertions.

## Working Basis

Keep test intent separate from actual checking, execution, and adequacy.

1. **Test kinds, intended targets, and when to read further.** Survey the tests
   in scope with bounded searches that list declarations, relevant setup, and
   invoked operations. Use the listing and completed prerequisite accounts to
   propose test families and intended targets. During examination, read further
   only if the listing leaves a test's kind, intended focus, a distinguishing
   condition, or a target unclear, or if the test name and calls point to
   different targets.

2. **Verification vocabulary and its limits.** Read the
   [shared Verification glossary](../../../../shared/vocabulary/verification.md)
   and apply [Vocabulary Use](../../../../shared/vocabulary/main.md). Use its
   test scope and substitute distinctions only when they help identify the kind
   or intended target. Its oracle terminology does not expand this method's
   scope.

## Granularity and Investigation

Use the table below to select the method for the subject's Facet kind. Apply the
[discovery basis](../../discovery-and-review.md#subjects-and-occurrences) to
distinguish construction inputs from relationship targets. The invoking workflow
owns prerequisites, sequencing, and completion.

| Facet method | Apply the subject boundary | Bound the inquiry |
| --- | --- | --- |
| [Tests](tests.md) | Group tests when kind and intended focus agree; split materially different targets or boundaries. | Establish test kind, intended focus, source locations, and every supported intended-target relationship without assertion analysis or State Management targets. |
