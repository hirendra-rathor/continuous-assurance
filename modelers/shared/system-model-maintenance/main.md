# System Model Maintenance

Lifecycle status: `proposed`. Review status: `pending-review`.
The compact entry point and this shared procedure form one definition under the
[Artifact Lifecycle and Review Protocol](../../../guidance/foundations/governance/artifact-lifecycle-and-review.md).

## Operating context

The maintenance executor updates the model for the aggregate committed change
from its last successful baseline B to the target commit T. This artifact
workflow runs interactively or non-interactively with complete input. Its
repository-native updates serve the next maintenance executor and the operator
evaluating the current model and any unresolved work.

## Result and required context

1. **Whole-scope result.** Maintain the whole declared model scope. Write model
   knowledge under `model/` and current cumulative semantic amendments in
   `maintenance.md`. Use the lifecycle tools for the shared metadata, state,
   and validation they own. Keep these paths fixed across runs. Only successful
   whole-scope completion advances `state.yaml:last_success`. Maintenance
   completion requires neither independent review nor Human acceptance.

2. **Required reading.** Read [Prepared Model Inputs](../prepared-model-inputs.md),
   [Model Lifecycle](../model-lifecycle.md), the selected modeler's
   [completion conditions](../system-model-completion.md), and the
   [operation guide](../../../apps/agent-tools/model-lifecycle-operations.md).
   Use the compact entry point's eligibility and local-method routes. Read
   profiles, templates, Markdown conventions and subject methods only for
   affected authoring.

3. **Invocation input.** Use the [transient input template](input.template.yaml)
   as a checklist. Leave normalized facts in the existing baseline and current
   source metadata. Do not retain an input packet.

4. **Baseline and continuation.** The baseline must retain explicit author
   completion, clean committed boundaries, complete conformance and record
   checks, whole-scope coverage, and receipts for the actual resources and
   candidate. A new operation requires the present model to match B's receipt.
   Continuation requires it to match the unfinished checkpoint. A missing
   baseline requires explicit repair or rebuild. Changed resources require an
   explicit compatible update or rebuild. The tools provide no automatic
   migration or checkout.

## Ownership and scope

1. **Reads and writes.** Read the selected source, current model, common
   metadata, construction handoffs, reconciliation, review and maintenance
   assessments, and bounded change and evidence queries. Write only affected
   model knowledge and the fixed records identified above. Preserve original
   construction discovery and unaffected producer provenance. Do not edit
   source, reusable definitions, other models or the clone association.

2. **Scope of investigation and completion.** The four groups are State and
   Subsystem, Architecture, Domain, and Verification. The baseline's source and
   semantic scope govern completion. Use changed files to select what to
   investigate without narrowing the completion obligation. Follow whole-Area
   dependencies and claim relationships into affected consumers inside that
   boundary.

3. **Retaining earlier responsibilities.** Keep earlier responsibilities
   when source changes retire individual claims. If their evidence moves
   beyond the selected paths, record the gap and ask for the new location to
   be added.

## Procedure

For a new attempt with a requested scope addition, translate the responsibility
into literal source and test locations. Pass `--add-scope FILE` to both
planning and begin. Existing broad inventory rules may cover the addition.
If the policy names individual files, draft a target policy with
`inventory propose --add-scope FILE --overrides EXISTING_POLICY`, review it
and supply it with `--policy` to both commands.

