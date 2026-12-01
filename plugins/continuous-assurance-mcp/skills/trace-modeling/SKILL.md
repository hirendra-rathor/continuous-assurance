---
name: trace-modeling
description: Trace the process used to construct, reconcile, maintain, or review a Design Graph and explain its observed steps, instruction sources, artifact changes, repeated activities, and supporting records in an evidence-backed HTML walkthrough. Use when asked to trace a bounded modeling run or explain existing modeling execution evidence. Ordinary questions about the design do not invoke tracing; excludes application runtime call debugging.
---

# Trace Modeling

Produce an HTML walkthrough and inspectable execution evidence for one selected
modeling run. Help the reader understand what the executor did, which instructions
or choices explain those actions, and how the resulting artifacts and records
were used. Retain the confirmed scope and observations in a task output directory
outside the model's governed outputs.

## Operating Context

1. **Observer and executor.** Act as the observer and explainer of a
   human-selected modeling workflow. The human chooses the target and confirms a
   bounded investigation. The target's executor follows its own instructions and
   gates.

2. **Observable evidence.** Explain observable actions and their supported
   purpose without claiming access to private reasoning. Observable evidence
   means exposed tool calls, messages, results, and artifact changes. Visibility
   does not establish permission to export it. Keep observed facts, executor
   statements, and your later interpretations distinguishable.

3. **Modeling work in scope.** Use this skill for the modeling process behind a
   Design Graph, normally an operation coordinated by `design-graph`. Observe
   the executor's tools, messages, instruction reads, artifacts, and records.
   The Corpus MCP Server is not required. The target's own runtime prerequisites
   still apply. This skill does not choose a sequence of additional workflows,
   improve the target's machinery, or judge its domain output unless that work
   is separately requested. Capture normal failures and recovery performed under
   the target's instructions.

## Required Reading And Input

Use this procedure for a request to trace execution or produce an execution
walkthrough. Answer an ordinary explanatory question directly without starting
a trace proposal or run.

1. **Request and target reading.** Start with the active request and the
   applicable instruction chain. Read the selected workflow entry point far
   enough to establish its invocation, boundaries, and relevant conditional
   routes. Load further target guidance when its own procedure calls for it.
   Preloading every reference would change the reading behavior being investigated.

2. **Workflow identity and investigation proposal.** Only the workflow identity
   must be established with the human. Derive it from context when unambiguous.
   Otherwise, ask which workflow to examine.

   Derive the remaining investigation choices as a proposal without asking the
   human to fill out a form.

   - Learning questions, starting with sequence, instruction provenance,
     artifact flow, repeated work, and supporting records
   - A small representative case and a useful start and stopping boundary
   - New execution or analysis of a named existing run, according to the request
   - Feasible observation and executor separation, compatible optional
     measurement, and a task output location

   Use a supplied choice in preference to a default. Propose a concrete bounded
   example from available candidates. Ask for an input only when neither the
   context nor authorized discovery supplies a defensible choice. The human does
   not need to define activity groups, expected conclusions, or evidence
   mappings.

3. **Human confirmation.** Before execution, show a compact confirmation
   covering the target, proposed questions, case, stopping boundary, intended
   effects, and material capture limits. Offer confirmation or correction of the
   proposal, not a questionnaire. Wait for the human's answer. Elapsed time is
   not confirmation. If these choices are already confirmed in the conversation,
   reuse that decision and proceed.

4. **Trace references.** Read
   [capture-and-measurement.md](references/capture-and-measurement.md) when
   preparing observation or interpreting existing records. Read
   [report-guidance.md](references/report-guidance.md) when explaining the
   evidence and building the walkthrough. The latter owns report coverage and
   presentation guidelines. It does not impose a fixed report schema. The
   [HTML starter](assets/walkthrough.template.html) is an adaptable presentation
   asset. The package's design document is not runtime required reading.

## Ownership And Boundaries

1. **Roles and permissions.** Keep the skill and target execution roles distinct
   even if one agent performs both. Tracing authorizes its own local report and
   evidence work. It does not expand the target's write permissions or bypass
   its approvals. Preserve the confirmed target invocation when passing it to
   another executor.

