# Workflow Machinery Review

Lifecycle status: [`proposed`](../../../guidance/foundations/governance/artifact-lifecycle-and-review.md).

Review status: [`pending-review`](../../../guidance/foundations/governance/artifact-lifecycle-and-review.md).

This workflow adopts the
[Artifact Lifecycle and Review Protocol](../../../guidance/foundations/governance/artifact-lifecycle-and-review.md)
for its own lifecycle and review metadata.

## Result And Consumer

- Workflow responsibility: `workflow-development`.
- Execution mode: `interactive`.
- Delivery form: `repository-native`.
- Result: one phase-appropriate diagnosis, recommendation set, or authorized
  implementation for a bounded workflow-machinery review object.
- Consumer: the human who decides whether to accept the diagnosis, approve
  recommendations, authorize implementation, or accept the implemented result.
- Review target: one workflow definition or package, one general workflow pair,
  one shared foundation or bounded foundation set, one shared workflow-machinery
  component or integration surface, or one explicitly authorized orchestration
  contract.
- Review output: a compact task-local result, or a durable result shaped by
  `modeler-factory/workflows/workflow-machinery-review/workflow-machinery-review.template.md`
  when a named later consumer requires one.

## Operating Context

The executing agent acts as a reviewer or authorized repairer of one bounded
workflow-machinery object. Its responsibility depends on the explicitly
selected mode: diagnose evidence-backed defects, recommend bounded changes, or
implement only recommendations the human has already accepted. The review
exists to make workflow machinery clearer, executable, economical, and
correctly owned without executing the governed domain workflow or silently
turning review judgment into mutation authority.

The exact target and evidence boundary provide the review situation; repository
contracts provide the quality and ownership rules. Deterministic validation
establishes mechanical conformance after an authorized edit, the reviewing
agent establishes only its evidence-backed result, and the human retains every
recommendation, implementation, lifecycle, and acceptance decision assigned
below.

## Required Reading And Input

### Shared Foundations

- `guidance/foundations/foundation-routing.md` — selects the smallest
  applicable foundation set for the review object.
- `guidance/foundations/core/repository-invariants.md` — governs
  scope, evidence, human gates, write authority, validation, and handoff.
- `modeler-factory/guidance/method/engineering-method.md` — supplies the
  reusable engineering and maturity principles against which machinery is
  evaluated.
- `guidance/foundations/governance/artifact-lifecycle-and-review.md`
  — governs this workflow's own lifecycle and review authority; also apply it
  to a review object or authorized implementation that explicitly adopts it.
- `guidance/foundations/modeling/modeling-and-representation.md`,
  `guidance/foundations/modeling/representation-quality.md`, and the
  exact selected profiles — read only when they govern the bounded review
  object.

### Workflow-Specific Contracts

- `guidance/workflow-and-domain-artifact-dimensions.md` — classifies
  the review object and keeps artifact, workflow-development, and orchestration
  responsibilities distinct.
- `modeler-factory/workflows/workflow-design/main.md` and
  `modeler-factory/workflows/workflow-design/workflow.template.md` — govern
  the design contract when the object is a workflow definition or package.
- `modeler-factory/workflows/workflow-design/design.template.md` — read only
  when the reviewed workflow package contains `design.md`; it governs that
  document's non-runtime purpose, shape, and authority boundary.
- `modeler-factory/workflows/workflow-machinery-review/workflow-machinery-review.template.md`
  — owns the durable result shape.
- The most specific applicable `AGENTS.md`, exact target files, declared callers
  and consumers, and directly referenced contracts — establish the current
  ownership, precedence, and execution behavior under review.

Do not follow target references into governed domain artifacts merely to build
background. A governed artifact, run log, diff, review, or history range is
evidence only when the task names it or the current target makes it necessary to
evaluate a specific instruction. Bound every such read to the relevant item.

### Invocation Input

Input source: the active human task and subsequent live exchange.

Required supplied values:

- mode: `diagnose`, `recommend`, or `implement`;
- the review objective and exact primary target or bounded target set; and
- any human constraint or decision that changes the review or write boundary.

The additional supplied values depend on the review object and mode.

