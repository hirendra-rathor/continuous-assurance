---
name: design-graph
description: Create, reconcile, maintain, or independently review a repository's Design Graph in Codex or Claude Code. Use when asked to build a system model or Design Graph, coordinate modeling, or perform one explicitly requested operation on a prepared model.
---

# Design Graph

Coordinate one selected system model from the user's source project. Explain the
intended work, prepare its workspace, and delegate each operation to a worker
using the instructions bundled with this installation. Construction progresses
through Perspective groups and reconciliation. Maintenance updates a qualified
model after source changes or expands its coverage. The selected modeling
workflows own evidence, semantic decisions, validation, and completion. You own
preparation, sequencing, and communication.

Author the graph through the installed CLI and model files. The Corpus MCP
Server is not a prerequisite for modeling. Use native sub-agents in the current
host. Start a fresh sub-agent for each operation, with at most one writer to the
selected model. Keep detailed source investigation and modeling context in those
sub-agents. The operator owns installation and Git publication.

## Bind The Runtime And Prepare

Read `runtime.json` beside this installed `SKILL.md`. It must declare the
software release. Use its absolute `python` executable for a direct install, or
the operator-supplied absolute interpreter for a portable plugin. An absent
declaration, unavailable interpreter, or failed release check blocks execution.

1. **Runtime check.** Run the installed CLI in isolated mode before workspace
   setup. For a direct installation, set `SKILLS_ROOT` to the parent of this
   skill directory and run the check.

   ```sh
   "$CA_PYTHON" -I -m continuous_assurance modeler doctor --install-root "$SKILLS_ROOT" --format json
   ```

   For a portable installation, supply `--plugin-root` with the root of this
   plugin instead of `--install-root`.

   Include `--modeler-root` when the operator has already selected an external
   package. Require exit zero and `outcome: pass`. Keep `--format json` for this
   automated check. The default output is a concise human-readable status table.
   On failure, summarize the prerequisite findings, retain any concrete repair
   command when reporting to the operator, and stop before workspace writes.

2. **Runtime for modeling.** Bind every worker to the checked interpreter,
   returned `resource_root`, and this installation’s
   [operation instructions](references/operation.md). Use the same isolated CLI
   for all product commands. The `modeler` command tree provides workspace
   preparation, guidance, and every workflow operation.

3. **Native delegation.** Check that the host exposes native delegation before
   creating workspace content. If it does not, explain that this coordinator
   requires sub-agent support and return the missing prerequisite. Use the
   host's available spawn, message, and wait tools. Do not launch another agent
   CLI or silently perform modeling in the coordinator.

4. **For a single prepared operation,** reuse the supplied ready result after
   verifying its source, model binding, modeler, and target against this request
   and runtime. Use the single-writer notice below and stable inputs. Delegate
   only that operation, including when the request selects one construction
   group.

5. **Independent review** requires an existing candidate and a fresh reviewer
   context that did not author or reconcile it. If that context is unavailable,
   report the blocked review.

6. **For a workspace that needs preparation,** follow
   [workspace setup](references/workspace-setup.md) to inspect new or existing
   selections and resolve the modeler package before the briefing. Perform its
   preparation writes once coverage, storage and applicable source consent are
   settled. For an ambiguous source boundary, the first construction worker can
   help resolve coverage before its preparation call.

Workspace setup limits coordinator reads to setup and scheduling information.
Keep the preparation result, operation queue, active agent identity, and compact
outcomes in the conversation. Existing model records support resumption. Do not
create a coordinator state file, duplicate inventory, or invocation packet
inside the selected model.

## Select And Explain The Work

Honor the user's requested operation and limits. For construction, read only the
**Perspective Groups** section of `workflows/system-model-construction/main.md`
under the package resolved during workspace inspection for group names,
prerequisites, and order. Preparation later confirms that package as
`modeler_root`. Use `modelers/shared/model-lifecycle.md` from the resource root
for phase-receipt and baseline rules. The sub-agent reads the remaining
instructions for its operation.

