<!--
Use this template through `main.md` in this directory. Instantiate it as
`design.md` only when the accepted shape checkpoint identifies a durable review
or maintenance need that the runtime instructions should not carry. Replace
angle-bracket placeholders, remove template-only comments, and omit conditional
sections that do not serve that need.

This document is a non-runtime member of the reviewed workflow-definition
package. It explains load-bearing rationale and cross-surface behavior; it does
not own executable instructions, schemas, command semantics, state transitions,
or validation rules. Name the canonical owners of those behaviors and repair
them before synchronizing this explanation when a discrepancy is found.

Preserve durable decisions and their load-bearing rationale rather than a
conversation transcript. Reference exact owning paths instead of copying field
contracts, command help, validator internals, or other detail that can evolve
independently. In interaction tables and diagrams, include only the input,
receipt, transition, or effect needed to explain how responsibility crosses
owners; leave the complete executable contract at its runtime owner.
-->

# <Workflow Name> Execution Design

<!--
Name the review or maintenance consumer and the cross-surface question this
document helps that consumer understand. Identify every canonical owner needed
to resolve a discrepancy.
-->

This document explains <load-bearing workflow design and interaction boundary>
for <review or maintenance consumer>. It is a review and maintenance aid, not
an additional workflow contract. Executable responsibilities remain owned by
<exact workflow instructions, manifest, templates, schemas, implementation, and
other canonical runtime paths>. If this explanation diverges from an owning
artifact, classify the defect at its actual owner, repair that owner when
authorized, and then update this document.

## Design Summary

<!--
State the decision question, selected direction, authority, material context,
constraints, consequences, residual risk, and reconsideration trigger. Keep
the explanation centered on why the chosen workflow shape serves its consumer.
-->

- Decision question: <Cross-surface workflow-design question resolved>.
- Selected direction: <Chosen design and its defining boundary>.
- Decision authority: <Human, accepted contract, or other exact authority>.
- Context and constraints: <Facts and constraints that materially shaped the
  decision>.
- Consequences and residual risk: <Important benefits, costs, limitations, and
  remaining risk>.
- Reconsider when: <Concrete evidence or condition that reopens the decision>.

### Alternatives

<!--
Retain each viable rejected or deferred alternative whose rationale later work
would otherwise have to reconstruct. Omit this subsection only when no viable
alternative materially shaped the selected direction.
-->

| Alternative | Why it was not selected | Reconsideration condition |
| --- | --- | --- |
| <Alternative direction> | <Load-bearing reason> | <Evidence or condition> |

## Responsibility And Decision Boundaries

<!--
Use this section when responsibility is divided across people, agents, tools,
modules, schemas, or other independently evolving surfaces. State what each
participant receives and produces, the judgment or enforcement it owns, and
what it must not decide or perform.
-->

| Participant or surface | Receives | Produces | Owns | Does not decide or perform |
| --- | --- | --- | --- | --- |
| <Participant or surface> | <Exact inputs> | <Exact result or receipt> | <Judgment, enforcement, or write boundary> | <Explicit non-responsibility> |

## Exchange Protocol

<!--
Retain this section when correctness depends on a multi-party exchange. Show
the smallest sequence that makes authority, tool calls, receipts, durable
writes, and the next decision inspectable. The diagram may summarize owning
artifacts but must not introduce behavior absent from them.
-->

<Concise explanation of how runtime instructions cause people, agents, tools,
and durable artifacts to interact.>

```mermaid
sequenceDiagram
    autonumber
    actor H as <Human role>
    participant A as <Executing agent role>
    participant T as <Tool or deterministic surface>
    participant D as <Durable artifact or external system>

    H->>A: <Supplied authority or input>
    A->>T: <Exact operation and task-local input>
    T->>D: <Read or durable effect>
    D-->>T: <Exact data or result>
    T-->>A: <Receipt or diagnostic>
    A->>H: <Decision surface or handoff>
```

## Operation Contracts

<!--
Retain this section when an executor invokes tools, APIs, scripts, or focused
modules whose interaction with agent judgment is load-bearing. Use the
operation's stable public surface rather than implementation internals. Record
only the input classes and receipt fields that move authority or control the
next cross-surface decision, and link the public runtime contract for their
complete shape.
-->

| Operation | Instruction trigger and owner | Agent-supplied input | Deterministic result | Durable effect | Receipt and next decision | Does not decide |
| --- | --- | --- | --- | --- | --- | --- |
| `<operation>` | <When it is called and the runtime instruction that owns that choice> | <Exact values or task-local payload> | <Checks or constructed result> | <Write, mutation, or `None`> | <Returned fields and how they control the next step> | <Judgment or authority intentionally left outside the tool> |

## Routes And State Transitions

<!--
Retain a route table when entry authority or controlled outcomes vary by mode.
Retain a state diagram when state identity, ordering, re-entry, interruption,
or invalidation is load-bearing. Use only the representation needed by the
reviewer; do not repeat the same information in both forms or restate complete
transition guards owned by runtime instructions, schemas, or implementation.
-->

| Route | Entry authority | Operations or exchange | Durable result | Next decision or terminal outcome |
| --- | --- | --- | --- | --- |
| <Route name> | <Exact supplied or derived authority> | <Load-bearing operation sequence> | <Result and owner> | <Next route, gate, or outcome> |

```mermaid
stateDiagram-v2
    [*] --> <InitialState>: <Entry condition>
    <InitialState> --> <NextState>: <Exact transition>
    <NextState> --> [*]: <Terminal condition>
```

## Durable And Task-Local Boundaries

<!--
Retain this section when the workflow uses durable state, audit records,
external decisions, or task-local intermediates whose ownership or lifetime is
not obvious. State identity, selection, invalidation, and consumer rules only
where they are part of the cross-surface design.
-->

| Lifetime or owner | Information or record | Identity and selection rule | Invalidation or replacement | Consumer |
| --- | --- | --- | --- | --- |
| <Task-local, run, case, package, human, or external owner> | <Information carried> | <How the exact item is selected> | <What makes it stale or superseded> | <Who uses it and why> |

## Validation And Test Design

<!--
Retain this section when deterministic implementation or tests are part of the
workflow package. Explain how coverage follows responsibility boundaries and
what each layer establishes without turning passing tests into semantic or
human acceptance.
-->

| Layer or suite | Establishes | Does not establish |
| --- | --- | --- |
| <Validator, test module, fixture, or review layer> | <Owned behavior or invariant> | <Judgment, truth, or acceptance outside this layer> |

<Concise explanation of how the validation layers jointly cover the
cross-surface design and which residual behavior still requires semantic or
human review.>
