# Engineering Method

Use this foundation only for workflow-development work: work that creates,
revises, reviews, packages, or retires workflow instructions or deliberately
shared workflow machinery. Do not load it merely to execute an artifact
workflow.

The workflow responsibility, domain-artifact level, execution mode, and
delivery form are defined by
`guidance/workflow-and-domain-artifact-dimensions.md`. The
repository-wide scope, evidence, gate, persistence, and validation boundaries
come from
`guidance/foundations/core/repository-invariants.md`.

## Objective

The method progressively moves repeated, stable cognitive work into workflow
instructions, review guidance, deterministic checks, and shared foundations.
Artifact runs, independent reviews, and human decisions provide evidence about
where the machinery succeeds or repeatedly needs correction. Work on the
workflow machinery uses that evidence to make later runs more reliable and to
focus human attention on judgment that the repository cannot yet encode well.

This objective does not eliminate human judgment. Preserve load-bearing human
gates, make the decision at each gate explicit, and retain recurring
corrections as evidence for the instruction-capture workflow. Automate a
judgment only when its inputs, owner, output contract, scope boundary, and gate
are explicit and reviewable.

## Consumer-Driven Development

Frame workflow machinery from the result and the decision it must support.

1. **Purpose, consumer, and scope.** Name the problem, decision surface,
   research goal, or product thesis. Name the result's consumer, reviewer, or
   decision owner. State the positive scope, non-goals, and evidence or design
   context.

2. **Scope, prerequisites, and orchestration.** Resolve load-bearing
   prerequisites before encoding downstream procedure. Dependency order is not
   authorization. Work only within the active scope and use the
   repository-invariant dependency disposition when an unresolved prerequisite
   is owned elsewhere. No single artifact workflow or workflow-development
   workflow implicitly owns a composite development program, and a shared
   foundation never authorizes one workflow to run another. Only an explicit
   orchestration workflow may own cross-workflow sequencing, state, retry, and
   escalation.

3. **Need for machinery.** Add machinery only when a named execution or
   consumer need justifies it.

4. **Exploratory results.** Exploratory execution may test an uncertain
   choice, but the executing workflow must record the result's provisional
   status in its governing state artifact or handoff and prevent mature
   consumers from relying on it. Structural completeness, provisional success,
   and production maturity are different claims.

## Context And Canonical Ownership

1. **Context for the decision.** Use the smallest evidence and instruction set
   that completely supports the active decision. Prefer exact declared paths
   and bounded discovery over habitual loading of history, run logs,
   neighboring workflows, or every shared foundation.

2. **Canonical ownership and reuse.** Use the canonical-ownership and
   placement contract in `guidance/foundations/foundation-routing.md`. Its
   one-owner rule prevents drift and lets downstream workflows state only
   their genuine specialization. Do not reconstruct a deterministic path,
   validator, generator, or contract already owned elsewhere.

3. **When to add workflow components.** Add a structured invocation, durable
   intermediate, template, register, state file, recovery mechanism, or
   package-support file only when a named execution or consumer need cannot be
   met clearly by the live interaction or an existing repository contract. The
   workflow at `modeler-factory/workflows/workflow-design/main.md` owns the
   concrete package, input, output, and shape decisions.

## Authoring And Independent Review

1. **Default review loop and scope of a pair.** For output that contains
   load-bearing judgment not fully covered by deterministic validation and
   existing gates, use authoring followed by independent review as the default
   engineering loop. One author/reviewer pair corresponds to one independently
   reviewable objective and gate, not automatically to one file or semantic
   entity.

2. **Bounded alternatives to a separate review workflow.** A separate review
   workflow may be omitted only when the governing contract or a named human
   decision owner authorizes a bounded alternative. Record the reason,
   decision criteria, owner, and alternative review or gate path.

3. **Independent evaluation.** Bounded author self-review may improve a draft,
   but it does not substitute for independent review. An independent reviewer
   re-evaluates the target and evidence. Author intent, a handoff summary, or
   claimed validation is context, not proof.

Workflow Design owns the concrete authoring/review package contract, including
the human-visible shape checkpoint, result shape, review perspectives, and gate
record. Specialist review workflows own their execution procedures.

## Workflow Maturity

Structural completeness is necessary but does not establish maturity.

1. **Structural completeness.** A workflow-development workflow is
   structurally complete only when it has an exact target and edit boundary,
   bounded evidence inputs, explicit results and terminal dispositions, and
   named human decisions.

2. **Evidence of maturity.** Treat a structurally complete workflow as
   immature until run and review evidence shows all of the following.

   - Repeated executions satisfy the workflow's stated quality bar for its
     result or decision.
   - Terminal outcomes, handoffs, and dependency results are used
     consistently.
   - Recurring human corrections have been encoded at the appropriate
     canonical owner.
   - Human gates are focused on judgment the workflow cannot yet make
     reliably.
   - Known limitations and unresolved design gaps remain visible.
   - Representations and contracts are stable enough for their named
     consumers.

Use `modeler-factory/workflows/workflow-design/main.md` to establish that
structure and `modeler-factory/workflows/workflow-machinery-review/main.md` to
evaluate existing machinery.

A workflow with no run evidence remains immature even when every required
section is present. Workflow developers must make that limitation visible and
retain explicit human review for outputs whose reliability has not yet been
demonstrated.

## Learning And Instruction Promotion

1. **Candidate capture and ownership.** Preserve repeated feedback as
   candidates for a workflow instruction, review perspective, schema or
   contract change, representation principle, backlog gap, or explicit scope
   boundary. The workflow at
   `modeler-factory/workflows/instruction-capture/main.md` owns candidate
   classification, durable capture, promotion, narrowing, and retirement.

2. **Evidence and authorization for promotion.** Promotion follows the
   reusable-scope evidence and human-authorization contract in
   `repository-invariants`. Instruction Capture applies that contract to each
   candidate.

3. **When to revisit shared guidance.** Review shared guidance again when
   evidence shows that it adds rigidity or review burden, hides a better
   method or representation, depends on stale assumptions, or claims a broader
   consumer set than it serves.
