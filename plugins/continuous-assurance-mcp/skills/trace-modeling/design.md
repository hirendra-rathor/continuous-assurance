# Trace Modeling Design

This document helps skill maintainers assess how observation, target execution,
and explanation remain distinct while the report adapts to different modeling operations.
It is not runtime reading. [SKILL.md](SKILL.md) owns invocation, authority,
execution, and validation. The
[capture reference](references/capture-and-measurement.md) owns evidence and
measurement interpretation; the [report guidance](references/report-guidance.md)
owns the reader's coverage and presentation criteria. The
[HTML asset](assets/walkthrough.template.html) supplies replaceable presentation
components rather than additional workflow rules.

## Design Summary

This diagnostic skill explains the process behind a Design Graph. It derives a small
investigation proposal and asks the reader to confirm or correct it. Requiring
the reader to formulate questions, activity groups, and evidence mappings would
shift the investigation's work onto the person seeking help. Confirmation still
matters because the proposed case and stopping point determine both the lesson
and the target's possible effects.

The skill diagnoses the execution of workflow machinery, so its responsibility
is workflow-development. Its walkthrough is not a domain instance artifact.
Natural-language requests to trace execution remain valid invocations; ordinary
questions about a workflow receive an explanation without starting this procedure.

The target workflow retains its own execution contract. A separate executor is
preferred when its actions are observable, so report preparation does not
become indistinguishable from target work. The same-session route remains useful
when isolation would hide the operations under investigation. Neither route
guarantees full observation or independent usage counters; the report's claims
are bounded by the actual capture surfaces.

The executor receives an invocation and entry-point locator, then follows its
own instruction-loading routes. Retaining the delegation request makes that
initial instruction source inspectable without substituting copied guidance
for observed reads. The tracer relays target-owned human gates and their answers
to the same executor; confirming an investigation does not delegate those
decisions to the tracer. A host that cannot resume the executor limits the run
at that gate.

The package fixes evidence distinctions and leaves presentation adaptable.
Stable references let a reader move between a representative activity, every
captured occurrence, and the evidence. A universal event schema or a required
analyzer would couple the skill to capabilities that unrelated workflows may
not share. Existing log formats and optional utilities remain usable through
the capture reference's correlation rules.

Reconsider this shape if repeated executions require the same deterministic
capture or rendering code, or if evidence shows that the flexible presentation
repeatedly hides a necessary distinction. Such evidence may justify a reusable
helper or narrower presentation contract; it does not justify importing one
modeling operation's artifact conventions into all traces.

## Responsibility And Decision Boundaries

| Participant | Receives and produces | Decision boundary |
| --- | --- | --- |
| Human | Receives a derived investigation proposal; confirms or changes it and later evaluates the walkthrough. | Selects the target, investigation scope, and any target-owned approvals. |
| Tracing agent | Receives the confirmed scope and observable records; produces linked evidence and an authored explanation. | Selects representative activities and explains supported relationships without changing target authority. |
| Target executor | Receives the confirmed invocation and its governing instructions; produces the target's actions and artifacts. | Performs target work and follows its normal gates and recovery rules. |
| Optional analyzer | Receives inputs compatible with its existing contract; produces metrics and diagnostics. | Calculates supported measurements; does not establish intent, comprehension, or overall trace completeness. |

The exchange begins with a human-confirmed proposal. Observation is established
before an approved new execution; historical analysis instead binds its claims
to retained evidence. The tracing agent connects the observed result to its
instructions and artifacts, then presents a walkthrough with the capture limits.
A pending target gate remains a human decision, even if a partial walkthrough
can already explain the work completed so far.

## Durable And Task-Local Boundaries

The repository version is the maintained skill source. An installed copy can
execute using its package-local references without this design document or the
source repository's development guidance.

Each trace retains its confirmed scope, relevant shareable evidence, and report in
a task output directory. Artifact versions preserve the historical basis for
claims; a current file is not a substitute for an unretained earlier version.
Target outputs remain governed by their own workflow. Private raw session logs
are outside the exported evidence boundary.

Structural validation and fresh-context dry runs can
expose broken references, ambiguous routes, or unnecessary machinery, but do not
establish that every host exposes sufficient evidence. Assess each walkthrough
against the observations available for that run.
