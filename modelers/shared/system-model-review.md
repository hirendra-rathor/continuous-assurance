# System Model Review Contract

Use this contract through the selected modeler's System Model Review workflow.
The reviewer independently assesses a reconciled candidate, or a successfully
maintained candidate when review is explicitly requested. The author and repair
owner use the report to address findings. The Human uses it to decide acceptance.
The [completion contract](system-model-completion.md) defines what construction
and reconciliation must complete. This contract governs the review basis,
findings, gate, and reuse of conclusions. Publication requires separate authority.

## Assignment And Scope

1. **Independent reviewer.** Assign a reviewer who did not author, reconcile,
   or maintain the candidate under review. A separate agent context can provide
   that separation. Supply the candidate, governing instructions, and retained
   evidence without the author's private reasoning. The reviewer may use author
   self-review and reconciliation findings as inputs and must exercise
   independent judgment.

2. **Acceptance scope.** Review the complete declared acceptance scope, including
   relevant unchanged claims, coverage dispositions, and relationships across
   its Perspectives. A reconciliation diff can guide where to start. It cannot
   limit this scope. The scope may contain fewer than four Perspective groups when
   that is the declared deliverable. An arbitrary sample cannot establish final
   review of a larger deliverable. Read outside consumers when needed to assess
   a dependency. Return a scope decision when their unresolved meaning prevents
   a sound conclusion inside the supplied boundary.

3. **Author completion.** Before semantic review, establish completion on the
   basis that applies to the candidate.

   - **Reconciled candidate.** Establish author completion for every selected
     construction group and reconciliation of the same candidate and scope.
     Use the handoffs' coverage, self-review, and validation evidence.
     Populated files alone cannot establish completion. A focused reconciliation
     is insufficient when it leaves consistency questions required by the
     acceptance scope unchecked. Even an unchanged candidate needs
     reconciliation evidence. If it is missing, return the unmet prerequisite
     to its owner. The reviewer has no authority to perform reconciliation.
   - **Maintained candidate.** For an explicitly requested review after
     maintenance, use the successful run's completion, consistency, coverage
     qualifications, and current validation evidence. This basis requires no
     new construction or reconciliation handoffs at the maintenance target
     revision. Review is separate from maintenance baseline advancement.

## Review Basis

The operator supplies the selected model and keeps its model files, author
records, source evidence, resources, and root binding unchanged during review.
The workflow must match the context's modeler reference. The reviewer records
the stable-input assumption and provenance limits. A Git revision alone cannot
establish all the bytes the reviewer observed. Review and validation writes stay outside
`model/` and leave the review target unchanged.

1. **Report bindings.** Bind the report to all of the following.

   - The selected model root, source repository, modeler, and Perspective
     identities, with subject scope and competency questions from construction
     records.
   - The construction and reconciliation records, or the successful maintenance
     run record and retained prior evidence, that support the complete
     acceptance scope.
   - The selected source roots, file scope, and local-file or immutable evidence
     actually consumed, together with the expected committed-source basis and
     boundary checks. Record any optional descriptive Git context separately.
   - The modeler package and Semantic Area releases and the tooling and
     instruction resources used for this review.
   - Current deterministic validation references and, when reassessing a
     repaired candidate, the immediately preceding review.

2. **Filesystem candidate and source.** An uncommitted candidate is eligible
   for the filesystem procedure. The modeled source must pass the
   whole-repository entry and completion checks for the candidate's expected
   commit. Review can proceed without catalog entry or publication. Compact
   modeling uses the prepared lifecycle invocation through
   [Prepared Model Inputs](prepared-model-inputs.md).

3. **Claims of immutable provenance.** Before relying on an input's claimed
   immutable revision, establish that the consumed bytes correspond to it.
   Consume the input through a provider bound to that revision, or compare
   the prepared files with it using read-only checks. This rule applies to
   candidate model and author records, source evidence, and modeler, area,
   and tooling resources whenever their binding claims immutable contents.

   Record the observed check and covered paths separately from the operator's
   stability assurance. A mismatch or unavailable check leaves that immutable
   basis undetermined. Do not report it as verified provenance. Optional Git
   context on a local-file basis makes no claim of immutable contents and
   needs no comparison.