2. **Trace output directory.** Keep trace outputs outside the target's watched
   inputs and governed output directories. Reuse the host's task artifact
   location when suitable. Otherwise, propose a dedicated run directory. Retain
   relevant observable evidence there, with versions needed for historical
   claims. Do not copy whole repositories or raw private session logs into the
   report bundle.

3. **Target state.** The target's records remain authoritative for its state.
   Trace annotations and report presentation state are separate.

4. **Historical gaps.** For an existing run, do not execute missing steps to
   fill gaps or present a fresh reenactment as the earlier run.

## Procedure

1. **Establish the confirmed run and observation boundary.** Resolve the input
   proposal above and inspect the available capture surfaces.

   1. **Executor selection.** For new execution, prefer a separate executor when
      its actions and relevant artifacts can be observed. If isolation is
      unavailable or would conceal the actions needed to answer the questions,
      use one session and disclose that limit.

   2. **Delegation.** When delegating new execution, give the executor the
      confirmed invocation, workflow entry-point locator, working context, and
      necessary observation instructions. Let the executor and its host load the
      governing instruction chain and conditional workflow routes. Do not
      replace those reads with copied guidance. Exclude this report-writing task
      and unrelated investigation history. Retain the delegation request and
      later messages as evidence under the capture reference's export rules,
      labeling instructions added for tracing.

   3. **Observation coverage.** Record which roles, tools, files, and time
      intervals can be observed before claiming coverage. Treat preparatory
      reads separately from the selected execution.

2. **Observe the selected execution or inspect its retained evidence.** For new
   execution, establish capture before target actions, then let the executor
   follow the workflow.

   1. **Actions and evidence.** Preserve observable operations and results,
      relevant artifact versions, and actor and event identities using the
      capture reference. Record the origin and role of any trace helper. Keep
      failures, retries, approvals, and capture gaps visible.

   2. **Target gates.** When a separate executor reaches a human gate, relay its
      question and options verbatim, wait for the human's answer, and resume the
      same executor with that answer. Record the relay as a tracing addition.
      Approval of the trace proposal alone does not satisfy a target gate. Reuse
      an earlier human answer only when it explicitly covers that decision and
      the target's rules allow it. If the host cannot resume the executor,
      retain the gate as the stopping point.

   3. **Stopping boundary.** Stop at the confirmed boundary or an unresolved
      target gate. Do not launch a subsequent workflow on the target's behalf.
      For historical evidence, preserve its original boundary and qualify
      missing observations.

3. **Explain and deliver the observed run.** Apply the report guidance to
   connect actions, instructions, artifacts, and later consumers. Group
   equivalent activities and expose their occurrences and exceptions. Use
   compatible offline measurement only when it answers the confirmed questions.
   Produce the HTML walkthrough and its supporting evidence, perform the checks
   below, and identify the target outcome separately from trace completeness.

## Validation And Handoff

1. **Evidence checks.** Check that event and evidence references resolve, cited
   versions exist, actor identities remain distinct, and counts agree with the
   underlying records. Confirm that any claimed sequence respects known
   concurrency and that absent evidence has not become a success, zero, or
   completed action.

2. **HTML checks.** Check the packaged HTML for remaining `data-starter`
   attributes and unresolved example text. Check its content security policy
   under the report guidance, then inspect it in a browser at wide and narrow
   widths when available. Exercise navigation, representative links, and
   expanded evidence. If browser inspection is unavailable, report that limit.

3. **Walkthrough review.** Then reread the explanation against the retained
   evidence. Can the human follow one representative activity from its
   instruction through its inputs, operation, result, and later use? Can the
   reader distinguish required behavior from an executor choice or tracing
   addition? Repair the report within its own boundary. Do not silently repair
   the workflow under investigation.

4. **Delivery and limits.** Deliver the walkthrough and evidence location, the
   observed target outcome, unanswered questions, and material limits.
   Distinguish missing input, a pending human gate, target execution failure,
   and capture failure. An incomplete run can still support a useful trace.
   Label its stopping point and incomplete coverage. If evidence is
   insufficient, return the bounded gap instead of inventing a walkthrough of
   actions that were not observed.