1. Review of a **general workflow pair** requires the exact workflow paths,
   their shared governed objective, the artifact or result boundary between
   them, the gate and recommendation the review workflow derives, and any
   separate human disposition the governing contract requires.
2. **`recommend`** requires the accepted diagnosis or exact findings for
   which recommendations are requested.
3. **`implement`** requires the exact human-accepted recommendations, the
   authorized target paths and semantic regions, and any decision needed to
   resolve a recommendation without redesigning it.

Derived values confirmed before substantive work:

- the object type, declared consumers, and decision the review supports;
- the exact read, evidence, output, and mode-specific write boundaries;
- the governing instruction order and any more-specific specialization; and
- whether the target routes to the specialist knowledge workflow-pair review.

## Ownership And Boundaries

- Read boundary: the selected foundations and contracts, exact review target,
  and bounded evidence confirmed above.
- Write boundary:
  - In `diagnose` and `recommend`, write only the task-local result or a
    durable review result at its accepted path.
  - In `implement`, writes are limited to the exact target paths and semantic
    regions authorized by the accepted recommendations, plus the review result
    when one is required.
- Output-shape owner: the compact mode-specific skeleton below for a task-local
  result, or the workflow-local result template for a durable result.
- Instruction ownership: this file owns review sequencing, mode gates, target
  routing, and handoff; the result template owns durable section order and
  field-local guidance.
- Non-goals: reviewing a domain artifact for its own quality, reviewing a
  knowledge-artifact authoring/review workflow pair, promoting candidate shared
  instructions, executing the reviewed workflow, or making an unaccepted design
  change during implementation.

When the primary review object is a knowledge-artifact authoring workflow and
its paired review workflow, stop and return
`modeler-factory/workflows/knowledge-workflow-pair-review/main.md` as the
specialist route. Do not invoke that workflow. An implementation request for an
accepted change to such a pair follows its exact authorized repair path or
`modeler-factory/workflows/workflow-design/main.md` rather than this review
workflow.

## Procedure

1. **Confirm the mode and effective input.** Present the supplied and derived
   values above for human correction. Do not combine modes implicitly. A
   diagnosis does not include recommendations; a recommendation does not edit
   the target; implementation does not invent or broaden recommendations.

2. **Classify and route the object.** Confirm one primary review object and its
   consumers. Apply the specialist route above when the object is a
   knowledge-artifact authoring/review pair. If the request combines
   independently reviewable objects whose evidence, decision, or write
   authority differs, stop and ask the human to bound the current object or
   authorize an aggregate review.

3. **Establish the review basis.** Record the exact target files, relevant
   unchanged context, instruction order, evidence range, and positive write
   boundary. Use current instruction text as direct evidence for duplication,
   contradiction, ambiguity, stale assumptions, and misplaced ownership. Load
   history or run evidence only for the finding it can support.

4. **Apply the review perspectives.** Use these questions to evaluate every
   review object.

   1. Does the object have one clear responsibility, scope, consumer set, and
      decision surface?
   2. Does each non-obvious instruction have a condition, actor, action,
      disposition, and inspectable result?
   3. Does the object use obligation levels and exceptions consistently?
   4. Does each rule have one canonical owner, and do specializations avoid
      creating a drifting copy?
   5. Does the object contain contradictions, circular dependencies, stale
      temporal assumptions, undefined precedence, or irrelevant context?
   6. Does it preserve human decisions while encoding stable repeated
      cognitive work?
   7. Does it make the responsibilities of validators, generators,
      dependencies, and collaborating workflows explicit?
   8. Is it compatible with the portability and context-economy requirements
      of its governing foundations?

   Apply the additional checks for the following object types when applicable.

   - **Workflow definition.** Evaluate the clarity of the objective and
     consumer. Check whether Operating Context gives the executor a useful
     role, responsibility, purpose, and authority boundary, and whether
     runtime required reading excludes development-only upstream documents.
     Evaluate required inputs, output-shape ownership, read and write
     boundaries, terminal outcomes, validation, handoff, review independence,
     and alternative gate paths.

     When the package contains `design.md`, evaluate its named review or
     maintenance need, decision rationale, and agreement with canonical
     owners. Check that runtime reading excludes it and that it supplies no
     executable guidance to compensate for gaps in the workflow.
   - **General workflow pair.** Evaluate complementary objectives, separate
     write authority for author and reviewer, alignment with shared contracts,
     independent evaluation of the current result, finding and repair
     handoffs, revision and re-review semantics, and gate binding. Check
     whether repeated corrections or broad human gates expose missing
     instructions.
   - **Shared foundation or bounded foundation set.** Evaluate consumer reuse,
     placement, uniqueness, routing and load order, abstraction, actionability,
     verifiability, promotion authority, and stale or harmful guidance.
   - **Orchestration instructions.** Evaluate each coordinated workflow's
     terminal outcomes, handoffs, state transitions, retry ownership,
     termination, and escalation boundary.

