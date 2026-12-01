# Inspect guidance loading and completion time

Use the construction analyzer to investigate which resources arrive before the
activities that need them and where elapsed time and provider usage accumulate.
The analyzer reads retained evidence without executing captured commands. It
preserves the original usage views and their accounting rules.

## Analyze retained evidence

Use a prepared Continuous Assurance environment and a new output directory
outside the engine, source, and corpus repositories. Preserve the original logs
and candidate checkout.

1. **Session, turns, and output paths.** Select the session and every
   contributing turn from the retained invocation; an unrelated recent session
   is not a substitute. The report path must be new. Shell redirection can
   replace an existing analysis, so choose a new destination for each
   investigation.

   ```sh
   uv run --locked python -m tools.construction_measurement analyze \
     --cli /absolute/run/events.jsonl \
     --rollout /absolute/run/rollout.jsonl \
     --thread-id SESSION_ID --turn-id TURN_ID \
     --receipts /absolute/run/receipts.jsonl \
     --lifecycle /absolute/run/stop.yaml \
     --resources /absolute/investigation/resources.yaml \
     --report /absolute/investigation/report.md \
     > /absolute/investigation/analysis.yaml
   ```

2. **Admission and analysis results.** Missing logs produce gaps; a session
   mismatch or invalid configuration fails admission. Correct the input
   selection and analyze again without modifying the retained evidence. The CLI
   prints schema-validated YAML; `construction` contains the resource, activity,
   response, call, and timing ledgers. The Markdown report projects those
   ledgers for inspection and never includes delivered file bodies.

3. **Optional resource bindings.** Bindings identify roots from retained
   invocation provenance. The analyzer does not read current files under these
   roots or reconstruct an earlier version from a final checkout.
   Give every binding a distinct name and path. The most specific matching root
   determines the resource identity and category.

   ```yaml
   - name: tooling
     path: /absolute/pinned-tooling
     role: tooling
     revision: aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa # Replace with retained commit.
   - name: source
     path: /absolute/pinned-source
     role: source
     revision: bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb # Replace with retained commit.
   - name: candidate
     path: /absolute/candidate-root
     role: candidate
   - name: invocation
     path: /absolute/run
     role: invocation
   ```

   An independently supplied Semantic Area directory uses `role: areas`; an
   area-specific binding may record `area_release`. Omit revisions that were not
   recorded. A resource without a matching binding retains its absolute path and
   may remain unclassified. A fragment hash identifies the delivered text, not
   the version of an entire mutable file. A pinned source or tooling revision
   records the operator's supplied provenance; the analyzer does not verify that
   checkout.

## Review the loading schedule

1. **Deliveries and payload size.** The resource timeline records the selected
   session, turn, call, output line, time, activity, delivered range, bytes, and
   fragment hash. Token estimates use Unicode characters divided by four. They
   describe payload size and never enter provider usage totals.

2. **Reader commands and guidance requests.** Parsed reader commands record
   requested paths and cursors separately. A command is associated with a call
   through complete output matching; when repeated outputs are ambiguous,
   enclosing timestamps can disambiguate them. Unresolved associations remain
   visible.

   The separate `guidance_requests` ledger counts literal guidance path
   selections and content requests, retaining phase, requested resources,
   explicit byte limit, exit code, and response association when observed. A
   successful command does not prove instruction delivery.
   `structured_response_observed` requires a complete command-output match in
   one non-conflicting response and a decodable reader result. That result may
   be one page; its ranges and completion state remain in the delivery ledger.
   Flattened prose and clipped outputs stay unqualified. These request counts do
   not include opaque shell programs.

   The analyzer normalizes a request's root lexically and resolves a relative
   root against the command's recorded working directory. It does not inspect
   current symlinks to infer a historical root. Unmatched roots remain qualified
   gaps.

