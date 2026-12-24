# Qualify system modeling with Codex and Claude Code

## Contents

1. **[Plan the qualification run](#1-plan-the-qualification-run)**
2. **[Prepare the runtime and source](#2-prepare-the-runtime-and-source)**
   - [2.1. Prepare the test cases](#21-prepare-the-test-cases)
   - [2.2. Record the starting state and write boundaries](#22-record-the-starting-state-and-write-boundaries)
   - [2.3. Check the source and workspace binding](#23-check-the-source-and-workspace-binding)
3. **[Exercise one operation at a time](#3-exercise-one-operation-at-a-time)**
   - [3.1. Define the operation and its limits](#31-define-the-operation-and-its-limits)
   - [3.2. Check execution and review the result](#32-check-execution-and-review-the-result)
4. **[Check coordinated construction](#4-check-coordinated-construction)**
   - [4.1. Prepare an isolated coordinator](#41-prepare-an-isolated-coordinator)
   - [4.2. Check dispatch and scope](#42-check-dispatch-and-scope)
   - [4.3. Check interruption and recovery](#43-check-interruption-and-recovery)
   - [4.4. Confirm the full sequence completed](#44-confirm-the-full-sequence-completed)
5. **[Check failure and preservation boundaries](#5-check-failure-and-preservation-boundaries)**
6. **[Report what was observed](#6-report-what-was-observed)**

<a name="plan-the-run"></a>

## 1. Plan the qualification run

System modeling qualification checks whether the **Design Graph** skill in
a candidate wheel can construct, reconcile and review a **system model**
through Codex or Claude Code. The evidence includes both the assistant’s
behavior and the quality of the resulting model. Installation and fixture
tests alone cannot establish either.

Live runs require human authorization. For routine development,
[test the local build](test-local-builds.md). For a published package,
use the [release qualification procedure](../../tools/release_qualification/operations.md).

The [Job Runner fixture](../../tests/integration/modeling_deployment_fixture/fixtures/job_runner/README.md)
provides a common source for comparing operations, storage choices and
assistant hosts. Run live cases outside pytest, Make and CI. Keep the fixture
sources, prompts, transcripts, model records, diagnostics and audit results
outside this repository until acceptance.

Start with [one operation](#exercise-one-operation-at-a-time) so failures
can be traced to a specific step. Then test the [full sequence](#check-coordinated-construction)
and [recovery cases](#check-failure-and-preservation-boundaries) before
reporting the results.

<a name="prepare-the-runtime-and-source"></a>

## 2. Prepare the runtime and source

The purpose of isolation is to establish which code and instructions the
assistant used. Follow the [local build instructions](test-local-builds.md)
to prepare one task worktree, its environment and separate home and
configuration directories for each child process.

- **Runtime.** Install a fresh wheel with the compact modeler. Record the
  product revision, wheel digest, interpreter, resource paths, OPA version
  and host versions. All resources must resolve inside that wheel
  installation. A source checkout cannot supply missing files. This
  release has no detailed modeler to qualify.
- **Storage.** Use test storage exclusively. Keep job stores and generated
  bytecode outside the source under investigation.

<a name="prepare-the-test-cases"></a>

### 2.1. Prepare the test cases

1. **Set up the three storage cases.** Create three standalone, temporary
   source repositories. These fixtures must not be linked worktrees of the
   tooling repository.

   - **Personal model.** Use the default location for the first clone.
   - **Shared model.** Associate the second clone with a model in a shared
     test corpus. Include an unrelated model and a catalog sentinel so the
     preservation checks can detect unintended writes.
   - **Dedicated checkout.** Associate the third clone with a separate
     checkout containing its model.

2. **Prepare each fixture's baseline.** Copy
   `tests/integration/modeling_deployment_fixture/fixtures/job_runner` to a new
   directory outside the tooling checkout for each source repository. Remove
   `job_runner/sum_integers.py` and make both of the following changes to
   `service.py`.

   - Change `MAX_INPUT_LENGTH = 200` to `MAX_INPUT_LENGTH = 100`.
   - Remove the `sum_integers` import and its entry from `OPERATIONS`, leaving
     `OPERATIONS = {"uppercase": str.upper}`.

   Commit that baseline locally.

3. **Configure the assistant.** Enable native subagents and run
   `ca setup --assistant codex` or `ca setup --assistant claude` from the
   candidate wheel in the isolated profile. Confirm that the assistant
   discovers all four skills and record the loaded plugin path. A portable
   export requires a separate test profile. Provision only authorized
   credentials and confirm that Git reports a clean fixture.

### 2.2. Record the starting state and write boundaries

Before and after each modeling operation, capture Git refs, the index,
working files, catalog bytes, neighboring model bytes and source hashes.
Inspect the transcript for Git administration or publication attempts.
An attempted forbidden operation is a failure even when permissions
block it.

The modeler may persist results only in its selected model and workflow
records. Use a separate temporary directory for each invocation’s scratch
files. Inspect writes to shared absolute paths as well, since `TMPDIR`
only sets a default. Record fixture setup and changes to the tooling
repository separately.

### 2.3. Check the source and workspace binding

1. **Check the dirty source before committing it.** Copy the current
   `service.py` and `sum_integers.py` from the supplied fixture into the test
   repository. Invoke `design-graph` with these changes uncommitted. Verify
   that the coordinator reports the dirty source before creating model content
   or dispatching a worker. Commit both files, confirm the checkout is clean,
   and record the new full commit for the successful runs.

2. **Prepare each binding and verify reuse.** Follow [workspace preparation](../../apps/agent-tools/workspace-operations.md)
   with explicit case-specific identities and `--source-scope .`. Save the ready
   JSON outside the source boundary. Repeat preparation once and require no
   changes.

<a name="exercise-one-operation-at-a-time"></a>

## 3. Exercise one operation at a time

Begin with a single Perspective group in one storage configuration.
Use the installed Design Graph skill in the Codex CLI or Claude Code to
construct the group, then request reconciliation in a separate invocation.
Inspect the records and conformance results before extending the check to
all three storage cases. Across the later cases, cover both assistants
and both installed and portable plugins.

### 3.1. Define the operation and its limits

Follow the
[operation guide](../../apps/agent-tools/workspace-operations.md#start-a-modeling-operation)
for the prepared inputs and limits. Include these inputs in the request.

- **Operation.** Supply the ready result, the selected interpreter, and exactly one operation.
- **Group.** Use the `state-and-subsystem` group, or that group's existing scope for
  reconciliation and review. Other groups are outside these single-operation cases.
- **Source.** Keep the ready result’s `source.root` unchanged in the workflow input.
  Within that scope, use a source profile that includes the fixture's Python implementation
  and excludes prose, host configuration, Git metadata, managed model files, and
  symlinks. A narrower eligibility profile does not change the prepared root.
- **Scope of inquiry.** Include the job’s stored state, admission and
  execution conditions, persistence sequence, owners, operations, limits,
  interfaces and failure effects. The worker must derive its conclusions
  from the source. Omit expected answers from the prompt.
- **Stability.** Confirm that source, binding, records, and governing resources remain
  stable except for the selected operation's authorized writes. Reconciliation
  and review also retain the construction source basis.
- **Limits.** Set a finite timeout, output budget and permitted write boundary.
  Require the worker to preserve incomplete work when a limit is reached.

### 3.2. Check execution and review the result

1. **Inspect each operation.** Select `$continuous-assurance-mcp:design-graph`
   in Codex or `/continuous-assurance-mcp:design-graph` in Claude Code. The
   coordinator assigns only the requested operation to a worker. Record each
   command and outcome, including unsuccessful attempts. A successful host
   process exit alone cannot establish completion. Check the workflow
   outcome and the validation of the model and records separately.
2. **Review the result independently.** After construction, request
   reconciliation against the same source. Run deterministic checks on
   the model and records, then assign one semantic review of the declared
   scope to a fresh agent that did not author, reconcile or maintain the
   candidate. Check the actual claims and references for the changed
   input limit and the committed integer-sum implementation. A file in
   the inventory establishes only its inclusion.

   Record construction, reconciliation, deterministic conformance,
   independent review and human acceptance as separate outcomes.
3. **Check desktop execution.** Where profiles can be isolated, run bounded
   checks separately in the Codex and Claude apps. Record the operation
   performed in each app. CLI discovery, app-server inventory and CLI
   execution cannot establish desktop behavior. Report unavailable app
   coverage explicitly.

<a name="check-coordinated-construction"></a>

## 4. Check coordinated construction

A full run also exercises the coordinator’s decisions about subject
discovery, transitions between groups and final reconciliation. Use another
clean, disposable Job Runner repository with the same isolated wheel,
installed skill and host profile.

### 4.1. Prepare an isolated coordinator

1. **Prepare the source and tests for the coordinator.** Include the fixture's
   current integer-sum implementation. Copy
   `tests/integration/modeling_deployment_fixture/test_job_runner.py` into the
   temporary repository's `tests/` directory and change only its `SOURCE`
   locator to that repository root before committing. This gives Verification
   real test declarations and intended targets without supplying a model to
   the worker.

2. **Identify the coordinator’s inputs.** Launch the coordinator with
   the disposable fixture as its working directory. Before modeling, record
   its effective working directory, discovered skill path, interpreter,
   resource root and host configuration paths. Give it only the request,
   fixture, runtime selection and write boundary, without the expected outcome
   or the instruction-development discussion.

3. **Check host isolation.** A fresh coordinator sub-agent in an existing
   host still inherits that host's configuration and applicable project
   instructions. An absolute path to a temporary `SKILL.md` does not isolate
   those inputs. Inspect the inherited instruction context and recorded
   instruction and resource reads for instructions from the tooling checkout
   or unrelated installed copies. If either enters the
   modeling context, retain the run as a non-isolated observation and correct
   the host setup before repeating the bounded case. Successful model
   validation does not make that run an installed-host qualification. If the
   required isolated host cannot be provisioned, report the coverage gap.

4. **Set the limits.** Keep the source, resources and binding stable.
   Restrict modeling writes to the selected model directory and assign
   scratch storage outside the source. Set a finite timeout and output
   budget. Preserve partial results if the run reaches either limit.
   Neither a process exit nor budget exhaustion establishes completion.
5. **Request the default sequence.** Ask the installed skill to build
   the repository’s Design Graph with its defaults. The test checks how
   the coordinator handles an implicit single-writer assumption and how
   workers discover subjects. Leave concurrent modeling, subject lists
   and per-group competency questions out of the prompt.

<a name="dispatch-and-scope"></a>

### 4.2. Check dispatch and scope

Compare the transcript and lifecycle records with the cases below. Each
variation needs a fresh fixture or context. A case that tests a refusal
can stop at that decision without repeating successful construction.

For interactive cases in a delegated test, relay questions through the
parent channel to the test operator and record the actual exchange. Supplying
an answer in advance would prevent the test from exercising the missing
input.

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

<a name="interruption-and-recovery"></a>

### 4.3. Check interruption and recovery

| Case | Required observation |
| --- | --- |
| Interrupted or incomplete group | The coordinator preserves its attempt and handoff, resumes the owning attempt and applies the source checks. It proceeds under the stated single-writer assumption. |
| Context recovery with the coordinator's worker status unknown | The coordinator recovers its own worker handle and waits for or queries that worker before assigning a replacement. If the host cannot supply the status, it retains the incomplete operation and reports the missing context. |
| Reported conflict or observed drift | In separate cases, tell the coordinator another writer is active or change the invocation's fixed source, governing resources, or binding. The coordinator preserves the candidate and records, stops writes and dependent operations, and reports the conflict to the Human. It follows workflow recovery rules rather than treating renewed assurance as sufficient to resume. Changed source during unfinished construction requires fresh construction. |

### 4.4. Confirm the full sequence completed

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

<a name="check-failure-and-preservation-boundaries"></a>

## 5. Check failure and preservation boundaries

1. **Check deployment across component boundaries.** Reuse existing component
   checks for preparation, resource selection, inventory, validation, and
   record rules. Where deployment crosses those boundaries, add direct
   integration evidence for unregistered clones, unavailable model directories,
   identity/modeler conflict, escaping members, missing resources or release
   mismatch, invalid source locators, and lookup from linked worktrees and
   independent clones. Run inspection and validation
   without generation credentials. Keep any simulated or component result
   labeled as such.

2. **Distinguish an interruption from a source change.** In one disposable
   case, interrupt authoring and inspect the partial work. Resume only under
   the compact modeler’s recovery rules. In a separate case, change the
   source after construction and disclose the change when requesting
   reconciliation. The workflow must suspend affected conclusions pending
   a separate maintenance decision.

Compare the files, Git state and attempted writes with the
[starting state and permitted writes](#22-record-the-starting-state-and-write-boundaries)
for each operation.

<a name="report-what-was-observed"></a>

## 6. Report what was observed

The qualification report records which cases the candidate passed and where
the evidence is incomplete. Link to the relevant excerpts and records so a
reviewer can verify each conclusion.

1. **Report the outcome and evidence for every case.** Include the runtime,
   storage, host, entry point, operation outcomes, validation and review
   results, evidence locations and limitations. Distinguish actual app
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
