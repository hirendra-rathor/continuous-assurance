# Knowledge Workflow-Pair Review

Use this workflow-development workflow when asked to review a knowledge-artifact
authoring workflow and its paired review workflow.

This is a review of workflow design. It is not a review of the domain artifact
produced by the workflow pair.

## Required Reading

Before reviewing, read:

- `guidance/foundations/foundation-routing.md`;
- `guidance/foundations/core/repository-invariants.md`;
- `modeler-factory/guidance/method/engineering-method.md`;
- `guidance/foundations/modeling/modeling-and-representation.md`;
- `guidance/foundations/modeling/representation-quality.md` and every
  exact representation-quality profile selected for the pair;
- `modeler-factory/workflows/workflow-design/main.md` and
  `modeler-factory/workflows/workflow-design/workflow.template.md`;
- `modeler-factory/workflows/knowledge-workflow-pair-review/workflow-quality-metrics.md`;
- the authoring workflow under review;
- the paired review workflow under review;
- the most specific `AGENTS.md` governing each workflow; when the workflows
  have different governing files, also read the `AGENTS.md` at their lowest
  common ancestor and state the resulting instruction boundary;
- relevant schemas, templates, vocabularies, contracts, run logs, or feedback
  episodes named by the task or referenced by the workflows;
- relevant git history or pull requests when the task asks this workflow to
  infer how human feedback changed prior workflow output.

## Inputs

Every review needs:

- authoring workflow path;
- paired review workflow path;
- artifact class or output shape;
- source or evidence boundary, if relevant;
- recent run logs, human feedback, or before/after diffs when available;
- relevant git commits or pull requests when available;
- known human concerns, open questions, or issue context when available.

If one of these inputs is missing, infer it from repository context when safe.
If the missing input changes the review boundary, state the assumption.

## Boundaries

- Do not edit the artifact workflows under review in review-only mode.
- Do not review the domain artifact except when needed to
  understand whether the workflow pair is underspecified.
- Do not collapse the authoring and review workflows into a single generalized
  workflow.
- Do not add broad shared instructions from a single feedback episode without
  labeling them as candidates.

## Review Steps

1. Identify the workflow pair and artifact class.
2. Summarize the authoring workflow's objective, inputs, outputs, scope
   boundary, representation choice, validation path, and state updates.
3. Summarize the review workflow's target, independence boundary, validation
   path, review perspectives, finding shape, and recommendation options.
4. Compare the pair against `repository-invariants`.
5. Check knowledge modeling and representation guidance against
   `modeling-and-representation`.
6. Check the chosen representation against `representation-quality` and every
   selected profile.
7. Check author/reviewer independence and the bounded alternative-review rules
   against `engineering-method`.
8. Check package ownership, inputs, outputs, validation, handoffs, and pair
   completeness against Workflow Design and its template.
9. Rate the pair using
   `modeler-factory/workflows/knowledge-workflow-pair-review/workflow-quality-metrics.md`.
10. Extract candidate instruction changes from repeated or high-confidence
    findings.
11. Produce a review matrix and one overall recommendation.

## Review Matrix

Use the
`modeler-factory/workflows/knowledge-workflow-pair-review/workflow-review-matrix.template.md`
template when the full review output should be preserved as a durable artifact.

Use this shape:

```text
area | finding | evidence | impact | recommended change | must-fix?
```

Areas include:

- objective clarity;
- scope boundary;
- representation fit;
- representation quality;
- concept appropriateness;
- concept boundary quality;
- relationship modeling quality;
- evidence discipline;
- author/reviewer separation;
- artifact contract alignment;
- deterministic validation;
- semantic review coverage;
- human gate quality;
- state and audit behavior;
- feedback capture;
- shared-foundation fit;
- assistant-surface and tool portability;
- minimality.

## Metrics Profile

Use categorical ratings:

- strong;
- adequate;
- weak;
- missing;
- not applicable.

Do not produce a numeric score. Group each applicable metric under strong,
adequate, weak, or missing. Use not applicable only when the metric does not fit
the workflow pair, and state the reason.

## Candidate Instructions

For each candidate instruction, include:

- proposed instruction;
- canonical owner and exact target path;
- source evidence;
- observed failure mode it prevents;
- one or more paired workflows, shared foundations, contracts, or artifact
  classes that should consume it;
- promotion requirement or human-review question.

When candidates warrant durable preservation, return them as a handoff for a
human or explicitly authorized orchestration workflow to run
`modeler-factory/workflows/instruction-capture/main.md`. Do not instantiate
that workflow's template or invoke the workflow directly.

## Recommendations

Recommend one of:

- accept as fit for current use;
- revise before use;
- split into smaller workflows, shared components, or review jobs;
- defer until evidence or workflow runs exist;
- reject or retire as misleading.

When revision is recommended, separate:

- authoring workflow changes;
- review workflow changes;
- shared foundation changes;
- applicable `AGENTS.md` changes;
- schema, template, or validation changes;
- backlog or future-work items.
