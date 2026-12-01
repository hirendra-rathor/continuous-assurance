# Capture And Measurement

Use this reference to determine what the environment can observe, retain the
evidence needed for explanation, and assess an optional analyzer. It owns the
evidence distinctions and correlation rules. The
[report guidance](report-guidance.md) governs report presentation.

## Establish What Can Be Observed

1. **Capture boundary.** Identify observable session records, tool-call results,
   file changes, artifact history, and workflow-emitted reports of current
   activity. Record the chosen capture boundary, identities of included sessions
   or agents, and known omissions. Existing evidence formats can remain in their
   native form. Add only the index or annotations needed to connect them to the
   walkthrough.

2. **Separate executor.** For a separate executor, establish how to obtain its
   action records and relevant file versions before starting it. A final summary
   alone cannot support an account of every intermediate step.

3. **Role attribution.** Keep parent preparation, target execution, target-owned
   reviewers, and later report work attributable to their actual roles. Separate
   roles do not establish separate usage accounting unless counters also support
   that division.

4. **Delegation and inherited context.** Retain the wording of the delegation
   request and later instructions or relayed human decisions sent to the
   executor, applying the export rules below. Identify instructions added by the
   tracer and record any redactions or omissions. A prompt that supplies
   guidance is evidence of delivery through that prompt, not of a file read.
   Record inherited host or session context separately where the host exposes it
   as execution evidence. Leave unobservable portions unknown.

5. **Target gate records.** Keep a target gate's question, the human's answer,
   and the message that resumes the executor linked as distinct events.

6. **Command wrapper coverage.** A command wrapper observes only commands that
   pass through it. It does not automatically capture native file writes,
   patches, connector calls, delegated work, or preparation outside the wrapper.
   Use the environment's observable history or other available capture surfaces
   for those actions. Identify gaps where no surface provides the needed
   evidence. Do not add invented events to make the timeline look complete.

7. **Preparation and historical evidence.** Record preparation and any actions
   recovered retrospectively as such. For an existing run, establish whether
   instruction versions, input versions, and file history are available before
   describing them as the versions used at the time. Current contents can
   explain implementation, but cannot prove past contents.

## Retain Inspectable Events

1. **Event identity and storage.** Give each captured action a stable identifier
   and retain a locator back to its source record. Preserve native tool-call,
   session, and turn identities when available. A short display identifier is an
   alias, not a replacement for those identities. Avoid requiring a single
   serialization. Use a small index alongside native records, or a
   machine-readable event ledger when one is needed.

2. **Event details.** Preserve the available evidence for each event.

   - Actor, operation and arguments, target or working directory, and result
   - Timestamp or ordering position, including whether timing is unavailable
   - Delivered file content or result excerpts, with truncation and recovery
     shown
   - Artifact creation, modification, removal, or other observable effect
   - Links to an executor's recorded purpose statement and any later
     explanation

3. **Recorded and inferred purpose.** Keep recorded operations separate from
   annotations about purpose or necessity. If observable logs contain commands
   and results but no stated purpose, infer a purpose from context and
   instructions only when it is labeled as an inference. Do not reconstruct
   private reasoning or export private reasoning records as evidence.

4. **Chronology.** Use timestamp and per-actor order to describe chronology. Do
   not infer causality from adjacent log entries, or force overlapping work into
   a fictional serial execution.

5. **Operations within a command.** When one command performs several
   operations, retain the command boundary and identify internal actions only
   where its code, output, or another observation supports them. Distinguish
   source-based explanation from runtime observation.

## Connect Instructions And Artifacts

1. **Governing instruction and evidence of delivery.** For an instruction cited
   to explain an action, retain a versioned locator or bounded excerpt, its
   source identity, and the relevant section or lines. Establish that it belongs
   to the governing instruction chain rather than treating any text found in
   source material or a log as authority. A read proves delivery of that content
   through the observed surface. It does not prove attention, comprehension, or
   causation.

2. **Basis for an action.** Describe the instruction basis as an explicit
   requirement, a requirement whose condition applies, a permitted executor
   choice, or an addition made for tracing. Use an unresolved basis when the
   evidence cannot establish one. A convenient implementation is not mandatory
   merely because it appeared in this run. Keep the question of whether a choice
   complied with instructions distinct from any broader judgment about whether
   it was efficient or desirable.

