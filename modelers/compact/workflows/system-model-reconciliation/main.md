# Model Reconciliation

Lifecycle status: `proposed`. Review status: `pending-review`.
This definition adopts `guidance/foundations/governance/artifact-lifecycle-and-review.md`.
Method identity: `compact-model-reconciliation`.

## Result and consumer

This artifact workflow produces a candidate model checked for identity, reference,
and cross-Perspective consistency, with a current `reconciliation.md` assessment.
The independent reviewer and Human acceptance owner use that assessment together
with the preserved construction handoffs. Execution may be interactive or use fully
supplied inputs. Delivery is repository-native. The workflow does not publish.

## Operating context

Construction discovers relationships when their endpoints become available.
The reconciler checks that those accounts agree across the selected model and
that all required relationship obligations are discharged. Start from current
claims, identities, dependencies, handoffs, and findings. Load detailed area
instructions and source only for a scoped consistency question, including the
registry check needed to assess relationship completeness.

The reconciler may repair a bounded integration defect. Substantial omissions
in subject or relationship discovery block completion. In that case, return
the construction recovery decision to the operator. The independent reviewer
subsequently judges the integrated account and the Human owns acceptance.

## Required context and input

1. **Guidance and releases.** Select `reconciliation` in the
   [phase manifest](../system-model-construction/guidance-bundles.yaml) using
   current-package selectors for each selected group. Request only missing
   instructions.
   Follow the [method](../../methodology/main.md), [prepared
   inputs](../../../shared/prepared-model-inputs.md), and [lifecycle
   procedure](../../../shared/model-lifecycle.md). Use the governing area
   releases recorded in the prepared model context.

2. **Constructed scope and prerequisites.** The operator supplies a prepared
   model and may select constructed Perspectives or consistency questions.
   Without a selection, use all constructed Perspectives. Read `state.yaml`,
   the common source and inventory metadata, the current candidate, relevant
   group handoffs and current review findings. A completed phase receipt must
   agree with its original handoff, source, scope and resources. A current
   validation file or populated directory does not establish construction
   completion. Unconstructed later groups remain outside the constructed scope.

3. **Source basis.** Reconcile on the same source basis as construction.
   Updating after source changes belongs to
   [maintenance](../system-model-maintenance/main.md). A detected source change
   during unfinished modeling requires reconstruction. Do not change checkout,
   upgrade releases, or finish undisclosed construction work.

## Ownership

Read the selected source, model, construction handoffs, common mechanical
evidence and relevant prior findings. Limit writes to the following model
corrections and records.

1. **Model corrections.** Make supported corrections at their canonical owners
   in the selected existing Perspectives, with the necessary context
   declarations, dependencies and source anchors. A focus narrows the inquiry
   but cannot exclude consumers affected by a correction. If a consumer outside
   the selected scope needs a repair, return that decision to the operator.

2. **Assessment and common records.** Write the assessment in
   `reconciliation.md`. When the shared `source-inventory.yaml` needs a
   correction, use `lifecycle inventory-refresh` and record the eligibility
   decision and resulting examination obligations in the assessment. The
   lifecycle tools own writes to common state and validation. Keep original
   construction discovery, outcome and self-review receipts intact.

Keep measurement exports outside the selected model directory.

## Procedure

1. **Begin the assessment.** Bind the selected groups and their completed
   handoffs at the accepted source basis. Use
   `lifecycle begin --operation reconciliation --exclusive` before edits.
   Initialize or continue the assessment at the fixed path `reconciliation.md`
   with the five sections defined by the lifecycle procedure. Retain
   still-relevant findings and dispositions without adding a pass-history
   appendix.

2. **Establish coverage.**

   1. **Scope of the assessment.** In Coverage, name the selected Perspectives
      and consistency questions. Record any narrower scope explicitly.
      Pending construction stays open. Reconciliation on a current-files basis
      can finish without a maintenance baseline. Only whole-scope reconciliation
      after all four groups complete construction can establish the initial
      maintenance baseline.

   2. **Relationship examination.** Link each group's original subject scope,
      justified changes, limits and deferred connections, and link later groups'
      resolutions. Establish the effective relationship coverage from the
      original handoffs and subsequent amendments. Use the phase manifest's
      conditional route to read the registered predicates and endpoint
      definitions applicable to every source Facet kind in scope. Compare the
      examination account with those definitions. A handoff's predicate list
      cannot establish its own completeness.