5. **Produce only the selected mode result.**

   - **`diagnose`.** Record evidence-backed problem areas with exact targets and
     distinguish direct evidence, inference, missing evidence, and a candidate
     reusable improvement. Do not propose replacement language, disposition,
     or implementation.
   - **`recommend`.** Preserve the accepted finding identities and give each one
     a bounded proposed change or disposition, canonical owner, affected
     consumers, expected consequence, residual risk, and any human decision
     still needed.

     Select one overall recommendation from the following options.

     - Accept as fit for current use.
     - Revise before use.
     - Split into smaller workflows, shared components, or review jobs.
     - Defer until evidence or workflow runs exist.
     - Reject or retire as misleading.

     Do not edit the target or promote a candidate instruction.
   - **`implement`.** Verify that every edit is authorized by an accepted
     recommendation and falls inside the positive write boundary. Apply only
     those changes, preserve unrelated content, run applicable deterministic
     validation, and perform a bounded semantic completion check against the
     accepted recommendation set. If implementation exposes a new design choice
     or requires another target, preserve the in-scope work and return the exact
     human decision or dependency instead of expanding the change.

6. **Complete and hand off.** Use the mode-specific output below or the durable
   template. Report the exact target and evidence basis, result location,
   validation performed when files changed, unresolved human decisions, and
   residual risks. A candidate shared instruction is handed off to
   `modeler-factory/workflows/instruction-capture/main.md`; this workflow does
   not invoke Instruction Capture or authorize promotion.

## Task-Local Output Skeleton

- Mode and review object:
- Exact target and evidence boundary:
- Diagnosis, recommendations, or implemented changes:
- Validation, when applicable:
- Human decisions still required:
- Residual risks or deferred dependencies:

## Lifecycle And Review

- Protocol application: this workflow definition adopts
  `artifact-lifecycle-and-review`; a review result or reviewed target adopts it
  only when its own governing contract explicitly says so.
- Review path: the executing agent performs the bounded mode completion check;
  the human or a separately selected independent review path evaluates the
  result.
- Human decision: the human accepts or rejects the diagnosis, approves or
  revises recommendations, authorizes implementation, and decides any lifecycle
  or review-status change. No mode infers those decisions.

## Validation And Handoff

Deterministic validation:

- In `diagnose` or `recommend`, validate only a durable result file created or
  revised by the run.
- In `implement`, run `git diff --check --` with the exact authorized changed
  paths for the tracked changes in scope, check every authorized new text file
  for the same whitespace defects and a final newline, and run the narrowest
  validator that completely covers each authorized target.

Re-run affected validation after a semantic completion correction.

Semantic completion:

1. Confirm that the output contains only the selected mode's result.
2. Confirm that every assertion is classified by its evidence basis.
3. In `implement`, confirm that every changed file implements an accepted
   recommendation.
4. For any reviewed workflow package, confirm that it accounts for mandatory
   Operating Context and the conditional non-runtime design-document contract.
5. Confirm that this workflow assumed no specialist, promotion, lifecycle,
   or external-workflow authority.

Failure disposition:

- If required input, accepted findings, human authorization, or a bounded
  target is missing, stop before the affected work and name the missing
  decision.
- If implementation fails validation, preserve and identify the partial
  changes, report the failing command and bounded defect, and do not present
  the changes as complete.

Handoff: identify the mode, exact target paths, result location, evidence or
accepted-recommendation basis, changed paths in `implement`, validation results,
unresolved needs, residual risk, and the exact next human decision without
inferring its outcome.