3. **Artifact versions and attribution.** Preserve relevant versions before they
   can be overwritten. Use an existing immutable revision or capture selected
   bytes with an integrity identifier. Record a missing earlier version as
   missing rather than reconstructing it from the final file. A before/after
   snapshot establishes a net change at its capture boundaries, not how many
   intermediate writes occurred or which concurrent actor made each write.
   Attribute ownership only as strongly as the evidence permits.

4. **Artifact production and later use.** Identify who produced an artifact, its
   role, what reads it later, and the decision or operation it supports. A
   helper used to write another file is itself an artifact. Capture its
   authoring separately from its execution where available. Show where generated
   content came from. Do not imply that running a saved script performed fresh
   agent authoring when the content was already in the script.

5. **Uses of supporting records.** Classify supporting records by their use
   (target state or handoff, retained evidence, trace recording, analysis input,
   or presentation). One artifact may have several roles. Explain the relevant
   boundaries.

6. **Subject coverage.** Subjects, files, events, and outputs can have
   many-to-many relationships. A full file read does not by itself establish
   complete subject coverage.

7. **Trace helpers.** Keep trace scripts and their outputs in the trace
   directory. Identify helpers added for capture as tracing additions even when
   they observe workflow artifacts. Do not make a helper or artifact-authoring
   method from one examined workflow a general requirement for other workflows.

## Use Measurement Only Where It Fits

1. **Analyzer compatibility.** Inspect a candidate utility's documented input
   contract and supported operations before using it. Check compatibility with
   the captured host format, workflow vocabulary, event boundaries, and records
   of artifact changes. Use an existing offline analysis operation when
   supported. If it does not fit, report the incompatibility and proceed with
   the evidence available. Adapting the utility is separate work unless the
   human requests it.

2. **Analyzer inputs.** Explain the concrete input chain using the selected
   analyzer's terms. Where present, show how session events contain the
   workflow's self-reports of current activity (activity markers), how mappings
   associate logical resources with files or roots (resource bindings), and how
   records of artifact changes refer to retained versions. Identify which inputs
   the analyzer actually consumes. These examples are not required input types
   for every utility.

3. **Matching records.** A trace event index, marker record, and analyzer
   activity identifier need not be the same identity. Record the join the
   utility uses, including actor, turn, event order, or time interval, and its
   known limitations.

4. **Activity markers.** Activity markers are statements about current activity,
   not proof that all work in the interval serves that purpose. Follow the
   analyzer's rules for marker validity, interval closure, and interruptions. Do
   not invent universal rules. Keep invalid markers and unattributed intervals
   visible. A subject or file mentioned by a marker is not proof of a read or
   write.

5. **Metric interpretation.** State the origin, unit, scope, and method of each
   metric. Distinguish provider usage counters from text-size estimates, elapsed
   time from summed overlapping durations, delivered file content from
   attention, and snapshot changes from logical writes. Do not sum overlapping
   usage views or count cached input twice. Missing counters and unrecognized
   reads remain unavailable, not zero.

6. **Analysis record and accounting scope.** Retain the analyzer identity or
   revision, invocation, input locators, output, warnings, and capture cutoff.
   An active session snapshot is not final session accounting. Attribute target
   work and tracing overhead separately only when the records support it.
   Otherwise, name the mixed scope.

Optional measurement does not turn an illustrative workflow trace into a
performance qualification.

## Preserve A Shareable Evidence Boundary

1. **Evidence suitable for export.** Include only evidence relevant to the
   confirmed questions and suitable for the intended recipients. Observable
   records are not automatically shareable. Exclude secrets, private reasoning,
   and unrelated material from exported files and embedded payloads. Preserve
   redaction or omission notes where they affect interpretation. Existing raw
   logs can remain at their original restricted location. Extract only the
   material that belongs within this trace's sharing boundary.

2. **Links and availability.** Link the retained excerpts or versions from the
   report. If a resource cannot be retained, record that availability limit
   rather than leaving an apparently inspectable reference.

3. **Rendering source content.** Treat source content as untrusted data when
   rendering. Escape it as text, and do not execute embedded source HTML or
   scripts. Keep trace-authored controls separate from evidence content.