1. **Prove B and inspect T before edits.**

   1. **Baseline and target checks.** Run
      `lifecycle maintenance-plan [--target <T>]` against the present B model.
      With no target argument, use the commit the tool returns as T.
      Supply a proposed policy transiently when changing eligibility. The tool
      verifies B's receipt and checks the actual model and resources against
      it. It requires a clean checkout at T on a named branch or a detached
      HEAD and verifies that B is an ancestor of T (B = T is valid). It expands
      membership at B from committed tree objects and at T from current source
      under the selected policy, pruning before descent.

   2. **Plan pages and affected claims.**
      [Collect each plan page once](../../../apps/agent-tools/model-lifecycle-operations.md#collect-the-maintenance-plan)
      and inspect its retained rows for additions, modifications, deletions,
      renames, type changes, membership changes, scope additions, and both
      Aspect and Relationship Claim consumers. Keep any gaps in impact
      analysis open for investigation.

   3. **Questions about changed behavior.** When a filename or its prior
      consumers leave the affected behavior unclear, read the relevant B-to-T
      diff hunks before drafting the worklist. Identify the changed functions
      or declarations and the callers or tests to investigate. For a history
      ambiguity, use `git changes --view history` and `git before` with the
      specific paths and reason. Keep both reads bounded and resolve the
      question within the aggregate B-to-T update.

2. **Begin the attempt and record its work.** Under the single-writer
   assumption, use the prepared source root, the full target commit from the
   plan, and the worker's producer ID.

   ```sh
   "$CA_PYTHON" -I -m continuous_assurance modeler lifecycle begin \
     --source-root "$SOURCE_ROOT" --target "$SOURCE_TARGET" \
     --operation maintenance --producer "$PRODUCER" --exclusive
   ```

   To record the worker's LLM, supply both `--provider` and `--llm`. Carry
   over any scope addition, proposed policy, and explicit modeler selection
   used for planning. At admission the tool repeats the live baseline checks
   and publishes in-progress state before setting the candidate target.

   1. **Worklist for affected claims and new subjects.** Preserve useful earlier
      amendments in `maintenance.md`. Use the diff to frame questions about
      affected claims and their consumers. Record where to look for new subjects
      in changed or newly eligible source, including paths with no prior graph
      links. In Coverage, retain the affected Aspect and Relationship Claim IDs
      from the plan, grouped by changed path or question. Record what remains
      to examine for those claims and any limits on the impact analysis or
      gaps in the evidence. Deduplicate repeated evidence uses. Counts alone
      cannot identify the claims another executor must recheck. Keep the raw
      plan pages transient.

   2. **Policy changes.** If the policy changes, record an explicit decision in
      `maintenance.md` before `inventory-refresh --decision ...`. Apply the
      reviewed policy before the first checkpoint, or retain the draft until
      it is applied. Its recorded digest lets a later worker verify the same
      policy.

   3. **Pre-edit checkpoint.** Save the planned work in `maintenance.md` and run
      `lifecycle checkpoint --action ...` before the first Facet edit so
      another executor can distinguish planned work from completed work. Do
      not reinterpret a later partial candidate as B to reconstruct missing
      planning evidence.

   4. **Added responsibilities.** For each added responsibility, record its
      name, required questions, examined evidence and affected consumers in
      `maintenance.md`. Shallow discovery and deeper examination apply even
      to unchanged files that supported another responsibility. Under Coverage,
      retain the contract's [Scope additions table](../../../contracts/continuous-assurance/model-lifecycle.md#shared-source-inventory)
      with the current attempt and every added responsibility/path pair. Mark
      a row examined only after retaining its supported examination results.
      A repeated, already qualified addition introduces no new obligation.

3. **Investigate the aggregate impact.** Inspect changed evidence and discover
   new eligible subjects, relationships and behavior, including additions
   inside an existing file. Membership equality or an earlier examination
   does not establish coverage of new content. Use file matches as inquiry
   candidates, without matching by line-range overlap. Follow semantic
   dependencies and alternate paths.

   An unmatched file may introduce new knowledge. A rename or matching symbol
   does not prove continued semantic identity. Justify reuse, replacement,
   split, merge and removal from supported meaning.

4. **Update and reconcile affected claims and consumers.**

   1. **How far to follow each path.** At each affected consumer, check
      whether its evidence and dependencies at T still support the facts,
      conditions, and coverage it relies on. If they do, stop following that
      path. Check other paths that could affect the same consumer. Widen the
      inquiry when the evidence or dependencies are unclear.

      If a helper moves, verify its identity and repair affected source
      references. Reuse a caller's account if its evidence at T confirms the
      same responsibility. If the helper gains a state write, check which
      component writes that state and which readers depend on it.

   2. **Claims, anchors, and consistency.** Apply compact's bounded subject
      obligations to changed and new source without exhaustively modeling every
      source unit. Update owning claims, anchors, relationships and affected
      consumers together. Resolve cross-Perspective consistency within this
      invocation without launching separate construction or reconciliation
      workflows. Keep local evidence local, explicitly recheck renamed, deleted
      or shortened anchors, and retain partial results for unsupported
      immutable checks.

   3. **What to retain in the maintenance record.** Keep useful current
      amendments and stable findings in `maintenance.md`. Retire content only
      after establishing that no consumer or unfinished obligation remains.

5. **Checkpoint and recover.** Before each coherent batch, record remaining
   work. After the batch, save remaining work with
   `lifecycle checkpoint --action ...`. When the tool refuses another
   operation, it preserves this checkpoint.

   While the attempt is unfinished, `maintenance-plan` cannot run. A known
   source change at the original target requires reconstruction.

   Before resuming, apply the binding and worklist checks below to determine
   whether a recorded recovery decision and `--recovery` are required.

   1. **Resume command.** To resume the owning attempt after an interruption, use
      `lifecycle begin --operation maintenance --producer PRODUCER --resume ATTEMPT --exclusive`
      with the same source and model directory arguments. The attempt supplies
      the target and the pending union of the qualified scope and its additions.
      Omit `--add-scope` on resume. If supplied, the addition combined with
      the qualified baseline must reproduce the pending union. A supplied
      `--policy` must still match the planned policy for the attempt's pending
      scope.

   2. **Published binding and interrupted edits.** Re-examine the published
      binding. If the expanded binding was saved and the checkpoint still
      predates it, record the verified expansion and remaining examination in
      `maintenance.md`, then resume with `--recovery` naming that decision.
      Re-examine interrupted edits against the retained obligations.

   3. **Loss of the plan pages.** If only the transient plan pages are gone,
      continue from the checkpointed worklist.

   4. **Missing or insufficient worklist.** If the retained worklist is missing
      or cannot identify the remaining claims and discovery obligations, identify
      that evidence gap explicitly. Re-examine the committed B-to-T changes
      and current model, widening the affected scope where the missing baseline
      analysis leaves uncertainty. Record the resulting obligations and
      recovery decision in `maintenance.md` before resuming with `--recovery`.
      Missing planning evidence never establishes an empty worklist. If the
      required support cannot be re-established, preserve the candidate and
      report the explicit rebuild needed.

   Abandonment requires retaining the attempt's outstanding obligations and
   leaves the candidate unqualified until an explicit rebuild.

6. **Complete the whole obligation.**

   1. **Validate and self-review.** Before the validation checkpoint,
      [check the new source citations](../../../apps/agent-tools/model-lifecycle-operations.md#author-and-validate)
      in the affected Facets and `maintenance.md` against T. Refresh
      membership, validate the current candidate, resolve required findings
      and perform bounded author self-review. In Coverage, account for
      unchanged reuse, direct consumers, dependencies, new subjects and limits.
      In Validation, record the consistency and self-review judgment.

   2. **Finish and advance the baseline.** Run
      `lifecycle finish --self-review pass --action ...`. The tool rechecks
      source, records, candidate and resources before it publishes state last.
      Only successful whole-scope completion advances B to T. A justified
      no-change result qualifies under the same conditions. A prior independent
      review becomes stale when its basis changes. A new review requires
      separate authorization and does not control baseline advancement.

## Outcomes and handoff

1. **Current semantic record.** The fixed record uses Outcome, Basis, Coverage,
   Validation and Unresolved Findings. Retain cumulative current coverage
   amendments across runs. Keep a per-run timeline out of this record.

2. **Attempt status.** State distinguishes in-progress, complete, failed and
   abandoned attempts. `last_invocation` separately records refusal. Use
   `lifecycle fail` to retain a known failed attempt. After a process crash,
   the durable in-progress state prevents readers from treating the candidate
   as qualified. The old baseline receipt serves only as evidence of earlier
   completion. It cannot restore overwritten model content.

3. **Successful completion.** Success requires complete current checks and no
   unfinished required work. A source or model change discovered before final
   publication prevents success.

4. **Operator handoff.** Name the actual missing evidence, source mismatch,
   scope decision, failed check or interrupted work and the action its next
   owner must take. If the workspace cannot be safely identified, return the
   diagnostic in the active task and leave files untouched. Hand the operator
   the current model and record paths, outcome, scope qualifications and
   next action.
