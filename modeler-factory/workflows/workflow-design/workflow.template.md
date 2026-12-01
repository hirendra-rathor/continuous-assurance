<!--
Use this template through `main.md` in this directory.
Replace angle-bracket placeholders, remove template-only comments, and omit
conditional material that does not apply.

This template owns the common shape of workflow instructions and the
section-local guidance below. The instantiated workflow owns its execution
sequence, applicable gate derivation, application of the adopted lifecycle
protocol, validation decisions, and handoff behavior. The adopted protocol
remains authoritative for lifecycle transitions and actor authority.

The common shape is a package contract, not a one-file requirement. A compact
workflow may keep the complete contract in one Markdown file. A context-efficient
package may put package-level context in main.md and focused procedures in
authoring.md, review.md, or other support files. In that case, keep package-level
metadata and common sections in one canonical owner, give each focused procedure
its own Procedure and applicable conditional material, make main.md route to
those files, and do not repeat shared instructions merely to make each file
self-contained.

When a repository-native workflow uses a package directory, `main.md` SHOULD be
the entry point. Use `authoring.md` and `review.md` when those names match
focused procedures; use a stable responsibility or target name for another
focused procedure. A more-specific existing naming contract remains
authoritative.

A workflow-local governed-result template SHOULD use
`<result-stem>.template.<extension>`. For a review result, the result stem
SHOULD end in `-review`, as in
`<review-target-stem>-review.template.<extension>`. The instantiated result
omits `.template`; its exact name and location remain owned by the target
workflow's storage and naming contract. Do not create a durable handoff merely
to satisfy a filename pattern. Keep it in the active task unless the persistence
rules and a named consumer require a durable record.

Keep a workflow-specific result or input template in the package of the
workflow that owns it. A shared foundation may own a template only when
multiple independently owned workflows deliberately reuse both its result
shape and its section-local guidance.

A workflow-definition member with an independently managed identity adopts the
lifecycle protocol and records its statuses separately; another independently
managed artifact follows its own governing contract. Otherwise, the files form
one reviewed workflow definition, and a material change to any member,
including a workflow-local output template, input template, or design
document, reopens review for the package under the adopted protocol.
-->

# <Workflow Name>

Lifecycle status: `<proposed | active | deprecated>`.

Review status: `<pending-review | accepted | rejected>`.

This workflow adopts
`guidance/foundations/governance/artifact-lifecycle-and-review.md`
as the contract for its own lifecycle and review metadata.

## Result And Consumer

<!--
Classify the workflow using
guidance/workflow-and-domain-artifact-dimensions.md. Name one bounded
result or decision and the consumer that uses it. For an artifact workflow,
include the domain-artifact level. For a review workflow, also name the exact
review target and review output; do not describe reviewing as an authoring
result. Omit Domain-artifact level when it is not applicable.

Keep a task-local review result in concise Markdown prose or tables when it
serves only the current human decision. Add fixed routing fields or a fully
structured finding representation only when a named downstream consumer must
validate, query, aggregate, or cross-reference them.

When authoring and review workflows form a pair, use one pair for one
independently reviewable authoring objective and the decision that determines
whether the result is acceptable for its next phase. Another file or semantic
unit does not by itself justify another workflow pair. When no separate review
workflow is required, name the bounded reason, human decision owner, and
alternative review or gate path.
-->

- Workflow responsibility: `<artifact | workflow-development>`.
- Execution mode: `<interactive | non-interactive>`.
- Delivery form: `<repository-native | agent-skill package | engine-native>`.
- Domain-artifact level: `<model-and-contract | instance>`.
- Result: <Exact artifact, revision, validation result, or decision produced>.
- Consumer: <Named consumer and the decision or next bounded action this result supports>.

<!-- ARTIFACT AUTHORING OR REVISION WORKFLOWS ONLY: retain these fields. -->

- Representation and output location: <Selected representation or in-run
  selection rule, plus the exact output path or storage contract>.
- State and audit updates: <Expected state, backlog, or run-log updates, or
  `None` when the workflow owns none>.

<!-- REVIEW WORKFLOWS ONLY: retain these fields and remove this comment. -->

