# Architecture Semantic Model

## Purpose and Scope

Architecture retains the system boundary, logical participants, their
responsibilities and source correspondence, and execution units with observed
placement. Short responsibility and realization accounts orient the reader;
source correspondence need not enumerate helpers, and execution units need no
runtime identity mechanics. It consumes domain meanings without redefining them.
It does not require architectural decision history, complete authority
allocation, lifecycle reconstruction, failure domains, or an authored
communication inventory.

Each Facet identifies one subject and contains exactly one of every Aspect kind
declared for it. Required Aspects explain source-supported knowledge; unfinished
subjects remain explicit in construction records. An empty heading or missing
edge is not a disposition. Apply the [discovery
basis](../discovery-and-review.md) to bound investigation and qualify retained
claims.

## Competency Questions

| Question | Concepts and relationships used to answer it |
| --- | --- |
| What is inside this system boundary, and what surrounds it? | System context: system boundary and context. |
| Which logical participant performs the responsibility, and where can its realization be investigated? | Architectural participants: role, scope, and implementation mapping. |
| Where does an execution unit run, and which participant responsibilities does it host? | Runtime units: execution context. |

## Facet Kinds

| Facet kind | Section | Modeling concern | Facet boundary |
| --- | --- | --- | --- |
| `architecture:system-context` | System context | What is inside this system boundary, and what surrounds it? | One system boundary in one relevant setting. Split settings only when they change the interpretation of the boundary. |
| `architecture:architectural-participants` | Architectural participants | Which logical participant performs the responsibility, and where can its realization be investigated? | One logical participant with a coherent responsibility boundary. Shared processes or similarly named directories do not determine identity. |
| `architecture:runtime-units` | Runtime units | Where does an execution unit run, and which participant responsibilities does it host? | One execution unit or repeatable unit family with a common placement meaning. Different logical participants may share it. |

## System context

| Aspect kind | Meaning | Multiplicity |
| --- | --- | --- |
| `architecture:system-context:system-boundary-and-context` | The selected system boundary and its surroundings distinguish internal responsibilities from external participants and environments. | Exactly one per subject Facet. |

## Architectural participants

| Aspect kind | Meaning | Multiplicity |
| --- | --- | --- |
| `architecture:architectural-participants:role-and-scope` | The participant’s responsibility, boundary and source correspondence explain its contribution. The classifications field records the applicable values of architecture:participant-classification for its supported settings. | Exactly one per subject Facet. |

## Runtime units

| Aspect kind | Meaning | Multiplicity |
| --- | --- | --- |
| `architecture:runtime-units:execution-context` | The runtime kind identifies the process, thread or concurrent task that runs the work. The account explains who supplies it and which participant responsibilities execute there. | Exactly one per subject Facet. |

## Value Definitions

### architecture:participant-classification

Classify the responsibility relative to the system boundary in each supported
setting. The scope account and the claim connecting the participant to its
system context identify the setting and interaction supporting each value.

| Value | Meaning |
| --- | --- |
| `"internal"` | The modeled system implements the participant's responsibility. |
| `"external dependency"` | The system relies on work or an execution environment supplied outside its boundary. A host can call into the system to provide that environment. A callback made while fulfilling requested work belongs to the same collaboration. |
| `"external consumer"` | An outside participant chooses an outcome for its own purpose and uses the system to obtain it. |

### architecture:runtime-kind

Choose the process, thread or independently scheduled task that runs the work. A direct call shares its caller’s unit. For a worker process deployed
in a container, choose `process`. Describe the container and host in
`execution-environment` when the deployment evidence identifies them.

| Value | Meaning |
| --- | --- |
| `"process"` | An operating-system process or process family that runs the identified work. |
| `"thread"` | An operating-system thread that runs the identified work within a process. |
| `"concurrent task"` | A language runtime or task executor dispatches this work independently of the caller, as with a goroutine or an event-loop task. The task can become runnable as soon as it is launched. |

## Relationships

