# Model Lifecycle Operations

The model lifecycle commands record progress from the start of a system
modeling operation through validation and completion. The [workflow procedure](../../modelers/shared/model-lifecycle.md)
defines the author’s responsibilities, and the [lifecycle contract](../../contracts/continuous-assurance/model-lifecycle.md)
defines the records used to resume or verify the work.

Run `"$CA_PYTHON" -I -m continuous_assurance modeler lifecycle` with the
selected interpreter. Each operation accepts absolute paths from any working
directory.

- **Workspace selection.** In Git, operations use the source worktree and
  the model registered for its clone. Outside Git, pass the explicit
  `--model-directory` on each call. The commands leave the current branch
  unchanged and provide no lock against other writers.
- **Diagnostics.** An unusable prerequisite stops dependent work. Validation
  continues independent checks on the source and records, reports their
  diagnostics together and identifies skipped checks. Unsupported evidence
  cannot produce a pass. Save diagnostic exports and measurement logs
  outside the managed model directory.

## Prepare and begin

1. **Workspace preparation.** Run `ca modeler workspace prepare` for the
   selected source. Preparation selects the installed default for a new model and
   preserves the declared layout of an existing lifecycle workspace. Supply the source
   Repository ID. New setup derives the repository title, name, and available canonical
   remote. Supply `--system-title` if the system should display a different title.
   Git supplies the branch name when there is one.
   Omit `--branch` for a detached HEAD or a directory outside Git. Use it to check a
   known branch declaration.

   For an SSH remote that uses an unqualified host alias, supply `--repository-url`
   when canonical immutable evidence is needed. The tool does not persist the alias as
   an HTTPS Repository identity.

2. **Source target and modeler selection.** `--target` selects a full source commit.
   Initial committed work defaults to HEAD and later construction checks the
   established target. When preparation and begin run separately, the first group
   records the source it actually starts modeling. If the checkout changed after
   preparation, the first group admits it again. A directory outside Git, an unborn
   HEAD or an accepted dirty checkout uses working files. Pass `--accept-dirty` only
   after the user accepts the rebuild consequence. A clean detached HEAD can qualify
   a baseline.
   `--modeler-root` selects a supplied installed package.

3. **Workspace preparation and attempt entry.** `--exclusive` declares the caller’s
   single-writer assumption. It does not acquire a lock. Replace `PROVIDER` and
   `MODEL` with the actual executor values, or omit both options. Supply `--provider`
   and `--llm` together. They record the executor separately from contract versions.
   These options belong to `lifecycle begin`.

   ```sh
   "$CA_PYTHON" -I -m continuous_assurance modeler workspace prepare \
     --source-directory /absolute/source --source-scope . --modeler compact \
     --repository-id repo:example
   "$CA_PYTHON" -I -m continuous_assurance modeler lifecycle begin --source-root /absolute/source \
     --operation state-and-subsystem --producer author-context --exclusive \
     --provider PROVIDER --llm MODEL
   ```

   The begin result returns `attempt` and the fixed semantic `record`. Record the
   attempt in the active task. Perspective releases are added from installed manifests
   when a group begins. Dependencies stay explicit. The combined
   `workspace prepare --begin-construction PRODUCER` call records only the producer ID
   and starts the first attempt. Use that returned attempt.

   Before edits, state is durably in-progress. Refusal reports its diagnostic and
   updates only `last_invocation` when safe. Missing/mismatched releases require an
   explicit compatible update or rebuild. The command preserves existing model data
   when it rejects a selection.

4. **Committed-source admission and recovery.** Committed admission also checks
   whether ordinary filesystem bytes can represent the selected commit. Clear
   `assume-unchanged`/`skip-worktree` flags and use a checkout without line-ending,
   filter, identifier, or encoding transformations before retrying a fidelity
   refusal. These are whole-repository checks. Selecting a narrower scope does not
   bypass them. Ignored untracked files remain excluded from committed evidence,
   including when a broad directory policy includes their parent. A committed file
   or committed exclusion boundary must account for each exact selector. A local
   untracked observation cannot satisfy it, even when the selector excludes the
   file. The [proposal guide](inventory-proposals.md) explains how to repair or
   regenerate a policy that names local files.

