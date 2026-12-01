# Workflow Review Output Template

## Purpose

Use this template when a workflow-development workflow reviews workflow design.
It records the scope, evidence, findings, metric ratings, candidate instruction
captures, and recommended changes. It does not review the domain artifact
produced by the workflow under review.

## Scope

- Authoring workflow:
- Review workflow:
- Artifact class:
- Evidence reviewed:
- Scope assumptions:

## Review Matrix

```text
area | finding | evidence | impact | recommended change | must-fix?
```

## Workflow-Quality Profile

Group metrics by rating. Omit empty groups or write `None`. For `Not
applicable`, include the reason the metric is not applicable for this workflow
pair.

```text
Overall recommendation:

Strong:

Adequate:

Weak:

Missing:

Not applicable:

Residual risks:
```

## Candidate Instructions

```text
candidate instruction | canonical owner and target | evidence | applies to | human-review question
```

## Recommended Changes

- Authoring workflow changes:
- Review workflow changes:
- Shared foundation changes:
- Applicable `AGENTS.md` changes:
- Schema, template, or validation changes:
- Backlog or future-work items:

## Final Recommendation

Choose one:

- accept as fit for current use;
- revise before use;
- split into smaller workflows, shared components, or review jobs;
- defer until evidence or workflow runs exist;
- reject or retire as misleading.