3. **Compare identities, references and claims.** Use the owning Areas' meanings
   and methods. Resolve direct dependencies, then inspect endpoint identity,
   role, applicability, conditions and support.

   1. **Eligible evidence.** Inspect source only to answer a concrete
      consistency question. Use the
      [eligibility matrix](../../methodology/main.md#source-eligibility-and-coverage-evidence)
      and the effective inventory selection of the claim's owning group.
      Recheck reused support against that selection. Another group's inclusion
      does not authorize reuse. Correct mistaken file classifications in the
      shared policy and refresh before using the corrected selection. An
      excluded source leaves the affected claim unsupported unless eligible
      evidence establishes it. Where support is missing, record a bounded
      repair or the need for construction recovery without widening eligibility.

   2. **Identity and support.** Equal names do not prove shared identity, and
      a resolving locator does not establish semantic support. Preserve
      supported distinctions, permitted uncertainty and accepted commitments
      separately from source inference.

4. **Reconcile corrections and remaining obligations.**

   1. **Owners and affected consumers.** Repair supported knowledge at its owner
      and update affected references together. Preserve identities whose
      meanings remain unchanged. Follow direct and indirect consumers and
      alternate dependency paths until their relevant claims are reconciled or
      shown unaffected.

   2. **Deferred and missed connections.** Verify the construction dispositions
      of deferred connections against the current claims. A bounded missed
      connection may be repaired when both subjects exist, support is
      sufficient, the owner is in scope, and the direct dependency is declared.
      If you repair the connection, record why construction missed it and which
      coverage conclusion the repair amends.

   3. **Construction recovery.** For substantial missing discovery, record the
      responsible construction group and follow
      [repair and recovery within an attempt](../../../shared/model-lifecycle.md#repair-and-recovery-within-an-attempt).

   Record each missing endpoint or unfinished examination as an obligation with
   its owner and completion consequence. While the attempt is unfinished, do
   not invoke another phase against it or finish it merely to free the lifecycle.

   Retain extra examination reasoning in this assessment. Do not repeat all
   six Perspectives' source investigations, create another inventory, or
   rewrite discovery.

5. **Validate and hand off.** Check every scoped question below and complete
   both steps even when the model needs no correction.

   1. **Bounded self-review.** Trace a claim through its affected consumers.
      Use a corrected claim or, when no repair was needed, a consequential
      unchanged claim. Check the original scope, remaining findings and current
      evidence, then state the bounded conclusion in Validation. Apply the
      [prose comprehension check](../../../../guidance/semantic-modeling-language.md#preserve-meaning-during-a-writing-revision)
      to repaired accounts, retaining their conditions and uncertainty.

   2. **Completion and handoff.** Use `lifecycle finish` to refresh conformance
      and record checks and publish completion last. If a check fails, the
      attempt remains unqualified and you must checkpoint pending work for
      continuation. After a successful finish, hand the candidate, assessment,
      findings and next action to the operator for independent review. Human
      acceptance, merge and publication remain separate.

## Consistency questions

Use these questions to verify construction's relationship completeness without
adding Facet kinds or routinely reconstructing source. A missing required
examination prevents closure of that scope even when the existing claims are
valid.

| Check | Required decision |
| --- | --- |
| Identity and ownership | One subject, distinct subjects or different roles, with each claim at its canonical owner? |
| References and dependencies | Intended endpoints, supported relationships and explicit direct Perspective dependencies? |
| Relationship completeness | Have construction and later amendments discharged every required connection question now in scope, with examined absence distinguished from unresolved correspondence and missing endpoints? |
| Meaning and conditions | Do the retained navigation accounts agree on subject meaning, responsibilities, and the scope of their connections? Check sequence, authority, or other conditions only where a retained claim depends on them. |
| Evidence and uncertainty | Combined account supported, with inference, gaps and accepted commitments distinguished? |
| Consumer consistency | Corrections followed through affected consumers without relabeling unexamined construction as complete? |