4. **Entry and completion checks.** Follow [Model Lifecycle](model-lifecycle.md)
   for these checks and the compact candidate and resource receipts. Use
   `lifecycle begin` before writing the current assessment. If the basis is
   known to have changed or is ambiguous, stop drawing affected conclusions.
   The operator must supply stable inputs and the reviewer must repeat
   affected work. A package label or Git HEAD alone cannot prove that the
   bytes stayed unchanged.

5. **Validation evidence.** Use `lifecycle validate` for current conformance
   and usable record evidence. The tool retains complete actionable diagnostics
   and explicitly identifies skipped checks in `validation.yaml`. Each
   construction and reconciliation phase retains its own receipt in
   `state.yaml`. Current validation cannot establish those earlier completion
   facts. Partial or unsupported required checks cannot establish a pass.

## Review Responsibilities

Judge these concerns together using the selected modeler's evidence and
coverage rules. Re-evaluate them independently even when self-review reported
success. The selected modeler's knowledge purpose and Semantic Areas determine
the required depth. Review the accuracy and completeness of that account without
requiring detail that its governing model deliberately leaves to later
investigation.

| Concern | Review decision |
| --- | --- |
| Accuracy and support | Do retained propositions follow from eligible evidence at the asserted level, with the conditions needed for their meaning or connections and their source boundaries preserved? |
| Coverage | Does the retained account substantiate the modeler's completion dimensions, including active relationship discovery and supported missing-edge conclusions, without hiding required unfinished work or treating an inventory as proof of examination? |
| Ownership and coherence | Do claims have canonical owners and interpretable relationships, and do the selected Perspectives agree about identity, responsibility, state, sequence, and dependency? |
| Inference and uncertainty | Are inferred intentions, assumptions, contradictions, excluded evidence, and remaining gaps visible at the claims that depend on them? |
| Usefulness | Can the intended reader answer the accepted competency questions and follow the model to its evidence without supplying a missing premise? |

Review all selected Perspectives and their coverage accounts.

1. **Source rechecks.** Direct rechecks may prioritize consequential claims,
   uncertain inferences, conditions that qualify retained claims or
   connections, and cross-Perspective connections. Explain the selection and
   its limits. Checking coverage evidence is distinct from independently
   reconstructing every source claim. A few successful traces or passing
   deterministic checks cannot establish semantic completeness.

2. **Related claims.** Expand a recheck within the authorized scope when a
   defect undermines related claims.

If the available evidence or budget cannot support a required conclusion,
leave it undetermined.

## Findings And Gate

1. **Finding and repair owner.** Give each finding a stable ID and preserve
   it through repairs and re-review. Name the affected claim or record, the
   supporting source or contract location, the problem and its consequence,
   the owning author or reconciler, and the correction or decision needed.

2. **Effect on acceptance.** Distinguish findings that prevent acceptance
   from non-gating observations. A permitted, accurately exposed gap is not
   automatically a defect. A gap that violates completion or conceals
   unsupported knowledge is a defect.

