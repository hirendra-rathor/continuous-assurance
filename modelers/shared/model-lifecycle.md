# Model Lifecycle

Use this procedure through the selected construction, reconciliation, review,
or maintenance workflow. It implements
[Model Lifecycle](../../contracts/continuous-assurance/model-lifecycle.md) for
the selected model workspace. Common facts have one owner. The agent writes the
semantic account, while Agent Tools writes normalized metadata and evidence.
The [operation guide](../../apps/agent-tools/model-lifecycle-operations.md)
supplies the public commands and diagnostics.

## Bind and begin

The modeling CLI prepares the selected model directory. The operator identifies
the source scope and operation and declares the single-writer assumption.

1. **Attempt entry and admission checks.** Use `lifecycle begin --exclusive`
   before changing any candidate or semantic record. A combined workspace
   preparation returns the already-started first attempt. Continue that attempt
   directly. Supply the executor identity and optional actual LLM identity
   separately from the installed package and Area releases. Tooling checks the
   observed source, binding, selected versions, previous phase receipts, and
   any unfinished owner. It writes in-progress state before candidate changes.
   A refusal changes only `last_invocation` when the workspace is safely
   identified. It cannot replace the unfinished attempt or baseline.

2. **Perspective declarations.** Group entry initializes the Perspective
   identities and releases in `model/corpus-context.yaml`. For example, the Architecture
   Perspective has ID `perspective:architecture` in every model. Use these local IDs for
   dependencies. The selected workspace supplies the system for every Perspective. When authoring
   fields such as `depends_on`, update the existing Perspective entry by
   identity rather than appending a second declaration.

3. **Prerequisite handoffs and phase receipts.** Construction uses the selected
   group's existing handoff prerequisites. The phase's decision, scope, source
   observations, resources, and record digest in `state.yaml` establish its
   completion evidence. A mutable `validation.yaml`, a directory, or a
   Perspective declaration cannot replace that receipt.

4. **Initial maintenance baseline and review scope.** Reconciliation of a
   subset remains useful. The initial maintenance baseline requires completion
   of all four groups followed by reconciliation over the complete declared
   source scope. Review requires reconciled acceptance scope or a successful
   maintained scope.

5. **Source observations and working files.** The CLI reads source from disk.
   It records the available Git facts at each group entry and at reconciliation
   entry and finish. A clean detached commit can establish a baseline. Dirty
   Git needs informed consent. Non-Git directories, unborn HEAD and consented
   working files can finish modeling without a maintenance baseline. Keep
   plain-directory and unverified Git observations distinct. `--local`
   explicitly selects working files even on clean Git.

6. **Resource compatibility and rebuilding.** A contract/resource mismatch
   requires an explicit compatible update or rebuild. Changing the LLM alone
   does not. Preparation preserves old content and performs no automatic
   migration. The operator may discard an older corpus and prepare an empty
   model when rebuilding. No lossless migration is required.

## Inventory and evidence

All paths are repository-relative, including a narrow scope's prefix.

1. **Eligibility policy and inventory boundaries.** Select a source eligibility
   policy once in `source-inventory.yaml`. Keep the existing `file_groups`,
   `paths`, kind, category, classification basis, selection, reasons, and
   mixed-source regions needed to explain that policy. Prefer recursive
   `directories` and component `globs` for broad membership. Explicit pruning
   of virtual environments, dependency trees, or generated output records the
   root and reason before descending. It never lists their descendants. Git
   metadata, the selected model, nested repositories, and symlinks remain hard
   boundaries.

2. **Refresh and selection rules.** Refresh through
   `lifecycle inventory-refresh`. Query bounded files, groups, boundaries, or
   summary pages. Highest broad priority wins. Exact files override broad rules.
   Equal conflicts remain unresolved. A pruned boundary cannot be rescued by an
   exact inclusion.