## Verify an imported model locally

After selecting a completed model whose passing records came from another
installation or directory, exclude other writers and run the local verification
command. The command uses the model registered for this source clone. Supply
`--modeler-root` when selecting a separate modeler package.

```sh
"$CA_PYTHON" -I -m continuous_assurance modeler lifecycle verify-local \
  --source-root /absolute/source --exclusive
```

1. **Interpret the verification result.** The command verifies current
   source/storage applicability, reruns model policies and record checks, and
   publishes private local provenance after confirming stable inputs. It leaves
   model records unchanged. Baseline verification additionally requires the same
   source revision, complete construction and reconciliation, and the full required
   record set. `baseline_verified: false` leaves that separate claim untrusted.

   The command verifies deterministic conformance. It does not authenticate an author's
   identity or replace semantic review.

2. **Recover from verification failure.** A failure reports diagnostic codes.
   `validate-model` provides full model diagnostics, while the owning workflow
   repairs lifecycle records. A stale or incomplete attempt must be completed
   through that workflow.

3. **Receipt locations and re-verification.** Private receipts live in
   `~/.continuous-assurance/state/validation/<clone_id>/`. Each names the checked
   source worktree, model path and purpose. Explicit non-Git sources use receipts
   directly under `state/validation/`. On POSIX a receipt has mode `0600` in a
   `0700` directory. Removing the receipts or moving the model requires another
   explicit local verification. Ordinary browsing never creates or repairs them.

## Shared inventory

All selectors and outputs use repository-relative paths.
Directories whose names start with a dot, such as `.factory`, `.github`, and
`.venv`, are automatically excluded at every depth. Queries report each stopped
boundary without listing or counting its descendants. Regular dotfiles remain
available for classification. These exclusions apply even to an explicitly
selected hidden scope and cannot be overridden by an inclusion selector.

Inventory refresh and query, diagnostics, and maintenance planning accept `--limit`,
`--max-bytes` and `--cursor`. Repeat a paged read with its returned cursor. Other
lifecycle operations do not accept paging controls. Validation accepts `--max-bytes`
for its summary. Source/policy changes invalidate the cursor.

1. **Supply or reuse an inventory policy.** Prepare an explicit policy outside the
   model directory using the source-inventory schema. To start from conventional
   file roles, use the optional [inventory proposal](inventory-proposals.md), review
   its exceptions and selections, then pass the reviewed policy to
   `inventory-refresh --policy`. An existing policy can go directly to refresh. An
   explicitly supplied policy must be a valid source-inventory document. Empty,
   scalar, or list input is rejected. Omit `--policy` to reuse the saved policy.

2. **Selectors and eligibility.** Recursive `directories`, exact `paths`, and component `*`, `?`, `**` globs
   share the same precedence. No braces, negation, or shell extensions are accepted.
   An exact inclusion below a pruned directory reports a conflict. Mixed-source
   `regions` require exact paths. `group_selection` changes eligibility only, never
   examination.

   The example selects a Python fixture and prunes its dependency and cache
   directories. Do not copy it to an unrelated repository without selecting its
   intended eligibility boundary.

   ```yaml
   schema: https://hirendra-rathor.github.io/continuous-assurance/schema/agent-tools/source-inventory
   enumeration_complete: false
   boundaries: []
   prune:
   - globs: ['**/node_modules', '**/__pycache__']
     reason: Selected dependency and generated cache boundary.
   file_groups:
   - globs: ['**/*.py']
     kind: regular-file
     category: production-source
     classification_basis: Selected Python fixture source policy.
     selection: included
     selection_reason: Executable source within the declared scope.
   - globs: ['**/test_*.py']
     priority: 10
     kind: regular-file
     category: test-source
     classification_basis: Fixture test naming policy.
     selection: included
     selection_reason: Executable checking evidence.
   - globs: ['**/*.md']
     kind: regular-file
     category: other
     classification_basis: Descriptive documentation.
     selection: excluded
     selection_reason: Does not supply source-derived support.
   ```