- Review target: <Exact artifact or instruction boundary evaluated>.
- Review output: <Task-local result or exact durable artifact and its named consumer>.

## Operating Context

<!--
MANDATORY FOR EVERY WORKFLOW.

Orient the executor before Required Reading and Procedure. Name the role that
executes the workflow, the responsibility it owns, the operating situation in
which the workflow is used, why its result matters to the consumer, and the
high-level division between agent judgment, deterministic enforcement, and
human authority when that division is material. A simple workflow may satisfy
this contract in one short paragraph; complexity is not a reason to omit the
section.

This section carries accepted runtime background, not development history. Do
not require the executor to read an upstream design document, RFC,
implementation plan, issue discussion, shape decision, or conversation merely
because it informed the workflow. Extract the accepted execution-relevant
context here or in the applicable procedure, while continuing to reference a
canonical runtime contract whose exact rules remain independently
authoritative.

Do not use generic roleplay or repeat the Result And Consumer fields as prose.
Give the executor enough causal context to understand why the first procedure
step follows, what it is trying to accomplish, and where its authority ends.
Detailed routes, fields, commands, and stop conditions remain in their owning
runtime sections and templates.
-->

<The executing role, its responsibility, the situation it operates in, why the
result matters, and the high-level judgment, enforcement, and authority
boundaries needed to begin the procedure without development-only background.>

## Required Reading And Input

<!--
List selected shared foundations before project- or artifact-specific
contracts. Name exact paths and bounded lookups. Select modeling and
representation foundations by the decisions the target owns, not by whether it
reads or writes a file or by the file's shape. Populating, validating, reading,
or reviewing a schema-governed instance does not by itself select
`modeling-and-representation`, `representation-quality`, or a profile. When the
target owns the quality of a representation surface or contract and its
representation is known at design time, name
`guidance/foundations/modeling/representation-quality.md` and every
exact selected profile path. When the target chooses a representation during
execution, encode the selector owned by `representation-quality` rather than
loading every profile. Selection remains appropriate when a runtime authority
explicitly delegates a semantic or representation decision that its specific
contracts leave open. Do not require repository discovery when a deterministic
input is already known.

List only material that participates in runtime authority, input
interpretation, execution, validation, or handoff. An upstream document used to
design or implement the workflow is not runtime required reading merely because
accepted decisions originated there; extract its execution-relevant background
into Operating Context or the applicable procedure. Do not list a package-local
`design.md` as runtime required reading.

For an interactive run, required values may arrive in the human task. Require
a workflow-local `input.template.yaml` only when structured input is necessary
for the execution mode or a named consumer. Link that file
instead of duplicating its field contract here. Its leading YAML comments MUST
give the invoker brief commands: when to use the template, which placeholders
to replace, which optional entries to omit, and how to supply the instantiated
file to this workflow. The YAML template owns supplied field names and shapes,
required and mode-conditional presence, field-local meaning, and omission
rules; the Markdown workflow owns when the contract applies, who supplies it,
how it is validated, and how values control scope and sequence. Template
comments are instructions, not input data. An instantiated structured input
SHOULD use the input-template name without `.template` unless the target
workflow's naming or storage contract requires another stable name.

An invocation template MUST NOT request or carry lifecycle status, review
status, review gate, or reviewer recommendation. When prior state or review
matters, accept the exact artifact or review-result path and read those values
from their canonical owner.

For every invocation input, whether conversational or structured:

- request only task-variable values that the workflow cannot derive from the
  supplied target and repository contracts;
- derive repository-fixed paths, names, conventions, and defaults;
- require dependency locators and already-made human decisions only in the
  modes that consume them, and define their omission rules;
- do not make the caller pre-author semantic scope, conclusions, or other
  content that the workflow owns;
- supply the exact handoff, prior-review, or external-artifact path rather than
  copying its contents or metadata available from that artifact; and
- include a role or explanatory field only when it changes routing or
  consumption and cannot be recovered by reading the referenced artifact.

