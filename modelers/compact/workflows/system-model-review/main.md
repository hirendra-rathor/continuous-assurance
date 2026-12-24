# System Model Review

Lifecycle status: `proposed`.

Review status: `pending-review`.

This workflow adopts the
[Artifact Lifecycle and Review Protocol](../../../../guidance/foundations/governance/artifact-lifecycle-and-review.md)
for its definition.

## Result And Consumer

- Workflow responsibility: `artifact`.
- Execution mode: interactive or non-interactive with fully supplied inputs.
- Delivery form: repository-native.
- Domain-artifact level: `instance`.
- Result: an independent assessment of a reconciled compact system model for
  its declared acceptance scope, or of a successfully maintained candidate
  when review is explicitly requested.
- Consumer: the Human deciding acceptance and the author or reconciler
  responsible for any repairs.
- Review target: the observed candidate model, its construction and
  reconciliation evidence (or successful maintenance evidence and retained prior
  evidence when maintenance supplies the review basis), and the source and
  governing contracts that support its claims.
- Review output: the report defined by the shared
  [System Model Review contract](../../../shared/system-model-review.md#report-and-repair).

## Operating Context

The reviewer assesses whether a compact model gives a supported, useful account
of its declared subjects. For an initial candidate, construction has examined
those subjects and reconciliation has checked their consistency. The independent
review considers the resulting account across all selected Perspectives,
including claims that reconciliation left unchanged. It uses compact modeling's
distinction between source inventory, examined subjects, relationship
examination, and detailed behavioral coverage.

The reviewer judges meaning and sufficiency. Deterministic tools establish
conformance. The Human owns acceptance and publication. The reviewer reports
defects to their owner and leaves the candidate unchanged.

## Required Reading And Input

The selected completion and review contracts govern scope, evidence, validation,
and the gate.

1. **Guidance for each selected group.** Select `final-review` in the package's
   [phase manifest](../system-model-construction/guidance-bundles.yaml) through
   the [guidance delivery procedure](../../../../apps/agent-tools/guidance-operations.md).
   Resolve each group's resources from context and the installed package using
   `--modeler-root`, `--group`, and `--stage final-review`. Do not use retained
   input packets to select resources. Deduplicate instructions already
   available in the reviewer's context.

2. **Guidance for the claims and evidence.** Read the conditional subject
   methods, templates, and consumed endpoint definitions needed to judge the
   current claims. To interpret retained evidence, read the compact method's
   [Retained Construction Records](../../methodology/main.md#retained-construction-records),
   [Source Eligibility and Coverage Evidence](../../methodology/main.md#source-eligibility-and-coverage-evidence),
   and [Evidence and Human Authority](../../methodology/main.md#evidence-and-human-authority).
   Its authoring operations grant no write authority to the reviewer.

3. **Inventory queries.** Use the read-only shared `lifecycle inventory-query`
   route in the [operation guide](../../../../apps/agent-tools/model-lifecycle-operations.md).
   Distinguish current enumeration and group-specific eligibility from
   examination.

### Invocation Input

Apply [Prepared Model Inputs](../../../shared/prepared-model-inputs.md).
An authorized invocation suffices. Missing or conflicting authority stops
dependent work.

1. **Supplied inputs.** The active task supplies the prepared source and model,
   the selected package and acceptance scope, the reviewer's identity and basis
   for independence, and the new review identity.

2. **Current records.** For a reconciled candidate, read the current
   `reconciliation.md` and its phase receipt. For an explicitly requested
   review after successful maintenance, read that run's `maintenance.md` and
   `last_success`. Read the existing `review.md` before beginning supersession.
   Select records by their fixed locations and common state. Do not select
   them by run name, timestamp, or historical input path. Keep construction
   and reconciliation accounts separately readable. The candidate can be
   reviewed before publication.

3. **Derived inputs.** Derive identities, area releases, source scope, selected
   groups and Perspectives, subject scope, questions, and construction record
   locations from the prepared context and handoffs. Bind the report location
   and any budget before substantive review.

Independent review requires a separate request. The operator confirms
that the source has remained unchanged since the operation that produced
the candidate.

- **Initial model.** Use the source from construction.
- **Maintained model.** Use the source from the successful maintenance
  run recorded in `last_success`.

Keep the source, model and author records unchanged throughout the review.
Optional Git context alone cannot establish that local bytes match a
revision.

## Ownership And Boundaries

The shared review contract governs independence, gate derivation, report shape
and location, and repair invalidation. This workflow defines the compact review
procedure.

1. **Review evidence.** Read the bound model, selected author records and their
   referenced evidence, eligible source, prior review records needed for
   selection and prior findings, and the runtime contracts selected above.
   Apply the shared contract's basis comparisons when an input claims
   immutable contents. Optional Git history cannot replace current records.
   Follow dependencies into other Perspectives only to interpret claims and
   assess impact.

2. **Reviewer writes.** Write only the current `review.md` assessment and the
   tool-generated validation evidence allowed by the shared contract. New
   modeling, model repairs, reconciliation, and publication remain with their
   authorized owners.

## Procedure

1. **Fix the review basis.** Establish reviewer independence, resolve the
   supplied locators in the prepared model root, and check all bindings
   required by the shared contract. For an initial candidate, verify author
   completion and reconciliation for the complete acceptance scope. When
   maintenance supplies the review basis, verify successful maintenance
   completion and its consistency evidence for that scope.
   Missing required evidence or unresolved required construction work prevents
   a passing review. Return the prerequisite to its owner without completing it
   inside this invocation.

2. **Check conformance and coverage evidence.** Establish current model
   validation and required record checks through the shared contract. Inspect
   the original declared subject scope and any justified changes, then account
   for each selected group's examined subjects, discovered knowledge,
   relationship examination and later amendments, and permitted uninvestigated
   detail. Use retained inventories and handoffs without treating their
   summaries as proof of semantic correctness.

3. **Review the integrated account.** Apply the review perspectives below
   across the selected candidate. Trace consequential propositions and
   relationships to eligible source. Include distinctions that affect identity,
   meaning, or a connection, and relevant claims unchanged by reconciliation.
   Do not add an investigation of failure or implementation detail excluded
   by the area methods. Record the source recheck selection and remaining
   limits. Expand affected checks when a defect calls related knowledge into
   question, without silently expanding acceptance scope.

   For exchanges, read the description and endpoint account together. Can a
   reader follow who sent what to whom, including a reply when the source shows
   one? For local capabilities, the opening sentence should explain when a
   caller would use the offered work. Apply the corresponding local method
   when a description leaves either answer implicit.

4. **Report the decision.** Account for all prior findings on re-review, derive
   the shared gate, and write the report with evidence and repair owners.
   Verify that the candidate, source, and governing inputs still match the
   recorded basis before handing the report to the Human and operator.

### Review Perspectives

- **Supported navigation:** Check that a Human can recognize each subject,
  understand its purpose or responsibility, and follow its connections without
  an Assistant supplying missing graph structure. Judge intention, rule, state,
  and interaction claims against source at their stated scope. Keep distinctions
  needed for those meanings and connections. Do not require fuller Aspect prose
  or a catalogue of uninvestigated detail. Evidence establishes neither unstated
  provider guarantees nor Human-accepted intent.

- **Accountable compact coverage:** Distinguish repository inventory from
  required subject examination and detailed behavioral coverage. Check the
  required subjects and their dispositions, every material unit discovered,
  and the Perspectives and facets required by the compact method. Do not impose
  an obligation to analyze every in-scope source unit. A permitted omission
  cannot conceal a missing premise or a known contradiction.

- **Relationship completeness:** Check the declared source Facets, applicable
  predicates, target scope, and current coverage accounts across every selected
  group. Recheck consequential missing-edge conclusions against eligible source,
  including necessary endpoints absent from the graph. Compare prose-described
  connections with authored claims and inspect multi-target checking focus.
  Verify deferred obligations were resolved by later construction or remain
  visibly incomplete. Passing compilation and a few correct edges do not prove
  that the required connections were discovered.

- **Connected and useful explanations:** Follow canonical ownership and
  dependencies across the selected Perspectives and test the accepted competency
  questions against the retained account. Check that uncertainty and deferred
  ownership remain visible to a reader at the claims that depend on them.
  Apply the [prose comprehension check](../../../../guidance/semantic-modeling-language.md#preserve-meaning-during-a-writing-revision)
  using the phase's examples. Report supported but opaque explanations with the
  passage and the relationship, condition, or consequence the reader must infer.

## Lifecycle And Review

The lifecycle protocol applies to this workflow definition. It assigns no
statuses to the model or report. The shared review contract governs the report's
gate and recommendation and keeps them separate from Human acceptance and
publication. Repairs and affected re-review follow that contract. There is no
automatic independent review of this review report.

## Validation And Handoff

1. **Conformance and record checks.** Resolve the report's references and
   apply the shared contract's required deterministic checks. The record checks
   verify the fixed sections, references, review identity, and conclusion-origin
   table. A failed deterministic check precludes semantic acceptance.

2. **Semantic adequacy.** The reviewer checks that the assessment covers every
   selected Perspective and shared review concern. Check that each actionable
   finding has a stable ID, evidence, consequence, and owner, and that reused
   conclusions retain a valid basis.

3. **Incomplete assessment.** Missing inputs, unavailable prerequisites or
   capabilities, a necessary Human decision, or changed inputs make the gate
   `undetermined` unless a known defect already requires `fail`. Preserve the
   partial report and identify the affected scope.

4. **Handoff.** Return the report path, gate and recommendation, findings and
   limitations, validation references, and the next author, operator, or Human
   action. The operator owns subsequent delivery of the review record.