3. **Refresh and query membership.** Use `files`, `groups`, `boundaries`, or
   `summary`. `--prefix`, `--category`, and `--selection` bound the question.

   ```sh
   "$CA_PYTHON" -I -m continuous_assurance modeler lifecycle inventory-refresh --source-root /absolute/source \
     --attempt ATTEMPT --exclusive --policy /absolute/temporary/policy.yaml
   "$CA_PYTHON" -I -m continuous_assurance modeler lifecycle inventory-query --source-root /absolute/source --view summary
   "$CA_PYTHON" -I -m continuous_assurance modeler lifecycle inventory-query --source-root /absolute/source \
     --view groups --group architecture --selection included --limit 25 --max-bytes 12000
   ```

   Refresh checks the common policy and every group override from one observation. The
   saved complete flag is true only when all profiles are complete. A group query
   reports that group’s completeness and verifies it against the same shared receipt,
   so a faithfully recorded incomplete profile can be verified without being complete.
   Unmatched, conflicting, unreadable or unobserved requested entries prevent complete
   membership.

4. **When the policy changes.** A later policy change requires its decision
   and resulting examination obligations in the owning semantic record. Keep the
   decision text on one unwrapped line in that record and pass it unchanged to
   `--decision`. Matching includes whitespace. In the example below, the author has
   recorded `Include src/native C sources and examine their subsystem responsibilities.`
   and revised the policy.

   ```sh
   "$CA_PYTHON" -I -m continuous_assurance modeler lifecycle inventory-refresh --source-root /absolute/source \
     --attempt ATTEMPT --exclusive --policy /absolute/temporary/revised-policy.yaml \
     --decision 'Include src/native C sources and examine their subsystem responsibilities.'
   ```

Maintenance must use the policy selected in its pre-edit B/T plan. Record checks
separately test the citing group's eligibility, source containment, tracked
membership and inclusive line ranges.

## Author and validate

1. **Write Facets and semantic records.** Write Facet Markdown directly. The fixed
   semantic owner may be edited directly within the begun operation, or installed
   atomically from transient Markdown.

   In handoffs and assessments, use `.assurance/` in links to model or lifecycle files,
   such as `[support](.assurance/model/architecture/context.md)`. Other relative links
   select source paths. Name future workflow records in inline code until they exist.
   An actual record link must resolve.

2. **Check maintenance citations at the target.** When drafting a maintenance
   citation, take its first and last line numbers from the supporting passage at the
   selected target. `lifecycle reference` checks the inclusive range when it creates
   a Facet's source anchor. For a direct link in `maintenance.md`, check the linked
   path and fragment before full validation. This check for `src/worker.py#L10-L24`
   exits unsuccessfully if the file is missing or either endpoint falls outside its
   lines. It counts a final line without a newline.

   ```sh
   awk -v first=10 -v last=24 'END { exit !(1 <= first && first <= last && last <= NR) }' \
     < "$SOURCE_ROOT/src/worker.py"
   ```

   Correct the link to the lines that support the claim. Checkpoint any corrections and
   run the full validation on that candidate.

3. **Source anchor identities and collection.** Reference creation chooses a
   stable ID from the path/range and serializes the catalogue. `--identity`
   explicitly repairs an existing anchor. This does not establish semantic support.
   Use the returned identity in the actual citation. `collect-references` checks
   current records first and removes only anchors absent from model and semantic
   records, including unfinished obligations.

4. **Record writing, source anchors, checkpoints, and validation.** A checkpoint
   saves the current candidate and records basis with its recovery action.

   ```sh
   "$CA_PYTHON" -I -m continuous_assurance modeler lifecycle record-write --source-root /absolute/source \
     --attempt ATTEMPT --exclusive --content /absolute/temporary/handoff.md
   "$CA_PYTHON" -I -m continuous_assurance modeler lifecycle reference --source-root /absolute/source \
     --attempt ATTEMPT --exclusive --path src/worker.py --start 10 --end 24
   "$CA_PYTHON" -I -m continuous_assurance modeler lifecycle checkpoint --source-root /absolute/source \
     --attempt ATTEMPT --exclusive --action 'Examine cancellation and preserve the pending recovery question.'
   "$CA_PYTHON" -I -m continuous_assurance modeler lifecycle validate --source-root /absolute/source --attempt ATTEMPT --exclusive
   ```