Before substantive execution, make the effective supplied and material derived
inputs visible to the caller so scope and assumptions can be corrected. This
briefing does not require a reply when the request, defaults or delegated
judgment already authorize the work. A delegated invocation carries that
authorization; its derived values and ordinary handoffs do not create new
Human gates. Require a decision only for an unresolved material choice or an
explicit Human gate in the governing contract, and name the decision and owner.
A non-interactive run uses its supplied authorization and defaults, returning
missing decisions through its declared blocked outcome rather than requiring
a separate approval path for every derived input.

Persist invocation inputs, handoffs, or review results only when the workflow
requires run reconstruction or a named later consumer needs the record. A
task-local human gate does not by itself require durable run records. When
persistence is required, define one storage and naming contract that preserves
the distinct input, handoff, and review-result roles without placing workflow
state inside authored domain knowledge.
-->

### Shared Foundations

- `<repository-relative foundation path>` — <Why this foundation governs the run>.

### Workflow-Specific Contracts

- `<repository-relative workflow, schema, vocabulary, template, or protocol
  path>` — <How the run uses it>.

### Invocation Input

Input source: <The active human task or an exact workflow-local YAML input-template path>.

Required supplied values:

- <Value that cannot be derived and why it must be fixed before execution>.

Derived values established before execution:

- <Repository-derived value whose selection can materially affect the run>.

## Ownership And Boundaries

<!--
State positive read and write boundaries and the result's non-goals. Name the
canonical owner of any shared rule rather than copying it.

When the workflow uses an output template, the output template owns the
governed result's shape, section order, and section-local authoring or review
guidance.
The workflow owns discovery, sequencing, read and write boundaries, validation,
gates, lifecycle handling, and handoff. Link the output template and state only
the execution behavior needed to use it.

For a review workflow, Output-shape owner means the review result, not the
artifact under review. Name its optional template or existing contract, or name
the compact task-local output skeleton when no separate template is justified.

For a multi-file workflow package, name which file owns the package-level
contract and which files own focused procedures. Split files to reduce context
load or separate responsibilities, not to duplicate the same rules.

When the accepted package includes `design.md`, identify it as a non-runtime
review and maintenance aid governed by `design.template.md`. Do not place it in
the runtime read boundary or use it to compensate for missing executable
guidance.
-->

- Read boundary: <Exact artifacts or bounded evidence the workflow may inspect>.
- Write boundary: <Exact artifacts or semantic regions the workflow may create or revise>.
- Output-shape owner: <Exact template or contract path, or a concise output
  skeleton when no template is justified>.
- Instruction ownership: <One-file workflow, or package files and the responsibility owned by each>.
- Non-goals: <Adjacent results, decisions, or repairs this workflow does not own>.

## Procedure

<!--
Write the smallest complete workflow-specific procedure. Order only actions
whose order affects correctness, reviewability, or a human gate. Reference
section-local output-template instructions instead of paraphrasing them.
Identify every point at which execution stops for missing input, a non-owned
dependency, or a named human decision. This template does not supply the
procedure.

When one semantic owner uses this workflow to create an artifact, revise it,
and apply independent review feedback, define only the applicable modes:
`create` establishes identity, `revise` can add, update, or remove owned
content, and `review-feedback` consumes one exact review and accounts for each
finding without treating reviewer rationale as authority. Preserve stable
identity when the semantic identity has not changed.

When the procedure uses intermediate analysis or controls, keep them task-local
unless the accepted output contract defines one as a governed result. Persist
only content that the accepted output contract names as required for its
consumer; do not copy coverage notes, candidate mappings, discarded
alternatives, or the procedure transcript into the governed artifact.
-->

<Workflow-owned ordered procedure, including applicable checkpoints and stop conditions.>

<!--
AUTHORING OR REVISION WORKFLOWS ONLY: retain this subsection when deterministic
validation cannot fully cover the authored result; otherwise remove it and this
comment.
-->

### Bounded Author Self-Review

<!--
After deterministic validation, use the smallest set of judgment-heavy
completion questions needed to catch an incomplete, incoherent, or
boundary-violating result before handoff. When a separate review workflow
exists, choose a narrower subset of its concerns that can be answered from the
authoring workflow's existing inputs and complete result. Do not copy its
evidence procedure, finding shape, gate, or recommendation. Permit only
in-boundary repair, rerun affected validation after a correction, and do not
treat this check as independent review or a lifecycle or review decision.
-->

