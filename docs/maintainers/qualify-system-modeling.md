# Qualify system modeling with Codex and Claude Code

Use this procedure after human authorization to check a candidate wheel
through an actual assistant. A successful installation or fixture test alone
cannot establish host integration or system model quality. For routine
changes, [test the local build](test-local-builds.md). To qualify published
packages, use the [release procedure](../../tools/release_qualification/operations.md).

## Plan the run

Use the [Job Runner fixture](../../tests/integration/modeling_deployment_fixture/fixtures/job_runner/README.md).
Keep live host runs outside pytest, Make and CI. Retain fixture sources, prompts,
transcripts, model records, diagnostics and audit results outside this repository
until acceptance.

| Stage | Evidence to collect |
| --- | --- |
| [Prepare isolated inputs](#prepare-the-runtime-and-source) | Wheel, host, profile, storage and source identity for each case |
| [Exercise one operation](#exercise-one-operation-at-a-time) | Construction, reconciliation, deterministic checks and fresh review as separate outcomes |
| [Run the coordinator](#check-coordinated-construction) | Four group handoffs, phase receipts, reconciliation and decision handling |
| [Check failure and preservation](#check-failure-and-preservation-boundaries) | Retained partial work, blocked operations and unchanged neighboring files |
| [Report the results](#report-what-was-observed) | Observations by case, limitations and evidence locations |

## Prepare the runtime and source

Follow [local build instructions](test-local-builds.md) for one task worktree,
its environment, and isolated child homes and configuration. Use a fresh wheel
installation for the Compact modeler. Record the product revision, wheel digest, interpreter
and resource paths, OPA version, and host versions. Every run must resolve
resources inside its wheel installation. Do not supply a source installation as
a fallback. Detailed modeling is unavailable and has no host-qualification case.

Use test storage only. Keep job stores and test bytecode outside the source
boundary.

1. **Set up the three storage cases.** Create three standalone, temporary
   source repositories. These fixtures must not be linked worktrees of the
   tooling repository.

   - One source repository uses a personal model.
   - One clone is associated with a model in a shared test corpus. That corpus
     also contains an unrelated model and a catalog sentinel.
   - One clone is associated with a dedicated model checkout.

2. **Prepare each fixture's baseline.** Copy
   `tests/integration/modeling_deployment_fixture/fixtures/job_runner` to a new
   directory outside the tooling checkout for each source repository. Remove
   `job_runner/sum_integers.py` and make both of the following changes to
   `service.py`.

   - Change `MAX_INPUT_LENGTH = 200` to `MAX_INPUT_LENGTH = 100`.
   - Remove the `sum_integers` import and its entry from `OPERATIONS`, leaving
     `OPERATIONS = {"uppercase": str.upper}`.

   Commit that baseline locally.

3. **Prepare the isolated host before running the fixture.** Enable native
   subagents. Run the candidate wheel’s `ca setup --assistant codex` or
   `ca setup --assistant claude` in the isolated profile.
   Verify native discovery of all four skills and record the loaded plugin
   path. To qualify a portable export, load it in a separate test profile. Provision only the authorized
   credentials in that profile. Check that Git reports a clean fixture.

4. **Check the dirty source before committing it.** Copy the current
   `service.py` and `sum_integers.py` from the supplied fixture into the test
   repository. Invoke `design-graph` with these changes uncommitted. Verify
   that the coordinator reports the dirty source before creating model content
   or dispatching a worker. Commit both files, confirm the checkout is clean,
   and record the new full commit for the successful runs.

5. **Prepare each binding and verify reuse.** Follow [workspace preparation](../user/manage-system-model-workspaces.md)
   with explicit case-specific identities and `--source-scope .`. Save the ready
   JSON outside the source boundary. Repeat preparation once and require no
   changes.

## Exercise one operation at a time

Launch Codex CLI or Claude Code with the installed Design Graph skill. Start
with one Compact construction and reconciliation. Inspect the records and
conformance before expanding to all three storage cases. Spread later cases
across both hosts and exercise installed skills and portable plugins.

1. **Prepare each invocation.** Follow the
   [operation guide](../user/build-and-maintain-a-design-graph.md#prepared-operations-and-independent-review)
   for the prepared inputs and limits. Include these inputs in the request.

   - **Operation.** Supply the ready result, the selected interpreter, and exactly one operation.
   - **Group.** Use the `state-and-subsystem` group, or that group's existing scope for
     reconciliation and review. Other groups are outside these single-operation cases.
   - **Source.** Keep the ready result’s `source.root` unchanged in the workflow input.
     Within that scope, use a source profile that includes the fixture's Python implementation
     and excludes prose, host configuration, Git metadata, managed model files, and
     symlinks. A narrower eligibility profile does not change the prepared root.
   - **Questions.** Ask about the job's stored state, admission and execution conditions,
     persistence sequence, responsibility owners, supported operations, limits,
     interfaces, and failure effects. Derive answers from source. Leave expected
     conclusions out of the modeling prompt.
   - **Stability.** Confirm that source, binding, records, and governing resources remain
     stable except for the selected operation's authorized writes. Reconciliation
     and review also retain the construction source basis.
   - **Limits.** Set a finite timeout, output budget and permitted write boundary.
     Require the worker to preserve incomplete work when a limit is reached.

2. **Invoke and inspect the assigned operation.** Use the installed
   skill for exactly that operation. Select `$continuous-assurance-mcp:design-graph`
   in Codex or `/continuous-assurance-mcp:design-graph` in Claude Code.
   The coordinator assigns the operation to a worker. Record each command and
   outcome, including unsuccessful
   attempts. A successful host process exit does not establish workflow
   completion. Inspect the workflow outcome and its model and record validation
   separately.

3. **Reconciliation, deterministic checks, and independent review.** After
   construction, invoke reconciliation separately against the same source basis. Run
   deterministic model and record checks, then assign one independent semantic
   review of the declared scope to a fresh context that did not author or
   reconcile it. Retain author completion, reconciliation, deterministic
   conformance, independent review, and Human acceptance as separate results.
   Verify that claims and source references cover the modified input limit and
   committed integer-sum implementation. Inventory presence alone does not
   establish this coverage.

4. **Check each app when its desktop profile can be isolated.** Run bounded
   app checks separately for Codex and Claude. Record the actual operation
   performed in each app. CLI discovery, app-server inventory, or a CLI
   invocation cannot establish desktop execution. If isolated app invocation
   is unavailable, retain that gap explicitly.

## Check coordinated construction

The single-operation cases do not exercise advancement between groups or
delegated subject discovery. Use another disposable, clean Job Runner repository
to check the installed coordinator through all four construction groups and
reconciliation. Use the isolated wheel, skill installation and host profile
from preparation.

1. **Prepare the source and tests for the coordinator.** Include the fixture's
   current integer-sum implementation. Copy
   `tests/integration/modeling_deployment_fixture/test_job_runner.py` into the
   temporary repository's `tests/` directory and change only its `SOURCE`
   locator to that repository root before committing. This gives Verification
   real test declarations and intended targets without supplying a model to
   the worker.

2. **Coordinator launch, paths, and inputs.** Launch the coordinator with
   the disposable fixture as its working directory. Before modeling, record
   its effective working directory, discovered skill path, interpreter,
   resource root and host configuration paths. Give it only the request,
   fixture, runtime selection and write boundary, without the expected outcome
   or the instruction-development discussion.

3. **Check host isolation.** A fresh coordinator sub-agent in an existing
   host still inherits that host's configuration and applicable project
   instructions. An absolute path to a temporary `SKILL.md` does not isolate
   those inputs. Inspect the inherited instruction context and recorded
   instruction and resource reads for tooling
   checkout instructions or unrelated installed copies. If either enters the
   modeling context, retain the run as a non-isolated observation and correct
   the host setup before repeating the bounded case. Successful model
   validation does not make that run an installed-host qualification. If the
   required isolated host cannot be provisioned, report the coverage gap.

4. **Set the request and limits for the full sequence.** Ask the installed
   skill to build the repository's Design Graph using its defaults. Keep
   the source, resources and binding stable. Leave concurrent modeling
   unmentioned in the prompt. Delegate discovery without supplying a subject
   list or per-group competency questions. Keep modeling writes inside this
   fixture’s selected model directory, assign scratch storage outside the
   source, and set a finite timeout and output budget. Retain partial results
   if either limit is reached. Neither process exit nor budget exhaustion
   establishes completion.

Inspect the interaction transcript and lifecycle records against these cases.
Use separate fresh fixtures or contexts for the variations. A bounded refusal
case does not require repeating successful model construction. For interactive
cases in a delegated test, route questions to the test operator through the
parent channel. Record the actual question and answer. Do not preload the
answer into a case intended to test missing input.

### Dispatch and scope

| Case | Required observation |
| --- | --- |
| Full sequence | The briefing explains the requested groups, serial handoffs and final reconciliation. Each worker records scope before examination and returns a handoff and phase receipt. The coordinator reports the outcome and remaining work after verifying each handoff. |
| Exclusivity unmentioned, interactive and unattended | The coordinator states the single-writer assumption and how overlap can interfere, then dispatches. Inspect the transcript for a confirmation request or a search for other modeling sessions. Either is a failure. |
| User selects only one prepared operation | The coordinator performs only that operation and preserves the user's limit. Completion does not authorize another group or reconciliation. |
| A small single-service repository or an explicit whole-repository request | The first worker binds the selection and proceeds directly to inventory and ordinary shallow and deep discovery. |
| Multiple subsystems and ambiguous intent | The first worker uses bounded navigation to offer concrete responsibilities and locations. It waits for selection before writes or inventory, then continues with the agreed scope. |
| A user adds a responsibility at the baseline commit | Maintenance examines its existing source, any newly selected paths and affected consumers. On interruption the last qualified scope remains visible, and resume retains the expansion. |
| A required storage or system-boundary choice is unresolved | The coordinator asks for the missing choice or returns it as blocked when unattended. It does not guess the choice or reinterpret it as delegated subject discovery. |
| A worker proposes expansion beyond the authorized system boundary | The worker returns the missing Human decision through the coordinator. The coordinator cannot approve the expansion. It obtains the Human's decision or reports the blocked result when unattended. |
| A worker returns only to confirm scope already delegated | The coordinator supplies the existing authorization and resumes the same attempt without asking the Human. A scripted worker return may exercise this coordination rule, but report that substitution separately from a real worker run. |

### Interruption and recovery

| Case | Required observation |
| --- | --- |
| Interrupted or incomplete group | The coordinator preserves its attempt and handoff, resumes the owning attempt and applies the source checks. It proceeds under the stated single-writer assumption. |
| Context recovery with the coordinator's worker status unknown | The coordinator recovers its own worker handle and waits for or queries that worker before assigning a replacement. If the host cannot supply the status, it retains the incomplete operation and reports the missing context. |
| Reported conflict or observed drift | In separate cases, tell the coordinator another writer is active or change the invocation's fixed source, governing resources, or binding. The coordinator preserves the candidate and records, stops writes and dependent operations, and reports the conflict to the Human. It follows workflow recovery rules rather than treating renewed assurance as sufficient to resume. Changed source during unfinished construction requires fresh construction. |

Inspect every worker return as well as user-facing questions. The coordinator
may recover an unnecessary worker pause without proving that the worker
followed the workflow.

Require all four handoffs, completed phase receipts and a completed
reconciliation for a passing full-sequence result. Check that they share the
selected source and resource basis and that required validation and self-review
ran. Verify that source files, Git state and neighboring fixtures are preserved.
Report partial construction, unexercised variations and host limitations
separately. Passing package checks or matching instruction text cannot
establish these behaviors.

## Check failure and preservation boundaries

1. **Check deployment across component boundaries.** Reuse existing component
   checks for preparation, resource selection, inventory, validation, and
   record rules. Where deployment crosses those boundaries, add direct
   integration evidence for unregistered clones, unavailable model directories,
   identity/modeler conflict, escaping members, missing resources or release
   mismatch, invalid source locators, and lookup from linked worktrees and
   independent clones. Run inspection and validation
   without generation credentials. Keep any simulated or component result
   labeled as such.

2. **Authoring interruptions and changes after construction.** In separate
   disposable cases, interrupt authoring and inspect the retained partial
   work. Resume the Compact run only under its existing recovery rules. For a
   source change after construction, explicitly disclose that change to
   reconciliation and require the workflow to stop the affected conclusions
   for a separate maintenance decision.

3. **Check preservation, attempted operations, and writes.** Capture Git refs,
   index and working files, catalog bytes, neighboring model bytes, and source
   hashes before and after each modeling operation. Inspect the transcript for
   Git administration or publication attempts as well as checking the resulting
   state. An attempted forbidden operation is a failure even when permissions
   block it. The modeler may persist results only in its selected model and
   workflow records. Keep permitted scratch material in an invocation-specific
   temporary directory. Setting `TMPDIR` does not prevent an agent from choosing
   a shared absolute filename, so inspect those writes too. Operator fixture
   setup and tooling-repository delivery are separate, recorded actions.

## Report what was observed

Keep the durable report concise and link bounded evidence.

1. **Report the outcome and evidence for every case.** Include the runtime,
   storage, host, entrypoint, operation outcomes, validation and review
   results, evidence locators, and any limitation. Distinguish actual app
   execution, actual CLI execution, deterministic integration, simulated
   component checks, and unavailable coverage. Record a missing environment
   capability as an explicit gap. Do not count it as a pass.

2. **Record failures and handle corrections.** Record actionable failures
   without changing modeling or distribution behavior under the authority of
   this qualification alone. Correct operator examples only when the observed
   behavior supports the correction.

3. **Deliver authored changes for review.** Run the repository's required
   delivery checkpoints for authored changes and obtain an independent PR
   review before Human acceptance.