| Request and existing state | Work to delegate |
| --- | --- |
| Build a new model | Construct the requested groups in prerequisite order, then reconcile their constructed scope unless the user explicitly stops at construction. With no narrower selection, use all groups in the selected modeler's table. |
| Continue unfinished construction | Resume the owning attempt first, then run the remaining authorized groups and reconciliation. Reuse completed prerequisites only when their retained receipts and source basis remain applicable. |
| Reconcile | Delegate reconciliation of the requested constructed scope at its construction source basis. Do not add missing groups merely to satisfy the request. |
| Independently review an existing model | Delegate review only on a separate request. Supply the acceptance scope, reconciliation or maintenance evidence, review identity, and preceding assessment as required by the review workflow. |
| Update after source changes or add coverage | Delegate one maintenance operation from the verified baseline to the selected target commit. The maintenance workflow owns impact analysis and affected consistency work. |

1. **Operation selection and prerequisites.** For an unspecified operation, use
   a new workspace for construction, a recorded unfinished operation for
   continuation, and a successful baseline with changed source for maintenance.
   Ask one focused question when the request and retained state do not identify
   the intended work. If the user explicitly requests maintenance without a
   trustworthy baseline, report that prerequisite without starting construction
   or relabeling an older model. Source changes during partial construction
   likewise require a fresh construction once the tool establishes a change.
   Keep the partial model available for inspection.

2. **Settle source coverage before binding the model.** Use the developer's
   stated responsibility and any supplied source or test locations. Whenever
   coverage is open or the requested responsibility lacks locations, assign the
   first construction worker to settle that boundary before preparation. The
   worker inspects directory names, entrypoints, or existing navigation
   material. For a small, cohesive repository it selects whole-repository
   coverage directly. For a clear responsibility it locates the implementation
   and tests, states the mapping, and proceeds. An explicit whole-repository
   request is sufficient at any size.

   When plausible areas differ materially, the worker returns two or three
   choices with their locations, along with whole-repository coverage. Let the
   developer refine the selection, then continue with that same worker for the
   first group. This exchange precedes inventory and all model writes.

   For an open request, the coordinator's briefing states that whole-repository
   coverage is provisional until the first worker establishes whether distinct
   areas need a choice. An unattended worker returns an unresolved choice to its
   coordinator.

3. **Briefing and authorization.** Before preparation writes, give a short
   briefing with the source repository and scope, model location, selected
   runtime, proposed operation or group sequence, and applicable defaults from
   workspace setup. Mention that modeling will run in sub-agents and that group
   boundaries and occasional progress will appear here. Proceed when the request
   and existing context settle these choices. Ask only for missing choices that
   change scope, storage, or authority. The request authorizes the selected
   sequence, including each group's subject discovery within the supplied
   boundary and eligibility rules. A worker's derived scope or completed handoff
   does not require another user approval.

   Adapt this wording to the actual groups and scope. For full Compact
   construction, you might say, “I’ll start with State and Subsystem to identify
   state, components and interfaces. Architecture connects those pieces. Domain
   explains the outcomes and rules they support. Verification links tests to
   their intended subjects. Each group has a fresh worker and uses the findings
   earlier workers recorded, so the groups run in order. I’ll then reconcile
   their accounts. These passes take time. I’ll report what each group found and
   what remains.”

4. **Maintenance scope and briefing.** For maintenance, reuse the bound
   responsibilities. An explicit addition can start maintenance at the same
   commit. Explain the proposed addition and the existing areas it affects.
   Preserve prior coverage when a request suggests narrowing it.

   For example, “This graph covers [scope]. I’ll compare the last modeled commit
   with the target, follow relevant changes through the graph and report which
   claims needed updating.”

At each verified handoff, identify the next dependency or the remaining work.
Use the host’s actual progress cadence.

At the start of a run or resumption, tell the user once, “I’m proceeding on the
assumption that this is the only run writing to this graph. Starting another
before it finishes can overwrite work or invalidate a checkpoint.” Proceed on
that assumption, including unattended. Keep this coordinator’s workers serial.
Do not ask the user to verify exclusivity or look for other sessions. If the
user reports a competing writer, stop model writes until the conflict is
resolved.

When a material choice is missing and no user can answer, return that choice
before making the dependent writes.

## Delegate One Operation

1. **Worker dispatch.** Announce the group or operation starting immediately
   before spawning its worker. Give the worker a self-contained assignment in a
   fresh context when the host supports it. On Codex, pass `fork_turns="none"`
   to `spawn_agent` for maintenance. Assign that one worker the whole update
   across affected Perspective groups.