Use the [gate and recommendation meanings](../../guidance/foundations/governance/artifact-lifecycle-and-review.md#four-independent-axes)
without assigning lifecycle metadata to the model. Derive the gate from the
whole bound acceptance scope. Use the [completion evidence](#assignment-and-scope)
for the candidate under review. An initial model requires construction and
reconciliation evidence. For a maintained model, use the successful
maintenance run and its supporting records.

| Gate and recommendation | Required basis |
| --- | --- |
| `pass` / `accept` | The required completion evidence is current, deterministic checks pass, every review concern is accounted for, and no unresolved finding prevents acceptance. |
| `fail` / `revise` | A supported defect or a completed deterministic check's conformance failure prevents acceptance. Record any other concerns that could not be assessed. |
| `undetermined` / `defer` | Missing or ambiguous input, missing completion evidence, unavailable evidence or capability, a changed review basis, an exhausted budget, or a necessary Human decision prevents a sound gate. Name the condition and owner. |

A known acceptance-preventing defect keeps the gate at `fail` even when other
work is incomplete. A partial review never passes. The reviewer records the
gate and recommendation for this candidate. The Human separately decides
acceptance, intended behavior, and publication under their governing contracts.
Leave the target's lifecycle and review metadata unchanged.

## Report And Repair

The reviewer writes only the assessment and tool-owned current evidence. Model
repairs, another review, delivery, acceptance, and publication each require
their separately authorized owner. Do not edit source, model, or author handoffs.

1. **Report location.** Use the fixed `<model-root>/review.md` outside model
   knowledge. The latest review phase in `state.yaml` identifies the aggregate
   current assessment. If the workspace is not safely bound, return the
   partial assessment in the active task. Do not write it elsewhere.

2. **Review identity and supersession.** Supply a new review identity and
   explicitly supersede the preceding identity. The tool captures prior
   conclusion origins before edits and rejects conflicting identities or lost
   origins. No historical review directory or deleted-report link is required.

Use the following fixed sections in the report. Preserve prior finding
dispositions with their handles.

| Section | Required account |
| --- | --- |
| Outcome | Gate, recommendation, complete acceptance scope and next action. |
| Basis | One `Review identity: <id>` and `Supersedes: <prior-id-or-none>`, reviewer independence and relevant prerequisites. State owns normalized source/candidate/release evidence. |
| Coverage | Conclusions for every concern, actual source rechecks and limits; the conclusion-origin table below preserves carried knowledge. |
| Validation | Current deterministic checks, self-review of the assessment, reuse judgments and explicit supersession. |
| Unresolved Findings | Stable finding handles, support, consequence, repair owner and current disposition. State explicitly when none remain. |

Use the following table under Coverage to record live conclusion origins.
Do not use it as a history of review passes.

| Conclusion | Origin reviewer | Origin candidate | Origin scope | Origin resources | Origin independence | Disposition | Current judgment |
| --- | --- | --- | --- | --- | --- | --- | --- |

1. **New conclusions.** Use the current attempt's checkpoint candidate and
   resources, reviewer identity, and independence basis from the `review_basis`
   returned by `lifecycle begin`. Copy its scope label, which includes both
   repository scope and selected groups.

2. **Carried conclusions.** Preserve all six origin columns, even when the
   new reviewer withdraws or replaces a conclusion. Explain the current
   judgment to reuse, withdraw, or replace it against the current candidate.

Use `current`, `reused`, `withdrawn`, or `replaced` for Disposition. The tool
checks identity and origin consistency. The reviewer decides whether the
evidence supports the conclusion.

### Recording The Outcome

Do not supply `--self-review pass` to manufacture semantic acceptance.

1. **Known gating defect.** Use the shared `fail` / `revise` outcome and retain
   the failure and next action through `lifecycle fail`.

2. **Complete passing assessment.** Finish with
   `lifecycle finish --review-identity ... --supersedes ...`. Omit the
   supersedes option for the first review.

State binds the latest aggregate decision and its applicability.

### Re-review And Reuse Of Conclusions

After repair, the author validates changed artifacts and rechecks affected
consumers. A change to a claim, evidence, scope, governing contract, or
dependency invalidates the affected conclusions.

1. **Repaired claims and prior findings.** Compare the new candidate and
   handoffs with the preceding report, account for every prior finding, and
   review repaired claims and their affected consumers.

2. **Reuse of other conclusions.** Reuse a conclusion only after establishing
   that its target and dependency basis is unchanged. Do not automatically
   repeat every review concern over the entire corpus.

If the effect of a change cannot be bounded, widen the review or return the
unresolved scope decision. The new aggregate gate binds the complete dependency
set and identifies both new conclusions and conclusions carried forward from
the earlier report.