3. **Evidence of delivered ranges.** The analyzer recognizes complete structured
   `files.read` segments, including the `reading` result inside
   `construction.guidance` bundles and segments inside printed command results.
   Bundle delivery preserves file and range attribution; the analyzer does not
   reopen an invocation or bundle configuration to reconstruct its historical
   path query. Without a recorded literal read command, request association and
   confirmed continuation remain unavailable. The analyzer does not execute or
   interpret arbitrary shell programs. Undecodable output, conflicting copies,
   and opaque reads cannot establish delivered ranges. A truncated response can
   still contain complete independently decoded segments; its truncation
   qualification remains attached. Reader pagination is distinct from truncation
   at an enclosing tool layer. Initial injected instructions cannot generally be
   attributed to files.

4. **Range overlap and restoration.** Range overlap compares the most recently
   observed text at each position across the selected turns in one session. The
   ledger distinguishes a first delivery, confirmed pagination continuation,
   overlapping reread, new range, and changed overlapping content. A later
   delivery in another compaction window records restoration evidence without
   claiming that compaction removed all earlier content.

5. **Compaction boundaries.** Activity attribution, context windows, and
   exposure cutoffs use the same observed compaction boundaries, including
   completed compaction items and `compacted` events without a provider response
   identity. The response identity is required only to classify provider
   compaction usage.

   Duplicate event copies count once. When a `compacted` event falls within one
   completed compaction item's recorded interval and the match is unique in both
   directions, the analyzer keeps one boundary with both evidence locations.
   Ambiguous matches remain separate observations with a diagnostic. Within the
   rollout, record order determines which side of a boundary contains a
   delivery. CLI-only boundaries require timestamps to place them relative to
   rollout deliveries; unusable timestamps leave an ordering gap and are
   excluded from the observed window count and exposure cutoff.

6. **Assessing guidance deferral.** Use the ranked resources and their activity
   links to assess deferral against the
   [construction workflow](../../modelers/compact/workflows/system-model-construction/main.md).
   Under that workflow, selected semantic vocabulary precedes discovery,
   applicable methods precede dependent investigation, and representation rules
   precede authoring or review. The next non-loading activity is a temporal
   observation. It does not establish which activity first required the resource
   or authorize a different loading policy. Perspective, Facet kind, and batch
   fields on activity markers provide more specific context when recorded.

7. **Estimated exposure before a gap or compaction.** Exposure estimates count
   later provider response completions before the next observed compaction or
   omitted turn. Intervening omitted turns produce a gap because their reads and
   compactions are not part of the selected history. These estimates do not
   count proven request inclusions. Provider-side retention, attention, and
   actual inclusion of a particular resource in a request remain unavailable
   unless separately captured by the provider.

## Interpret completion time

1. **Provider responses and marker purposes.** Provider responses retain their
   session, turn, response identity, counters, completion timestamp, and
   association with the current valid activity marker in that turn. Each marker
   must declare a purpose, including `unknown` when the modeler cannot identify
   it. A marker missing this field is invalid; the analyzer does not infer a
   purpose from its broad activity or a changed filename.

2. **Activity marker boundaries.** The marker is a self-report. Its span ends at
   the next marker, an invalid marker, observed compaction, or the end of the
   turn. A new turn starts without an activity label, and compaction requires a
   fresh marker before work resumes. Within one capture, record order
   distinguishes events that share a timestamp. The report retains invalid
   marker locations and counts both valid and invalid marker bytes as
   instrumentation.

3. **Attribution coverage.** The attribution coverage table separates known
   purposes, explicit unknown purposes, and work without a usable marker. It
   reports elapsed time, provider usage, and resource deliveries for each
   category. Elapsed coverage partitions selected wall time only when turn
   bounds and marker timestamps support that calculation; otherwise it remains
   unavailable. The elapsed spans include tool execution and compaction within
   their bounds. Provider compaction usage is identified mechanically and
   reported separately from modeler attribution. Coverage measures recorded
   labels; it cannot detect an unannounced activity change or prove that the
   modeler performed the declared work. Time before the first retained marker
   remains unattributed, including startup and producing the marker itself. An
   incomplete-attribution diagnostic therefore does not by itself establish that
   the modeler omitted a required marker.