3. **Group eligibility.** Use `group_selection` only for a real eligibility
   exception. Do not use it to track which group examined a file. The selected
   modeler's source policy owns eligibility by group. Apply Compact's
   [eligibility matrix](../compact/methodology/main.md#source-eligibility-and-coverage-evidence)
   when using that package.

4. **Current membership and examination.** Tooling re-expands membership at the
   current source/resource/policy basis. A stored `enumeration_complete: true`
   cannot qualify a changed basis. Resolve unmatched paths and unreadable
   relevant content before completion. Eligibility never proves discovery or
   examination. The handoff owns pending questions, examination dispositions,
   useful reuse, and the selected investigation limits.

5. **Choosing and creating evidence anchors.** Choose evidence anchors only
   when a claim or unfinished obligation consumes them. Use
   `lifecycle reference` to create a deterministic ID, path title, Repository
   binding, and optional range in `model/source-references.yaml`. Select paths
   from the inventory and ranges from numbered source already examined.
   Complete any read needed to establish the range before issuing the reference
   call. Use the actual `corpus:` identity in Aspect or Relationship Claim
   support.

6. **Anchor identity, revision, and removal.** There is no semantic file-alias
   registry. Explicitly repair an existing identity after a rename or range
   change and recheck every affected consumer. Do not silently redirect it.
   Immutable evidence retains its revision contract. Unsupported external
   checks stay partial. Collection removes only anchors with no current model
   or semantic record consumer after current checks pass.

## Semantic records and checkpoints

1. **Record paths, sections, and formats.** The fixed owners are four
   `construction/<group>/handoff.md` files, `reconciliation.md`, `review.md`,
   and `maintenance.md`. Create each lazily when its operation starts. Keep
   `Outcome`, `Basis`, `Coverage`, `Validation`, and `Unresolved Findings` as
   the five second-level sections. Markdown carries the questions, judgment,
   scope and recovery reasoning consumed by another executor. YAML carries
   metadata, state and tool evidence. Do not embed duplicate input packets,
   source ledgers, or successful-report histories in either format.

2. **Links to records and source.** Use `.assurance/` in links to model content
   and lifecycle records. Other relative links name source entry points.
   Mention future workflow records in inline code until they exist. The current
   `validation.yaml` is the only pending record link allowed while its owning
   operation prepares the checks.

3. **Construction and reconciliation records.** Construction preserves its
   declared subject table **before examination**, then updates subject
   dispositions, relationship examination, and concrete unfinished questions.
   Link retained accounts and state common depth limits once. No ordered
   traversal journal or duplicate subject explanation is required.
   Reconciliation preserves that discovery account and owns its separate
   consistency assessment.

4. **Maintenance amendments.** Maintenance preserves current useful amendments,
   with stable subject/finding handles, support, affected consumers, limits,
   and unresolved work. It may retire an amendment only after explicitly
   judging that it has no remaining consumer. Repeated runs do not replace
   cumulative knowledge with the latest diff summary.

5. **Checkpoints and resumption.** Record remaining obligations before each
   coherent editing batch, then run `lifecycle checkpoint` after it. On
   interruption, resume the owning attempt explicitly under the same
   single-writer assumption. A start without a finish is incomplete. Read the
   existing handoff, re-examine edits after the last saved action and continue.
   An observed source change requires fresh construction. Resource drift
   requires a compatible update or rebuild. A different phase cannot take over
   unfinished work.

6. **Abandonment.** `lifecycle abandon` requires the owning record to preserve
   the reason, remaining obligations, and rebuild consequence. Abandonment
   leaves partial files unqualified. The baseline provides evidence but does
   not back up the old files.

### Repair and recovery within an attempt

1. **Repairs within the attempt's authority.** An active construction or
   reconciliation attempt may make the bounded repairs that its workflow
   authorizes, including permitted corrections at prerequisite Facets. The same
   attempt owns the repair, its evidence and affected-consumer checks. Record
   the amendment and any disposition of an earlier obligation in the active
   semantic record. Preserve the earlier handoff and phase receipt. Checkpoint
   the corrected candidate and finish only after the current scope is complete
   and its checks pass. This does not re-enter the earlier phase or claim that
   its original receipt validates the edited candidate.

2. **Blocked repairs and operator recovery.** When the necessary work exceeds
   the workflow's repair permission, retain the missing subjects or
   examination, their construction owner, and the completion consequence.
   Checkpoint the unfinished attempt with that next action, report a blocked
   workflow outcome, and return the recovery decision to the operator. The
   operator may supply missing evidence or a decision that permits resumption
   within the existing boundary.

3. **Fresh construction.** If fresh construction is necessary, the supported
   route is explicit abandonment and rebuild. Preserve required knowledge
   outside the managed model, select a new empty model root, and prepare and
   construct it under
   [Model Lifecycle](../../contracts/continuous-assurance/model-lifecycle.md).

Do not finish with a required obligation aimed at a current or earlier group,
and do not invoke another phase against the unfinished attempt. There is no
in-place phase suspension or completed-group re-entry procedure.

## Validate and publish completion

1. **Validation, failures, and reuse.** Use `lifecycle validate` for the
   required checks. Its response contains check summaries. When it reports
   `fail`, immediately read the findings through bounded
   `lifecycle diagnostics` pages. Repair the reported cause before retrying the
   failed operation. Reuse passing results while their inputs remain unchanged,
   retaining the workflow's required checkpoint and completion checks.

2. **Current validation and phase receipts.** Current `validation.yaml` retains
   source/model/record coverage, skipped checks, limits, and all actionable
   diagnostics. Repeated checks replace it. Completion also keeps the selected
   phase's own compact receipt in `state.yaml`. Later validation cannot erase
   that earlier evidence.

3. **Completion on accepted working files.** For accepted working files,
   `pass-with-source-limitation` permits completion when model and record
   checks pass. The source check still reports the missing committed baseline.

4. **Finishing the attempt.** Complete the semantic account and bounded
   self-review, then use `lifecycle finish --self-review pass --action ...`.
   The tool rechecks the current candidate, record links, owning-group source
   eligibility, source boundaries, and actual resources before publishing final
   state last. A structural pass never supplies the author's semantic judgment.
   Failure preserves the current attempt's action and earlier baseline without
   exposing partial bytes as the baseline model.

5. **Baseline advancement and independent review.** Only whole-scope initial
   reconciliation or successful maintenance advances `last_success`.
   Independent review is separate. Changes after review make its applicability
   stale. A later reviewer preserves each carried conclusion's origin and
   explicit current reuse judgment under the review contract.

6. **Runtime qualification and graph inspection.** A verified runtime
   qualification requires matching source, candidate, resources and completion
   evidence. Graph inspection can serve readable scopes with their limitations.

The managed set has at most thirteen records, counting three model metadata
files, the shared inventory and state, seven semantic records, and current
validation. Model Facet Markdown contains the modeled knowledge and is counted
separately. Keep explicit exports and measurement logs outside the selected
model. A timestamped history is optional.