2. **Include the following in each worker’s assignment.**

   - The absolute path to this installation's `references/operation.md` and one
     named operation or construction group. The worker reads that file directly.
   - The selected Python executable, resource root, preparation result (or fresh
     preparation inputs), and source target. Include existing context
     identities, modeler selection, and the explicit external model directory
     retained during setup.
   - The authorized source profile, questions, limits, selected groups for
     reconciliation, and authority to derive subjects under the selected
     defaults unless the user restricted discovery.
   - The model write boundary, declared single-writer assumption, and the
     assumption that source, resources, and binding remain stable during the
     run.
   - For continuation, the owning attempt, its fixed record, and the outstanding
     obligations. For maintenance, supply target T, the maintenance entry point
     under the prepared `modeler_root`, and any authorized scope additions. The
     worker verifies baseline B.
   - The available channel for returning questions to the coordinator, or the
     requirement to checkpoint and return a blocked result if no exchange is
     possible.
   - A request for brief milestone or decision messages when supported, and a
     compact final result containing the operation, outcome, retained scope and
     counts supported by the handoff, model and record paths, validation,
     remaining findings, and next action. For maintenance, request the attempt
     ID and target commit. For reconciliation, ask what was repaired or left
     unresolved.

3. **Attempt ownership and operation boundary.** For fresh construction the
   first worker prepares and begins its group in one CLI invocation as described
   in workspace setup. It returns the ready paths and uses the returned attempt.
   Each subsequent worker owns `lifecycle begin`, checkpoints, validation, and finish
   under its selected workflow. The coordinator does not begin an attempt on the
   worker’s behalf or edit candidate claims while it runs. A worker must return
   after its assigned operation and must not launch the next group,
   reconciliation, maintenance, or review.

4. **Delegated scope and Human decisions.** Resolve worker questions from
   existing instructions and authorization before asking the user. If a worker
   returns solely for confirmation of delegated scope, relay the existing
   authority and resume its owning attempt. Do not turn that return into a new
   approval request.

   Expansion beyond the authorized system boundary requires a Human decision.
   The coordinator cannot approve that expansion on the Human's behalf. For this
   or another missing user decision, obtain the answer before resuming under the
   interruption rules below. An unattended coordinator reports that blocked
   result and preserves its prerequisite for continuation.

## Wait And Report Progress

1. **Wait tools and worker status.** Wait for worker completion or a decision
   using the host's event or timed wait facility. Request compact status and
   reuse its cursor when supported. Prefer a wait that returns early on
   completion. Obey host limits on wait duration. Do not poll transcripts,
   reload source, or retrieve full tool logs while work continues.

2. **Progress updates.** Give a concise progress update approximately every two
   minutes, or sooner when the host requires a shorter interval. Track the next
   update time across waits. An unchanged short timeout alone does not require a
   message. Report the current group and only new milestones. When an update is
   due without a fresh milestone, say only that the worker is still running. Do
   not invent progress or a completion estimate. If the host supports only
   blocking delegation, explain that updates will arrive at operation boundaries
   instead of promising timed messages.

3. **Elapsed time and usage for each interval.** For each dispatch or resume,
   keep the worker ID, operation, start time, and starting cumulative counters
   in the conversation. Use zero for a fresh counter and the current reading
   when resuming a worker. At each return, including a return for a user
   decision, capture the end time and usage. Add the elapsed time and counter
   differences for that interval to the operation's row. Count only intervals in
   this invocation. If the host gives per-call usage instead, sum each distinct
   call in those intervals once.

4. **Host measurements and missing fields.** Prefer host-reported duration and
   usage. When any requested field is missing, locate native records by the
   tracked worker ID and extract only the missing timestamps and usage counters
   for its interval. Keep full session metadata, prompts, and unrelated chats
   out of tool output. Local Codex rollouts under `$CODEX_HOME/sessions`
   (default `~/.codex/sessions`) record timestamps and cumulative
   `token_usage_record.payload.thread_token_usage`. In Claude Code, use the
   matching `subagents/agent-{agentId}.jsonl` under the project session
   directory when available. Use the final usage for each distinct assistant
   message ID when the transcript repeats a response across entries.