4. **Inference counters and response identities.** Input and output are the
   additive inference counters. Cached input and reasoning output remain
   subsets. The report includes response counts and the distribution of provider
   input sizes. Missing counters remain unavailable, and conflicting usage
   copies retain the existing analyzer's diagnostics. Call and response
   identities are separate; temporal attribution does not invent a provider
   response identity for a tool call.

5. **Elapsed time across layers.** Measured timing retains tool turnaround,
   command and compaction intervals, assistant message lifecycles, and explicit
   provider request intervals when available. Each layer uses interval unions.
   The union across layers, clipped to selected turn bounds, determines observed
   and unexplained wall time; the layer totals are not additive. The unexplained
   interval cannot establish reasoning time. Assistant message lifecycle timing
   does not isolate output-generation time. Operator lifecycle durations use the
   supervisor's monotonic clock and remain separate from timestamps recorded in
   the rollout.

6. **Instrumentation overhead.** Analysis duration and activity-marker bytes
   report available overhead. They do not isolate the incremental inference cost
   of instrumentation.

Keep detailed ledgers outside Git and use the existing accounting inventory to
include all required helper or repair sessions. A single-session report does not
establish complete run accounting.

## Collect evidence from compact modeling

1. **Evidence from the modeling session.** Follow the compact method's
   [optional measurement procedure](../../modelers/compact/methodology/main.md#optional-measurement)
   for an authorized modeling session. Retain available logs, session and turn
   identities, settings, and observed start and stop times. The offline commands
   do not launch sessions or collect receipt snapshots automatically. Missing
   evidence remains unknown; do not reconstruct it from a final candidate.

2. **Historical collector snapshots.** The analyzer accepts historical collector
   snapshots through `--artifacts`. The retained observation format identifies
   its counting boundary and provenance, so it can be interpreted without
   restoring the retired detailed launcher.

## Measure validation errors and repairs

The analyzer derives `construction.validation` from retained validation reports
and repair markers. It does not run a validator, reopen candidate files, or
validate a write. The existing end-of-group model and record checks produce the
evidence. Preserve their failed reports as well as their eventual passing result.

In a measured run, the agent emits activity markers without adding a per-facet
event, diagnostic list, or counter.

1. **Validation and inspection markers.** Emit `validation-execution` before
   running checks and `validation-report-inspection` before examining findings.

2. **Repair batches and their report references.** A repair batch uses
   `representation-repair` for Markdown or profile corrections, or
   `semantic-correction` for changes to meaning or support. Supply
   `repair_origin` as `validation`, `self-review`, `other`, or `unknown`, and
   retain the same `batch` while continuing the repair across turns or context
   recovery.

   ```text
   CONSTRUCTION_ACTIVITY {"activity":"validation-repair","purpose":"representation-repair","subject":"request buffer fields","reason":"repair","batch":"buffer-repair-1","repair_origin":"validation","validation_report":"validation/attempt-id/report.json"}
   ```

   Replace the example report path with the immutable path returned by
   validation; an absolute path is also accepted. Do not use a mutable
   group-local reference. The report reference attributes the repair; it cannot
   instruct the analyzer to read a file. The analyzer links only reports already
   captured in retained evidence for this session. Missing references and older
   markers without an origin remain gaps.

   When older markers omit `batch`, snapshots join the active rollout marker.
   With no rollout identity, identical markers in one turn form one attribution
   group; their missing batch identity and timing remain unavailable.

The report distinguishes the following measurements.

| Measurement | Interpretation |
| --- | --- |
| Observed attempts | Distinct immutable report identities, including separate model and record checks. Repeated captures, diagnostic pagination, and report reuse add no execution. Reports first captured at the initial snapshot or in excluded turns supply reuse evidence without adding a selected execution. Older audits can identify an immutable report through its canonical UUID archive path and verified digest. |
| Error occurrences | Error diagnostics grouped by code and category. Warnings remain visible in the detailed attempt ledger. A repeated key uses code, severity, owner, repository, path, subject, and pointer; it ignores shifted line numbers and does not establish a common root cause. |
| First observed representation result | Each created or modified `model/<area>/<facet-kind>/<subject>.md` enters once, at its first observed model check. Remove paths deleted before that check; retain results already observed. A located representation error establishes failure. A pass requires completed source checks, no tooling error, and no unclassified error on that Facet or at an unknown location. Unlocated representation errors also prevent a pass. Otherwise the result stays unknown, even if a later attempt passes. |
| Failure rate | Failed Facets divided by Facets with conclusive first results. Show passed, failed, and unknown counts together; this rate describes the conclusive subset. A zero denominator leaves the rate unavailable. |
| Rechecks and repairs | A recheck follows a failed report of the same operation kind. Repair batches identify their origin, linked findings, observed changed Facets, marker spans, and available provider counters. Temporal order alone does not prove the repair caused a recheck. |

1. **Diagnostic categories.** Diagnostic classification names specific codes in
   the offline analyzer and is qualified against the shared diagnostic catalog.
   It separates Markdown convention, profile conformance,
   semantic/reference/evidence, and tooling/contract failures. An unclassified
   code remains `unknown`; a source-phase failure is not automatically a
   formatting error. A profile value error may concern a declared constraint as
   well as its encoding, so that category does not assert a purely syntactic
   cause.

2. **Gaps in the observed reports.** Counts cover observed reports. Multiple
   validation executions between receipt snapshots can leave only the latest
   reference visible. Missing captures, failures before a report is produced,
   unavailable payloads, and blocked checks cannot establish zero errors. Keep
   these limits and attribution gaps beside the counts. An empty model reference
   affects pending first checks when its failure first appears, not on every
   reread. A record-reference failure does not hide model checks.

3. **Retained results and overhead.** Detailed attempts and repair records stay
   outside Git; the corpus measurement retains aggregate counts and the evidence
   link. Existing collector and analysis timings expose instrumentation overhead
   without adding it to elapsed time again.

## Analyze an earlier artifact audit

Provider turn identities support explicit turn selection. CLI ordinal identities
remain local to their captured stream. A partial provider-turn selection cannot
admit artifact records whose ordinal has no provider mapping.

1. **Collector captures and missing payloads.** Pass
   `--artifacts /absolute/evidence/artifact-observations.jsonl` to include a
   saved collector capture. The analyzer verifies retained version payloads
   within that evidence directory. Missing, changed, or out-of-boundary payloads
   remain gaps, without replacing the recorded hashes or reading arbitrary
   evidence links.

2. **Logical writes from an earlier audit.** When an earlier audit supplies
   logical writes but no snapshots, normalize only its selected-session records
   into JSONL conforming to `artifact_observation` in
   [the measurement schema](measurement.schema.yaml). Use
   `origin: retained-audit`, a stable `observation_id` for each audit batch, its
   session and turn, and the original evidence locators on every change. State
   the audit's counting boundary in `boundary`. Preserve repeated writes to one
   file when the audit distinguished them. Record `logical_writes` only when
   that audit established the count.

   Keep `before` and `after` null when earlier bytes were not captured, and
   leave `changed_sections` empty with that missing-version qualification. A
   final candidate is not evidence of an intermediate version. Retain a
   supported repair classification and its basis; use `unknown` otherwise.
   No captured Python or shell command is replayed to reconstruct these records.

3. **Counting limits.** Duplicate observation identities do not inflate counts;
   conflicting copies produce a gap. An audit and collector capture provide
   different count boundaries and their totals are reported separately.