5. **Validation summaries, findings, and skipped checks.** `lifecycle validate`
   returns check summaries and a pointer to `lifecycle diagnostics`. After a `fail`
   result, read the retained findings immediately without rerunning validation.

   ```sh
   "$CA_PYTHON" -I -m continuous_assurance modeler lifecycle diagnostics --source-root /absolute/source --limit 25 --max-bytes 12000
   ```

   Validation retains all actionable diagnostics in the fixed `validation.yaml` and
   returns a compact summary bounded by `--max-bytes`. Each check reports its outcome,
   coverage, `diagnostic_count` and `skipped_count`. Diagnostics pages expose the full
   current set. Entries with `kind: diagnostic` retain the diagnostic fields, and
   entries with `kind: skipped` identify the skipped `item`. Both name their `check`.
   Continuation binds the complete saved validation report, including skipped items.

   There is no full-report archive or current-model JSON pointer. Earlier
   phase/baseline receipts remain in state when current validation changes.

6. **Completion and recovery.** Finish after semantic self-review passes and validation
   reports either `pass` or, for accepted working files,
   `pass-with-source-limitation`.

   Completion requires explicit semantic judgment, complete required checks and
   unchanged inputs at the final publication boundary. Successful repeated checks may
   reuse a bound in-attempt conformance result only when candidate and actual resources
   agree. Current record/source checks are repeated.

   ```sh
   "$CA_PYTHON" -I -m continuous_assurance modeler lifecycle finish --source-root /absolute/source \
     --attempt ATTEMPT --exclusive --self-review pass --action 'Continue with the next authorized group.'
   ```

   If finish is blocked, the saved action remains the recovery point and
   `last_invocation` records the cause. The finish action becomes current only after
   successful completion. Use explicit `fail --action` when the recovery instruction
   itself must change.

## Recovery, maintenance and review

Refusal never advances the baseline. A begin `--policy` applies only to
maintenance. Change construction inventory through `inventory-refresh`.

1. **Resume the owning attempt.** Resume explicitly with
   `begin --operation <owner> --resume <attempt> --exclusive`. A `--recovery`
   decision requires `--resume`. On resume, a supplied policy must match the
   recorded maintenance plan. Omit it to retain that policy. A different policy
   requires restoring the planned policy or explicitly rebuilding the completion
   obligation.

   Use `lifecycle progress --source-root SOURCE` to find the owning phase, last action,
   finished groups and handoffs, even after a hard stop. Re-examine retained edits
   following the last saved action.