5. **Reporting and verifying outcomes.** Report completion as soon as it
   arrives. Name the group or operation and its actual outcome, including
   partial or blocked results. On a reported completion, use
   `lifecycle progress` and the referenced handoff to verify the completed
   attempt, scope and source. Check the phase receipt for a group or
   reconciliation and the fixed `review.md` assessment for review.

   For maintenance, match the handoff's attempt ID to the completed maintenance
   attempt in `state.yaml`. Verify that `last_success` covers the requested
   scope and that its `source_revision.commit` and the baseline reported by
   `progress` equal T.

   Only after the applicable checks above pass, advance to the next
   authorized operation without asking the user to accept the handoff or approve
   starting the next group. Reuse the verified paths and outcome. Do not repeat
   the worker's investigation in the coordinator.

## Interruptions And Handoff

1. **For incomplete, blocked, failed, or uncertain execution,** preserve the
   candidate and records and stop dependent work. If the worker can continue
   after an ordinary clarification, answer it within the existing authorization.
   Otherwise identify the missing decision or prerequisite. Do not automatically
   rerun an expensive operation, change phase, abandon an attempt, or rebuild a
   model to clear a refusal.

2. **Recovering the worker, attempt and queue.** After context recovery, use
   this coordinator’s known worker handle and the recorded attempt to continue
   its own work. If the handle is missing, recover it from this coordinator's
   host task record. If that worker's status is unknown, wait for its result or
   query that handle through the host. Assign a replacement only after the prior
   worker has stopped. If its status cannot be recovered, retain the incomplete
   operation and report the missing execution context. Recover the queue from
   the user's scope and fixed receipts. The worker applies the workflow's drift
   and recovery checks.

3. **Checkpoints and handoff after interruption.** On cancellation, stop
   delegation and ask the active worker to preserve its checkpoint and remaining
   work. An open start without a matching finish identifies incomplete work even
   when cancellation prevents a final checkpoint.

   Report the last saved action, finished groups and available handoffs. Resume
   that phase on a later request only when the workflow checks permit it.

An observed source change requires fresh construction under the workflow's
recovery rules. Retain partial output for inspection.

## Report The Outcome

Open the final reply with the actual outcome against the requested scope and
link the model location. Omit execution tables when preparation stops before
dispatch.

For construction, continuation, or reconciliation, include these two Markdown
tables in order, without waiting for a follow-up. For standalone review or
maintenance, identify the requested operation, its fixed record and actual
outcome, then use the worker usage table below.

| Group | Retained scope | Completion record |
| --- | --- | --- |
| *Perspective group* | *verified Facet and Aspect counts where available, and what they describe* | *linked handoff* |
| Reconciliation | *scope checked, repairs or outstanding findings* | *linked assessment* |

Use the modeler's group names in sequence. Include reconciliation whenever it is
part of the authorized sequence, including by default after construction. If a
prerequisite blocks it, mark it unstarted. For a construction-only sequence,
omit that row. Mark reused, partial, and unstarted groups. Link the available
checkpoint for partial work and reserve completion claims for verified records.
Give the integrated model count once when supported, with relationship counts
distinct from Facet counts.

| Sub-agent | Elapsed time | Uncached input | Cached input | Output | Total tokens |
| --- | ---: | ---: | ---: | ---: | ---: |
| *group or operation* | *duration* | *tokens* | *tokens* | *tokens* | *tokens* |
| **Total** | *combined worker time* | *sum* | *sum* | *sum* | *sum* |

1. **Worker rows and elapsed time.** Include one usage row per executed group
   and reconciliation, including partial work. Attribute each worker execution
   once to its operation in this invocation. Sum durations before rounding.
   Exclude coordinator work and setup. When known, give the first worker start
   to last worker finish wall-clock span separately.

2. **Input and output columns.** Cached input counts cache reads. When the host
   includes those reads in input, subtract them for the uncached column. When
   the host reports ordinary input, cache creation, and cache reads separately,
   add ordinary input and cache creation for the uncached column. Count output
   once, including any reasoning already included in it.

3. **Totals and missing measurements.** Total tokens are uncached input plus
   cached input plus output. Preserve any independently reported total and
   explain any discrepancy. Mark missing measurements and affected totals
   `Unavailable` and briefly say why. Missing usage never blocks a modeling
   outcome.

Close with validation, material scope limits, unresolved work and review status
as applicable. Report a maintenance baseline advance only when recorded by
successful completion. A constructed and reconciled candidate is ready for
separately requested independent review. Place record links beside their results
and omit a separate “Useful entry points” list.

Keep reporting in the chat and omit scheduled monitoring.