- **<Completion concern>:** <Narrow question checked against the complete
  result and governing inputs>.

<!-- REVIEW WORKFLOWS ONLY: retain this subsection and remove this comment. -->

### Review Perspectives

<!--
Name the smallest set of distinct judgment-heavy perspectives required by the
review target and its consumer. For each perspective, state the question the
reviewer decides and the evidence boundary it may use. Reference governing
quality guidance rather than reproducing it. Exact defects belong in the
review output, not in the perspective definitions.

Re-evaluate any overlapping author completion concern independently; the
author's reported result is handoff context, not proof.

Give every actionable finding a stable identity in the review output so repair
and re-review can account for it without relying on row order or prose
position.

Bind the review to the exact current target paths and relevant context. A
review-only workflow MUST NOT modify that target; it expresses repair through a
finding or handoff to an authorized owner. Record an observation outside the
supplied review contract as non-gating unless it makes the gate basis unsound;
when the basis is unsound, withhold acceptance and return the exact dependency
or human decision rather than expanding scope silently.
-->

- **<Perspective>:** <Decision question and permitted evidence boundary>.

## Lifecycle And Review

<!--
State which generated or governed artifacts, if any, separately adopt the
Artifact Lifecycle and Review Protocol. Reference the protocol rather than
copying its transitions or actor-authority table. Name the review path and the
exact human decision still required. A workflow's self-check is not human
acceptance.

For a task-local review result, state that the decision is non-durable and
applies only to the current target contents. When another named consumer needs
a persistent gate and `artifact-lifecycle-and-review` does not already own the
binding, define the gate-record owner, storage and selection rule, exact target
and relevant-context binding, invalidation behavior after a material change,
and complete dependency-set binding for an aggregate gate. For re-review, use
the immediately preceding review and current author handoff when available,
but judge every finding against the current target.
-->

- Protocol application: <This workflow definition only, or exact additional
  governed artifacts that explicitly adopt the protocol>.
- Review path: <Separate review workflow, named human review, or another bounded gate path>.
- Human decision: <Exact acceptance, promotion, rejection, or continuation
  decision reserved for the human>.

<!--
REVIEW WORKFLOWS ONLY: retain the following fields and paragraph; remove them
for other workflows, then remove this comment.
-->

- Review-result location: <Active task or exact durable review-record path>.
- Gate derivation owner: <The exact workflow section or referenced contract that derives the gate>.
- Recommendation basis: <How the governing review contract selects a
  recommendation and, when the reviewed target adopts the lifecycle protocol,
  enforces its valid gate-and-recommendation combinations>.

When the reviewed target adopts the lifecycle protocol, the review workflow
records its gate and recommendation without changing the target's lifecycle or
review status.

## Validation And Handoff

<!--
Name the narrowest deterministic validators that cover the result, followed by
the workflow-specific semantic completion check. State when validation runs
again after a change and how failures affect partial work. Do not duplicate a
validator's internal responsibilities.

Define a handoff that lets the named consumer act: identify the result and
changed paths, validation evidence, unresolved dependencies or risks, run
outcome, and exact human decision requested. A review workflow must report
repairs through its authorized route rather than modify a review-only target.
This template does not choose validators, outcomes, or handoff behavior.

Distinguish at least unmet required input, a non-owned dependency, a
load-bearing human decision, execution or capability failure, and deterministic
validation failure when those outcomes fit the workflow's responsibility. For
each unsuccessful outcome, state the disposition of partial changes. Preserve
diagnostic working-tree changes unless an explicit atomicity, safety, or
confidentiality contract requires cleanup, and never present incomplete work as
successful or ready for review.
-->

Deterministic validation:

- `<command or bounded check>` — <Covered artifacts and required result>.

Semantic completion: <Outcome of the bounded author self-review when
applicable, or another workflow-specific fitness check, evaluated after
deterministic validation>.

Failure disposition: <Run outcome and treatment of partial work for each applicable failure class>.

Handoff: <Exact paths, results, unresolved needs, residual risks, and human
decision returned to the consumer>.
