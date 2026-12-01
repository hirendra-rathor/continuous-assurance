# System model measurement

Evaluate compact modeling quality with the [quality criteria](criteria.md)
and analyze retained execution evidence with the offline tools described here.
The [evaluation evidence conventions](../README.md#runs-and-comparisons) keep
individual runs and later comparisons separate.

This release provides `analyze` and `account` from a source checkout. The detailed
construction launcher, its plan template, and its live execution procedure have
been retired. Historical logs and measurement records remain valid analysis
inputs; they do not make detailed modeling available in this release.

| Command | Purpose |
| --- | --- |
| `python -m tools.construction_measurement analyze` | Inspect selected retained logs, resource deliveries, activity, validation, and artifact evidence. |
| `python -m tools.construction_measurement account /absolute/accounting-input.yaml` | Combine selected analysis reports across sessions with deduplication and explicit attribution. |

[The analysis flow](execution.mmd) shows the retained evidence boundary.
[Context and completion](context-and-completion.md) explains detailed loading,
repair, and timing interpretation.

For comparisons spanning compact construction, reconciliation, and independent
review, use the [comparison procedure](comparison.md).
It uses these offline measurements with prepared-model operations.

## Offline analysis

Run the analysis from a prepared Continuous Assurance environment.

```sh
uv run --locked python -m tools.construction_measurement analyze \
  --cli /absolute/run/events.jsonl \
  --rollout /absolute/run/rollout.jsonl \
  --thread-id SESSION_ID --turn-id TURN_ID > /absolute/run/analysis.yaml
```

1. **Log and turn selection.** Both log inputs are optional, so a missing
   detailed rollout does not hide the CLI evidence. A rollout requires explicit
   thread and turn selection to exclude historical turns in resumed or forked
   logs. Repeat `--turn-id` to select a known set. Diagnostics retain malformed
   or missing log locations without claiming complete measurement coverage.

2. **CLI release and log format.** For the CLI's `--json` stream, see the
   official
   [non-interactive mode guide](https://learn.chatgpt.com/docs/non-interactive-mode).
   Detailed rollout fields are a local observation, not a stable public
   interface. The initial adapter recognizes `token_usage_record`,
   `turn_context`, and `event_msg.item_completed` records observed in CLI
   0.155.0-alpha.9.2. Requalify the adapter's handling of these records when
   analyzing evidence from a different CLI release.

3. **Usage views and item counts.** Token output retains CLI turn totals, unique
   rollout response sums, and the last rollout total for each selected turn as
   separate views. Conflicts are reported; the analyzer neither averages nor
   silently substitutes one view. Cached input and reasoning counts are subsets,
   not additional tokens. Missing counters remain unknown. Event and response
   identities prevent duplicate records from inflating counts. The analyzer
   prefers rollout item evidence when available and never adds CLI item counts
   to their rollout counterparts.

   For duplicate usage identities, missing counters are filled from other
   copies; conflicting counter values retain the first value and produce a
   diagnostic with both values. Malformed counters and unusable timestamps have
   source and line diagnostics. A counter missing from any distinct response is
   not partially summed. Partial rollout evidence can omit items present only in
   the CLI log; preserve both raw sources when interpreting counts.

4. **Marker timestamps and the final turn.** Supply
   `--receipts /absolute/run/receipts.jsonl` for CLI marker timestamps and
   `--end-at <observed-UTC-stop>` to close the final selected turn when it has
   no recorded end. For several turns, the analyzer establishes their order from
   recorded task starts or turn contexts, or from CLI items carrying turn
   identities. If the evidence cannot order every selected turn, the final span
   remains untimed and the report records `final-turn-order-unavailable`.
   Earlier unfinished turns remain untimed; the supplied stop never replaces a
   recorded end. Use receipts and stop times only when they were retained.

5. **Activity attribution and overlapping intervals.** Time between
   self-reported boundaries is approximate activity attribution; it includes any
   tool execution or compaction in that span. Markers require a purpose, and
   invalid markers or compaction end the preceding attribution. The report
   separates known purposes, explicit unknown purposes, and unattributed elapsed
   time, provider usage, and resource deliveries. Untimed spans remain visible.

   Command and compaction durations use unions of available event intervals.
   Those intervals may overlap each other and must not be added to wall-clock
   time.

6. **Command preview notices.** The `commands_with_truncation_notice` counter
   and `tool_outputs.command_previews_with_notice` count commands with a
   formatted preview notice or, when that preview is missing, empty, or not a
   string, a standalone `... command output truncated for persistence ...`
   marker in `aggregated_output`. The aggregate fallback does not match response
   truncation markers that may occur in ordinary stdout. Each `command_previews`
   record identifies the selected field in `notice_source`: `formatted_output`
   or `aggregated_output`. A nonempty formatted preview takes precedence, even
   when its aggregate contains the persistence marker. These command counts do
   not establish losses of model-visible text.

7. **Truncation and delivery in retained responses.** `tool_outputs` separately
   records notices in enclosing responses and their decoded command results. A
   persistence marker printed in either response layer is content, not a
   response truncation signal. A full command output found in a retained
   response can resolve a shortened formatted preview. An aggregate clipped for
   persistence cannot establish full output; its delivery remains unresolved
   even if the clipped text appears in a response. Response items use their
   nested turn identity and are deduplicated by selected turn and call.
   Conflicting copies cannot establish full delivery. These layer-specific
   counts are not additive and do not prove model attention or provider-side
   retention.

   Response notice matching recognizes Codex's inline Unicode ellipsis markers
   for both tokens and characters, as well as its warning header and legacy
   ASCII form. Printed JSON results split only at LF separators, preserving
   Unicode line characters inside strings. Analysis streams the rollout and
   retains response items for delivery matching; memory still grows with
   retained responses and selected command evidence, rather than remaining
   constant for arbitrary logs.

8. **Evidence of rereading and marker overhead.** Identical parsed retrieval
   commands suggest rereading; mixed or opaque commands remain unclassified.
   Activity markers are self-reports, and their byte count measures recorded
   volume, not incremental inference cost.

Each analysis describes selected turns in one session. Use the accounting
operation below to include required helper and repair sessions without mixing
their usage with comparison or development work.

## Accounting across sessions

Create an accounting input using the `accounting_input` definition in
[measurement.schema.yaml](measurement.schema.yaml).

1. **Session inventory.** Analyze each primary, helper, and repair session with
   explicit session and turn identities. Include unsuccessful repairs when they
   contributed to the result. Retain the analysis paths and selected usage
   views, and confirm `modeling_sessions_complete: true` only after checking
   that every required modeling session is represented.

   Each inventory entry has an absolute `path` to an analysis report, a `role`,
   and one `usage_view`. Roles `modeler`, `helper`, and `repair` contribute to
   the modeling total. The report gives `comparison-analysis` and
   `development-setup` their own totals so a comparison can distinguish modeling
   cost from one-time work.

2. **Usage view for a session.** Select one usage view per session across all
   copies of its evidence. Choose `rollout_response_sum` only when its counters
   cover the selected turns; otherwise retain an available alternative such as
   `cli_turn_totals` with its coverage limitations. A chosen view does not
   establish completeness. Never select an unrelated latest rollout or overwrite
   earlier analyses to assemble the inventory. Missing external inference
   remains a gap.

3. **Duplicate evidence and conflicting records.** Provider session, turn, and
   response identities deduplicate repeated records. A later analysis can
   replace an empty missing-response placeholder when it identifies responses
   for the same session and turn under the same role. Placeholders for other
   turns still leave their counters unknown, and the original analysis files
   remain unchanged. CLI turn ordinals are usable only within the same captured
   stream; separate captures of a session require provider turn identities.
   Conflicting attribution or view selection fails admission. Conflicting
   observations remain diagnostics.

   If a saved analysis has only usage totals, reanalyze its retained logs before
   aggregating sessions. The totals alone cannot identify duplicate usage.

4. **Combine the reports and interpret inference totals.**

   ```sh
   uv run --locked python -m tools.construction_measurement account \
     /absolute/run/accounting-input-complete.yaml > /absolute/run/accounting-complete.yaml
   ```

   `total_inference_tokens` is actual input plus output. Cached input is a
   subset of input, and reasoning output is a subset of output; neither is added
   again. The report retains all four counters and the identities behind them. A
   counter missing from any selected record remains null in the total. An
   unfinished turn without usage prevents a complete total, while observed
   partial records remain available. Invalid subset sizes and inconsistent
   provider totals are reported without replacing their evidence.

5. **Worker settings and comparison cost.** Each analysis retains requested
   settings, recorded launch settings, and observed turn contexts separately.
   Record launch settings only from retained dispatch evidence. The accounting
   contract checks the required worker effort of `xhigh` and keeps unknown or
   mismatched settings visible; it does not launch or override sessions.
   Comparison analysis stays outside the modeling total.

6. **Elapsed time and query measurements.** Use `observations` to record
   end-to-end elapsed time and query measurements. Name the estimator for any
   query payload token estimate. The report keeps these estimates separate from
   measured inference usage. Count overlapping lifecycle and query durations
   only once in end-to-end elapsed time.

## Contract and validation

1. **Accounting input compatibility.** The measurement schema defines analysis,
   accounting, activity, lifecycle, and artifact observation records. When
   reusing an accounting input, check its session roles and observation fields
   against the current schema. The `account` command rejects unsupported values
   before reading the listed reports.

2. **Offline tests.** Run the offline tests to check how the tools handle
   malformed or incomplete evidence, duplicate events, scoped attribution, and
   retained validation reports.

   ```sh
   uv run --locked pytest tests/ -m scope_measurement
   ```

3. **Evidence and provenance.** Keep raw evidence and detailed reports outside
   the repository. Preserve the observed source, tooling, modeler, and Semantic
   Area revisions when comparing results. Different inputs or missing provenance
   limit the conclusions a comparison can support.