| Predicate | Label | Source kind | Target kind | Meaning | Outgoing count | Scope | Cycles |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `architecture:serves-pursuit` | supports | `architecture:system-context:system-boundary-and-context` | `domain:purpose-and-scope:purpose-and-context` | The system supports the named Domain purpose within the scope described in the claim. | Zero or more independently supported claims. | cross-perspective | forbidden |
| `architecture:allocates-capability` | is responsible for | `architecture:architectural-participants:role-and-scope` | `domain:required-capabilities:capability-description` | The architectural participant is responsible for the stated part of the required capability. A claim about implementation needs its own evidence. | Zero or more independently supported claims. | cross-perspective | forbidden |
| `architecture:corresponds-to-domain-participant` | corresponds to | `architecture:architectural-participants:role-and-scope` | `domain:domain-participants:role-and-contribution` | The architectural participant realizes the specified contribution of the domain role; the identities and meanings remain distinct. | Zero or more independently supported claims. | cross-perspective | forbidden |
| `architecture:part-of-participant` | is part of | `architecture:architectural-participants:role-and-scope` | `architecture:architectural-participants:role-and-scope` | The source participant belongs directly within the target logical responsibility boundary; shared placement alone is insufficient. | Zero or more independently supported claims. | same-perspective | forbidden |
| `architecture:hosts-participant` | hosts | `architecture:runtime-units:execution-context` | `architecture:architectural-participants:role-and-scope` | The runtime unit hosts the named portion of the participant's execution responsibilities; context identifies excluded or unestablished portions. | Zero or more independently supported claims. | same-perspective | forbidden |
| `architecture:nested-in-runtime` | is nested in | `architecture:runtime-units:execution-context` | `architecture:runtime-units:execution-context` | The source unit executes directly within the target unit in the stated arrangement, without implying supervision or a shared failure domain. | Zero or more independently supported claims. | same-perspective | forbidden |
| `architecture:participates-in-context` | participates in | `architecture:architectural-participants:role-and-scope` | `architecture:system-context:system-boundary-and-context` | The participant operates in the identified system setting; context states its internal or external role relative to that boundary without asserting containment or runtime placement. | Zero or more independently supported claims. | same-perspective | forbidden |
| `architecture:occurs-in-context` | occurs in | `architecture:runtime-units:execution-context` | `architecture:system-context:system-boundary-and-context` | The execution unit occurs in the identified system setting under the stated launch or placement conditions; this is distinct from runtime nesting and participant hosting. | Zero or more independently supported claims. | same-perspective | forbidden |

All predicates use the [package relationship
rules](../discovery-and-review.md#relationships): one directed claim, nonempty
context, evidence bound to the recorded source basis, and examined endpoints.
Zero outgoing claims are structurally permitted; the shared relationship rules
still require examination of applicable connections and explicit incomplete
coverage for unresolved correspondence. Predicate cycles are forbidden. Reverse
navigation uses an existing claim; no duplicate inverse or composed claim is authored.

When an endpoint meaning, its applicability, or supporting source changes,
reconsider each affected claim and its consumers; retain, narrow, revise, or
withdraw the claim on that basis.

| Content reference | Source | Target | Meaning and constraint |
| --- | --- | --- | --- |
| `references` | Every local Aspect. | An Aspect in this area or a declared upstream area. | Consume its meaning without copying it or asserting an undeclared predicate. |

### Predicate Examples and Maintenance

These hypothetical contrasts illustrate the declared meanings. Establish their
premises from the source of the system being modeled before authoring a claim.

| Example | Valid | Invalid | Guidance |
| --- | --- | --- | --- |
| `architecture:serves-pursuit` | A reporting system prepares periodic account summaries. Its responsibility ends when the summaries are ready for distribution. | Connect a build tool to the reporting purpose solely because both share a repository. | Reconsider this claim when system membership or the Domain purpose changes. |
| `architecture:allocates-capability` | A report assembly participant is responsible for combining the selected records into the summary portion of the reporting capability. | Assign complete report distribution to the assembler from evidence that it returns a document. | Reconsider this claim when the responsibility or the capability outcome changes. |
| `architecture:corresponds-to-domain-participant` | An external approval client corresponds to the Reviewer role when its inspected interactions establish the role's approval contribution. | Make the document assembler correspond to Reviewer solely because both handle the same report. | Reconsider this claim when the participant responsibility or domain contribution changes. |
| `architecture:part-of-participant` | A separately modeled formatting participant belongs within report assembly when the declared responsibility boundary includes its layout work. | Infer logical membership because two classes happen to run in the same process. | Reconsider this claim when the responsibility boundary or composition changes. |
| `architecture:hosts-participant` | An inspected batch launcher places record collection and report assembly in one worker process; context identifies those hosted portions. | Infer that the worker also hosts an external approval client from the existence of approval messages. | Reconsider this claim when launch or embedding source changes the hosted responsibility. |
| `architecture:nested-in-runtime` | A launcher creates a render thread family within an identified worker process; the claim retains that execution arrangement. | Nest the logical report assembly participant inside a process using this runtime-to-runtime predicate. | Reconsider this claim when worker creation or runtime placement changes. |
| `architecture:participates-in-context` | A reporting service operates internally in the batch-reporting context, while its external approval client participates from outside that boundary. | Infer internal membership from participation, or assume a participant belongs to every context because those contexts share an executable. | Reconsider this claim when the setting, boundary, or participant role changes. |
| `architecture:occurs-in-context` | The report worker is launched in the unattended batch-reporting setting; the claim names the launch conditions supporting that placement. | Infer that an interactive preview thread runs in the batch setting, or replace evidence of placement with the fact that only one context was modeled. | Reconsider this claim when launch conditions or the selected setting changes. |

## Dependencies and Unresolved Knowledge

Domain owns the system's purpose and scope, domain participants, and required
capabilities consumed here. A change to a consumed meaning requires review of
its responsibility or correspondence claims. Compatible releases do not
establish unchanged claims. Interface endpoint bindings can later support a
derived communication view; Architecture does not consume or author a reverse
dependency on Subsystem Interfaces.

The manifest fixes the accepted upstream releases. Apply the shared source-basis
rules when judging examination and completion. Keep discovered
contradictions visible. A gap does not waive required structural integrity, and
an evidence link does not settle truth or authority.
