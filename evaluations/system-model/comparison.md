# Compare system modeling approaches

Use this procedure to compare compact model quality, elapsed time, token usage,
and observed construction and reconciliation behavior. Assess semantic quality
with the [quality criteria](criteria.md) and use the existing
[offline analyzer](measurement.md) for measurements from retained logs.
Independent model review remains a separate workflow, measured here only for
elapsed time and token usage; this comparison adds no review-driven repair cycle.

## Prepare the comparison

1. **Approved plan.** Before execution, record the Human-approved question,
   variants, source revision and file allowlist, selected operations,
   modeler/tooling revisions, Semantic Area releases, rubric revision,
   invocation inputs, and runtime settings. Identify the approved plan by its
   retained coordinating-chat message or turn, or by a versioned external
   record. Retain the plan text in the usual logs; if those logs do not contain
   it, copy it into the external run evidence before the first run. A tracker
   issue or a separate plan-archiving process is not required.

2. **Scope and eligibility.** A run may cover the full chain or declared bounded
   operations. Fix that scope in the approved plan before execution. A later
   assessment of a narrower scope is a separate diagnostic comparison and cannot
   change the original run's completion eligibility. Runs may be selected for
   later comparisons under the
   [evaluation evidence conventions](../README.md#runs-and-comparisons).

3. **Comparable execution conditions.** Use the same substantive modeling
   requirements across variants and identify any authorized changes to
   instructions or agent arrangement. Record actual model, reasoning effort,
   service tier, worker settings, tool versions, and execution conditions. Use
   the same effective model and service tier, with explicit `xhigh` effort for
   modelers, independent reviewers, and required helpers or repair sessions.
   Missing settings remain unknown; mismatches are visible comparison
   limitations rather than evidence of an equivalent-condition saving. An
   [optional effort trial](#reasoning-effort-trials) compares worker effort
   settings while holding the modeling instructions fixed.

4. **Preserve this operation order for a complete modeling chain.**

   1. State and Subsystem construction.
   2. Architecture construction.
   3. Domain construction.
   4. Verification construction.
   5. Reconciliation of the constructed model.
   6. Independent model review.

5. **Agent arrangement.** Permitted arrangements include a fresh agent per
   operation or one agent retained through construction and reconciliation, with
   a separate reviewer in either case. The plan selects the baseline and
   variants. Preserve each operation's write boundary, required records,
   self-review, and completion checks, including when preparation or available
   guidance is reused. The arrangement does not silently change ordinary skill
   or workflow contracts.

6. **Review of workflow changes.** When a variant needs workflow changes,
   prepare them on an isolated branch and stop for the Human-arranged review
   before modeling. Address the supplied review comments and retain the
   reviewed, corrected revision used by the run. These preparations do not
   authorize launching an experiment or merging its changes.

## Choose the starting model

Prepare separate Git worktrees at the same source revision, each with its own
`.assurance` model and external evidence destination.

1. **Starting candidate.** A full-chain comparison starts with empty prepared
   models. To isolate a later operation, copy the same preserved prerequisite
   candidate into each variant. Use the completed preceding groups for later
   construction, all four constructed groups before reconciliation, or the
   reconciled model before independent review. Record the shared input's
   identity under the
   [model preservation rules](../README.md#runs-and-comparisons) and verify that
   workspace preparation preserves its authored content.

2. **Shared preparation and its cost.** Construct a missing prerequisite
   candidate once and retain it before either variant begins. Report that common
   preparation cost separately from per-variant cost; include it only once in
   any total that includes the shared preparation. Do not reconstruct a
   prerequisite from a later output or let one variant's result become another's
   input. Only the declared common prerequisite may be shared; other variants'
   histories and findings remain outside modeler inputs.

3. **Runtime setup and source boundary.** Complete and validate runtime setup
   before launching modelers, using the
   [prepared-input contract](../../modelers/shared/prepared-model-inputs.md).
   Supply the file allowlist as the source boundary. Keep `source.root: .` for
   the compact workflow's tracked-file inventory, but give files outside the
   allowlist an exclusion disposition; listing them does not authorize reading
   their content. Describe outside dependencies only as supported by their use
   in selected source.

## Execute the authorized runs

1. **Prompts and starting context.** The coordinator supplies minimal
   skill-based prompts containing the prepared workspace, authorized operation
   and scope, and common runtime constraints. Modelers discover subject families
   through their workflows. Do not supply coordinator-derived subject lists,
   evaluation reference facts, or expected model conclusions. Use fresh starting
   contexts for each variant and preserve only the within-variant continuity
   authorized by its arrangement.

2. **Run operations and retain evidence.** Invoke the selected operations
   through the System Model skill, using the selected modeler revision and
   `bounded-survey` construction. Follow the compact method's
   [Optional Measurement](../../modelers/compact/methodology/main.md#optional-measurement)
   instructions. Run operations to their normal stopping conditions. Retain
   usual logs, dispatch prompts, effective settings, session and turn
   identities, and observed start and completion times. Record an observed
   failure or interruption as an incomplete attempt. This procedure adds no
   advance budget, repetition, or interruption-planning requirement.

3. **Analyze the retained logs.** Use the existing analyzer after execution
   without a preliminary qualification run. If evidence exposes a defect or
   missing capability, correct it within an authorized change and reanalyze the
   preserved logs. Record the analysis revision; missing observations remain
   unknown. Ordinary execution does not automatically produce every operator
   record needed for accounting.

## Determine comparison eligibility

Report eligibility separately from workflow outcomes. Ordinary
[completion requirements](../../modelers/shared/system-model-completion.md#compact-completion)
apply.

1. **Completion in the approved scope.** A full-chain candidate requires
   completed construction for all four groups and completed reconciliation on
   the same source basis. A bounded candidate requires completion of its
   predeclared operations on the declared prerequisite candidate. Failure to
   finish cannot become an efficiency advantage by reducing the scope after the
   run.

2. **Subject-declaration timing exception.** If a variant changes required
   subject-declaration timing, identify the affected rules and approve that
   specific experimental exception before execution. When it is the only
   departure, report **complete under approved timing exception** in the
   comparison record, cite the approval, and show that every other completion
   requirement holds. Preserve the original workflow outcome; this comparison
   label is not a new workflow or schema value. The exception cannot excuse
   unfinished examination, invalid artifacts, or unresolved findings that
   prevent completion.

## Account for execution

1. **Contributing sessions and turns.** Analyze contributing evidence with
   explicit session and turn identities, then combine the reports with `account`
   under the
   [accounting conventions](measurement.md#accounting-across-sessions). Include
   required helpers, continuations, validation-repair sessions, and unsuccessful
   repairs. Confirm `modeling_sessions_complete: true` only after accounting for
   all contributing usage. Count each provider session, turn, and response once.

2. **Operation boundaries within a session.** When one session spans several operations,
   retain the operation boundaries and their associated turn identities from the
   logs. If operations occupy disjoint turn sets, use repeated `--turn-id`
   selections for separate analyses and the same rollout `usage_view` across
   them. These selections filter rollout usage; `cli_turn_totals` still covers
   the supplied CLI stream. Do not treat repeated analyses of that whole stream
   as separate operation costs.

3. **Shared turns, compaction, and recovery.** A turn can contain several
   operations. Keep its usage in a combined category unless retained counters
   support a finer attribution; do not force new agent turns or apportion tokens
   by elapsed time merely to obtain a split. Attribute compaction and recovery
   to the operation they serve when the evidence identifies it; otherwise retain
   them as shared cost counted once. Report a missing operation split while
   preserving the observed combined total.

4. **Coordinator and reviewer costs.** Assign model-production coordination and
   independent review `role: helper` in `accounting-input.yaml`, so both
   contribute to the modeling total. Identify their sessions, or selected turns
   within mixed sessions, separately in the report. Keep one-time workflow
   development, environment setup, approval waits, and later comparison analysis
   outside model-production cost. When a coordinator also does those activities,
   split only where retained usage identities support it; otherwise report the
   mixed cost and attribution limit. Do not exclude dispatch and handoff work
   merely because the same coordinator also prepared the environment.

5. **Operation and end-to-end totals.** Report preparation, construction,
   reconciliation, independent review, coordinator work, and total elapsed time
   and token usage where observable. Show validation and repair as included
   portions of the responsible operation, not additional cost to add again.
   Count preparation performed for each model once in its end-to-end cost.
   Cached input and reasoning tokens are subsets, and overlapping intervals
   cannot be added to wall-clock elapsed time. Record known host or provider
   contention and keep missing counters unknown.

## Compare and retain results

1. **Quality assessment and independent review.** Assess candidates against the
   same [criteria](criteria.md) and source-based reference sample, independently
   of the subjects their modelers selected. For the complete chain, examine the
   reconciled account across all four groups. Variant labels remain visible. The
   independent reviewer produces its normal report; the comparison does not
   score reviewer quality or repair the candidate.

2. **Construction and reconciliation evidence.** For construction and
   reconciliation, compare the observed sequence of tool calls, tool results,
   and visible agent responses. Examine guidance loading, source investigation,
   subject discovery, authoring, validation and repairs, and compaction where
   logs support them. Link observations to supporting events when explaining a
   quality or efficiency difference. Logs do not establish what an agent
   attended to or prove that context degradation caused a defect.

3. **Results and supporting evidence.** Present the six quality ratings,
   findings and their rationales, quality-floor decision, operation completion,
   conformance, comparison eligibility, measurement completeness, and execution
   costs together. Include source and output identities, workflow and rubric
   revisions, the frozen reference assessment and probes, per-fact coverage,
   probe answers, claim-audit extent, and evidence links. Report known
   omissions, changed conditions, and concurrency limitations.

4. **Savings and adoption decisions.** Report baseline-relative savings only
   when comparable conditions and measurements support them. A candidate must
   meet the quality floor and completion eligibility in every selected scope; an
   average cannot hide a regression. Do not select a winner by tokens per score.
   One run per variant describes those runs without establishing dependable
   performance across runs or systems. This procedure does not require
   additional experiments; any capability-specific adoption threshold remains
   with that capability's qualification requirements.

5. **Output and evidence retention.** Keep models and evidence under the
   [retention conventions](../README.md#runs-and-comparisons). Retain each
   assessed output before a candidate changes, and use a new comparison
   destination for revised analysis. Ordinary Markdown and existing run records
   suffice; no scoring service, new schema, or reference-model generator is
   required.

## Reasoning effort trials

To measure how worker reasoning effort affects modeling, use the same model,
service tier, instructions, source revision, starting model, and scope. Vary
only the selected workers' effort and verify which setting actually ran.

1. **Worker measurements.** Compare elapsed time and tokens per worker alongside
   omissions or errors in the same sample of source-backed subjects, rules, and
   relationships. Report the trial separately from the workflow comparison,
   whose [accounting check](measurement.md#accounting-across-sessions) compares
   each observed worker effort with `xhigh`.

2. **Maintenance trials.** For a maintenance trial, start each run independently
   from the same verified baseline and apply the same target commit. Use the
   [maintenance completion conditions](../../modelers/shared/system-model-completion.md#maintenance-completion)
   to assess the result. Check the same changed facts and new relationships,
   including additions outside prior citations, and whether evidence at the
   target still supports claims carried forward from the baseline.