2. **Changed source or validation resources.** If the source changed during
   unfinished construction, preserve the partial model and records for inspection.
   To rebuild in place, the operator must first decide to remove that model.
   For an [independent fresh build](../../contracts/continuous-assurance/model-lifecycle.md#rebuild-and-version-selection),
   use a second source clone with its own model association.

   Changes to captured validation resources require an explicit update or
   rebuild. A new software release label or a change to an unrelated command
   alone does not require reconstruction.

3. **Failure and abandonment.** Use `fail --attempt ... --action ...` for known
   failure. Use
   `abandon --attempt ... --reason ...` only after retaining outstanding obligations
   and the rebuild consequence in the owner record. No other operation can replace
   unfinished work.

4. **Maintenance scope additions.** To expand coverage, give `maintenance-plan` and
   `begin --operation maintenance` the same `--add-scope FILE` selection. The file
   uses the named area format of `workspace prepare --scope-file`. If the recorded
   inventory uses exact paths,
   `inventory propose --add-scope FILE --overrides POLICY` can draft their expanded
   classification. The plan lists which eligible paths to examine for each new
   responsibility, including unchanged paths. Record each responsibility and its
   examination in `maintenance.md` using the contract's
   [Scope additions table](../../contracts/continuous-assurance/model-lifecycle.md#shared-source-inventory).
   Its rows identify the current attempt, responsibility, added path, and
   examination status.

5. **Resume an interrupted scope expansion.** During an interruption,
   `lifecycle progress` reports the last qualified scope and the pending scope.
   Resume with
   `begin --operation maintenance --producer PRODUCER --resume ATTEMPT --exclusive`
   against the same source and model. Omitting `--add-scope` restores the recorded
   union. Combining an explicitly supplied addition with the qualified baseline must
   reproduce the pending union.

### Collect the maintenance plan

Maintenance planning ignores global and system Git configuration, including
`safe.directory`. Run it in a checkout owned by the executing user. A global trust
entry that allowed earlier lifecycle admission does not apply to these
[isolated Git reads](operations.md#examine-committed-changes).

1. **Capture each command response.** Before `begin`, capture each
   `maintenance-plan` page as complete JSON in tool memory or a private temporary
   directory outside the source and model. This example saves the first page in a
   fresh temporary directory named by `PLAN_DIR`.

   ```sh
   "$CA_PYTHON" -I -m continuous_assurance modeler lifecycle maintenance-plan \
     --source-root "$SOURCE_ROOT" --target "$SOURCE_TARGET" > "$PLAN_DIR/page-1.json"
   ```

   If the shell yields, keep its session handle and poll that session through exit.
   When capturing in memory, join stdout from the initial call and every poll. Check
   the exit status before using the page.

2. **Continue the same plan.** When `complete` is false, pass the returned `next_cursor`
   to `--cursor` and retain the next page separately. Keep the target, scope,
   policy, limit and byte budget fixed. Stop at `complete: true`. Report a failed
   call or missing continuation as incomplete planning.

3. **Index changes and evidence consumers by path.** Build a compact index from the
   saved rows. For each path show the change kinds (`changes[].kind`), membership
   changes or scope additions, and the IDs of claims that cite the path. For a long
   list, show counts of evidence uses by kind and inspect the full `consumers` rows,
   including their source references, as needed. Append each slice for the same path
   in `consumer_offset` order, even across pages. Keep paths with zero consumers
   visible for discovery. Use these results for both the index and follow-up reads
   while the inputs are stable.

4. **Begin with the planned inputs and retain the worklist.** Begin with the same target, scope
   addition and policy used for planning. Save the questions and obligations in
   `maintenance.md`, including the affected claim IDs and impact limits required by
   the workflow's
   [pre-edit checkpoint](../../modelers/shared/system-model-maintenance/main.md#procedure),
   before the first Facet edit. A resumed executor uses that worklist when transient
   pages are gone. If the worklist itself is missing or insufficient, follow the
   workflow's re-examination and recovery procedure. The planner cannot reconstruct
   B's consumers from an unfinished candidate.

### Independent review

For a narrower reconciliation or review, supply `--groups` with the selected
constructed groups. Completion records that scope explicitly. Only reconciliation
covering all four groups can establish the initial baseline for the declared source
coverage.

1. **Review entry and report.** Begin with
   `--operation review --producer <independent-context> --independence <basis>`.
   Write `review.md` using the
   [review contract](../../modelers/shared/system-model-review.md#report-and-repair).
   Review entry returns `review_basis`, including the source-and-group scope label
   to copy into new conclusion origins.

2. **Origins of carried conclusions.** Carried conclusions retain original
   reviewer, independence, candidate, scope and resources, plus the current reuse
   judgment. Carried conclusions retain their earlier scope label and origin even
   when the new aggregate scope differs.

3. **Review completion and supersession.** Complete with `--review-identity <new-id>` and
   `--supersedes <prior-id>` when one exists. The completion check compares the
   reviewer with all retained contributors, including earlier maintainers and
   executors of resumed work. State selects the new aggregate review. It never
   points to deleted historical reports.
