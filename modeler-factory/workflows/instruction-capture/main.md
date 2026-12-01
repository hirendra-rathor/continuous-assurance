# Instruction Capture

Use this workflow-development workflow to turn repeated human corrections,
review comments, run evidence, or before/after diffs into candidate instructions
for sharing across workflows.

This workflow captures instructions. It does not promote them into durable
shared guidance without human review or explicit task approval.

## Storage And Index

Store durable instruction-capture notes under
`modeler-factory/instruction-captures/`.

Create one durable instruction-capture note per workflow review. A single
review can produce multiple candidate instructions; keep those candidates in
one note so the human reviews the feedback set in context.

Maintain `modeler-factory/instruction-captures/index.md` as the review queue
for capture notes. Each workflow review SHOULD have one index row with only:

```text
workflow review | capture path | highest status
```

The index is intentionally coarse. Do not mirror every candidate instruction
into the index.

At the end of an instruction-capture run, report the new or changed capture
path, the workflow review it belongs to, and the highest status recorded in the
index.

## Inputs

Instruction capture needs at least one evidence source:

- human review comment;
- run log;
- pull request or branch diff;
- git history for the affected workflow or artifact;
- one or more GitHub pull requests;
- before/after artifact comparison;
- repeated agent failure;
- explicit human instruction.

Also identify:

- affected workflow or artifact class;
- observed failure mode;
- intended consumer workflows and explicitly excluded consumers;
- evidence that the candidate would improve output quality;
- a signal that would show the candidate has become stale or harmful;
- proposed canonical owner and exact target path.

## Capture Steps

1. Restate the correction or observed failure mode.
2. Identify the before/after behavior when available.
3. Select the correction's proper disposition: a workflow instruction; a review
   perspective; a schema or contract change; a representation principle; a
   backlog item for a design gap; or an explicit non-goal or scope boundary.
   Extract an underlying reusable preference or invariant only when that is the
   selected disposition; do not force every correction into a shared
   instruction target.
4. Classify the candidate instruction by canonical owner:
   - `repository-invariants` at
     `guidance/foundations/core/repository-invariants.md` for
     repository-wide invariants;
   - `artifact-lifecycle-and-review` at
     `guidance/foundations/governance/artifact-lifecycle-and-review.md`
     for lifecycle, review-axis, transition, and actor-authority rules;
   - `engineering-method` at
     `modeler-factory/guidance/method/engineering-method.md` for reusable
     engineering and workflow-maturity principles;
   - `modeling-and-representation` at
     `guidance/foundations/modeling/modeling-and-representation.md`
     for knowledge modeling and representation selection;
   - `representation-quality` at
     `guidance/foundations/modeling/representation-quality.md`, or
     the exact selected profile under
     `guidance/foundations/modeling/profiles/`, for chosen-
     representation quality;
   - Workflow Design at
     `modeler-factory/workflows/workflow-design/main.md` or its local
     template for workflow design and package-shape behavior;
   - Workflow Machinery Review at
     `modeler-factory/workflows/workflow-machinery-review/main.md` or its
     local result template for machinery-review behavior; or
   - the most specific project, artifact, workflow, schema, or contract owner
     when the candidate does not justify shared scope.
5. Decide whether the instruction is reusable, project-specific,
   artifact-specific, or only a one-off correction.
   When a candidate adds or broadens representation guidance, also record the
   applicable representation kinds, serialization formats, exception boundary,
   and why the existing representation-fit or selected-profile guidance did not
   prevent the observed failure.
6. Collect all candidate instructions from the same workflow review into one
   durable instruction note using the
   `modeler-factory/workflows/instruction-capture/instruction-note.template.md`
   template when the candidates should be preserved for review.
7. Store the note under `modeler-factory/instruction-captures/`.
8. Add or update the workflow-review row in
   `modeler-factory/instruction-captures/index.md`.
9. Record evidence paths, git commits, pull requests, or review links.
10. Name the workflows, shared foundations, contracts, or artifact classes that
    should consume each candidate instruction.
11. Surface the capture path, candidate count, highest status, and human-review
    questions to the user.

## Lifecycle

Use these statuses for each candidate instruction inside a durable capture note:

- candidate: this workflow proposed the instruction and it is waiting for
  human review;
- accepted: a human accepted the instruction, but it has not yet been applied to
  a workflow, shared foundation, or contract;
- applied: the instruction has been incorporated into its target workflow,
  shared foundation, contract, or artifact-specific guidance;
- rejected: a human rejected the instruction, or the evidence was too weak to
  apply it;
- retired: the instruction was previously applied, but later evidence showed it
  was stale, harmful, or no longer useful.

The capture note also has a file-level `highest_status` used by the index.
Compute it from the candidate instructions using this precedence:

- applied;
- accepted;
- candidate;
- retired;
- rejected.

When a candidate instruction moves to `applied`, update that candidate with the
target file path. When an applied instruction stops working well, remove or
revise it in the target owner, then mark that candidate `retired`
or create a replacement candidate in the same review note when the replacement
belongs to the same workflow review.

Candidate instructions may remain unreviewed. The index is the surface that
lets a human or future workflow-development workflow find the review-level
capture notes; do not rely on run logs as the review queue.

## Promotion Rules

Promotion expands an instruction's consumers beyond the task that produced it.
Before proposing promotion, record the observed failure mode, intended and
excluded consumers, evidence that the instruction improves output quality, and
the signal that would show it has become stale or harmful.

Move a candidate instruction to `accepted` or `applied` only when both of these
conditions hold:

1. Reusable evidence establishes the proposed scope. Repeated evidence from the
   same scope may establish a recurring failure mode; one correction supports
   only a narrowly scoped safety or correctness rule when its evidence is exact.
2. Explicit task approval or recorded human acceptance authorizes the durable
   promotion.

Evidence does not authorize promotion, and human authorization does not by
itself justify a scope broader than the evidence. Record both the evidence-based
scope and the authorization before changing the candidate status.

For a representation-guidance candidate, promotion also requires the compact
scope metadata collected in step 5. A candidate with missing metadata remains
`candidate`; do not infer a broader representation or serialization scope.

Do not promote:

- broad instructions inferred from one ambiguous diff;
- preferences that only apply to a single artifact instance;
- instructions that duplicate existing active-workflow or artifact-specific
  guidance;
- model-specific advice that belongs in a tool adapter;
- external best-practice material that has not been validated locally.

## Output Shape

For a lightweight capture, produce:

```text
candidate instruction | canonical owner and target | evidence | applies to | excludes | stale-or-harmful signal | human-review question
```

For a durable note, use the instruction-note template and keep the body short
enough for agents to consume during workflow execution. One note can contain
multiple candidate instructions from the same workflow review.
