# AGENTS.md - modeler-factory/

The Modeler Factory provides capabilities used to build and improve modelers.
Read `modeler-factory/README.md` for the current ownership and placement
boundaries. This directory owns the workflow-development workflows that create,
review, or maintain workflows and shared machinery.

## Routing

- For shared foundations, preferences, and repository context
  guidance, use `guidance/AGENTS.md`.
- For creating or materially revising an artifact workflow or a
  workflow-development workflow, use
  `modeler-factory/workflows/workflow-design/main.md`.
- For interactively developing a reusable world-modeling methodology while
  exercising it against a complete model slice, use
  `modeler-factory/workflows/modeling-methodology-development/main.md`.
- For diagnosing, recommending changes to, or implementing approved changes in
  one workflow or workflow pair, a bounded foundation or shared-component set,
  or orchestration instructions, use
  `modeler-factory/workflows/workflow-machinery-review/main.md`.
- For reviewing a knowledge-artifact authoring workflow and its paired review
  workflow, use the specialist
  `modeler-factory/workflows/knowledge-workflow-pair-review/main.md`.
- For capturing candidate shared instructions from corrections, reviews, logs,
  or diffs, use `modeler-factory/workflows/instruction-capture/main.md`.
- For workflow-quality rating definitions, use
  `modeler-factory/workflows/knowledge-workflow-pair-review/workflow-quality-metrics.md`
  through the knowledge workflow-pair review workflow.
- Use templates through the workflow that names them rather than instantiating
  them directly.

## Guardrails

- A workflow belongs here only when its responsibility is to create, revise,
  review, package, retire, or otherwise maintain workflows or shared workflow
  machinery.
- An artifact workflow does not become workflow machinery merely because it is
  reusable or frequently executed.
