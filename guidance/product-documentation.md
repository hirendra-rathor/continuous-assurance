# Product Documentation

These rules govern documentation used to develop, review, and operate the
software in this repository. They apply to product specifications, component
requirements, engineering contracts, operating procedures, READMEs, and Mermaid
review diagrams. They do not prescribe the structure of modeled systems in an
Assurance Corpus, Semantic Area definitions, modeling workflows, or historical
reference material.

The rules are normative for new and materially revised product documentation.
Apply them to the affected concerns and their consumers; do not expand a bounded
change into a repository-wide rewrite. The obligation levels and rules for
authored and derived artifacts follow
[Repository Invariants](foundations/core/repository-invariants.md).

## Keep Documentation That Serves Continuing Work

Use usefulness as the admission criterion and minimality as the shaping
criterion. Retain content that establishes required behavior, guides future
implementation, preserves a consequential decision, enables reliable operation,
or supplies a stable visual reference for Human review.

Product Markdown MUST preserve the requirements, constraints, assumptions,
acceptance conditions, and decision rationale needed for that work. Include
rejected alternatives when their reasons still constrain a future decision.
Keep explanations needed to interpret an obligation beside that obligation.

Do not maintain a code walkthrough solely because a reviewer might need an
explanation. A coding assistant can generate that explanation from the code,
governing requirements, and diagrams when asked. Retain implementation details
in Markdown only when they impose a continuing requirement, preserve rationale
that code cannot establish, or enable a documented operation. Source locations
may locate an implementation or verification obligation without narrating it.

## Separate Three Kinds Of Decision

Organize product specifications through three stable perspectives:

| Perspective | Decisions it owns |
| --- | --- |
| Domain | Required outcomes and behavior, concepts, participant permissions, conditions, prohibitions, and acceptance criteria. |
| Architecture | Responsibilities assigned to architectural subsystems, system boundaries, required interactions, and architectural constraints and decisions. |
| Detailed design | Additional normative requirements for a particular component or interaction, including consequential state, interface, concurrency, failure, and recovery rules. |

These perspectives govern this repository's engineering documentation. They
MUST NOT change merely because the product adds or revises its own modeling
perspectives. Do not require separate State Management, Subsystem Interfaces,
Subsystem Design, or Verification sections. Place a verification obligation
with the requirement it evaluates or in a focused contract when it needs
independent maintenance.

Write domain requirements in the terms of product users and domain entities.
State what a user must be able to do or observe and the conditions that constrain
that outcome. Do not assign responsibilities to a runtime, adapter, or other
architectural subsystem in the domain specification. Architecture assigns those
responsibilities; detailed design specifies the additional component obligations
needed to fulfill them. Detailed design need not describe every mechanism in
the current code.

The specification dependencies MUST follow this order:

| Perspective | Permitted governing dependencies |
| --- | --- |
| Domain | Stands on its own without architecture or detailed design. |
| Architecture | May refer to domain requirements. |
| Detailed design | May refer to domain requirements, architecture, and collaborating detailed-design contracts. |

A higher-level specification MUST NOT rely on a lower-level document to define
its meaning or complete its obligations. Keep links whose sole purpose is to
locate a downstream implementation or specification in navigation entry points.
A justified exception to the dependency direction MUST identify the dependency,
why it is necessary, and its scope in the specification that needs it; an
existing code dependency or convenient file location is not sufficient reason.

Keep product-wide domain and architecture decisions together at the product
level, where their cross-cutting constraints can be reviewed consistently.
Component-local specifications normally contain detailed design. Central
placement does not require a single file: split a perspective when its decisions
need independent review or maintenance. A nested architecture specification is
appropriate for an independently developed product or a substantial subsystem
with delegated architectural decisions. Record that scope and delegation at the
product level, and constrain the nested specification by the governing product
decisions. Ordinary component internals do not warrant this exception.

Within a perspective, group requirements by the entity, behavior, or decision
they govern. Introduce the relevant context and relationships before the rules.
Use named rules or separate bullets for independently reviewable obligations,
decision tables for alternatives, and ordered procedures when sequence matters.
Retain connected prose for rationale and explanation; replacing a paragraph with
an unconnected list does not by itself make the concern understandable.

## Define Each Requirement Once

Each requirement or decision MUST have one authoritative location. A consuming
document references that location and states only the additional obligation it
owns. Do not repeat an upstream rule, incidental fact, command default, or
neighboring component description merely to make every document self-contained.
Use a short introduction when the reader needs context, without creating a
second definition of the referenced behavior.

When a version is selected by the installation, a manifest, or the model context, name that
source in prose. Use terms such as “installed software release” and “area release recorded by
the Perspective.” A reader must be able to tell which value governs an operation. Keep literal
versions in their authoritative declarations, in executable examples that require them, and in
examples that explain version arithmetic or compatibility.

Use descriptive headings as reference targets when they suffice. Short local
identifiers such as `C1` are acceptable when their meaning is available in the
same document. An identifier used across documents MUST be self-explanatory,
such as `snapshot-replacement-1`, and appear with a readable requirement title.
Keep identifiers stable through wording changes and never reuse one for a
different requirement.

Maintain forward references where a component must satisfy a governing
requirement. Discover reverse references and affected consumers during change
analysis rather than maintaining duplicate impact inventories. A changed rule
may still require changes to implementations, tests, procedures, and diagrams;
reduce repeated definitions without concealing those consequences.

Distinguish accepted requirements from proposed decisions and observed
implementation. Identify an unavailable capability or known divergence where it
changes the reader's action. When a delegated choice is settled, record the
decision at its owning level and remove any stale claim that it is unresolved.
Use navigation to locate that decision without reversing specification
dependencies. Code observations alone cannot revise an accepted requirement.

## Separate Navigation, Development Instructions, And Operation

Product and component READMEs MUST provide purpose, source layout, and selective
navigation. Keep operating procedures in separate documents so an assistant
orienting itself in the source need not load instructions for running a service.
Keep coding instructions and required-context routing in `AGENTS.md`. Detailed
development or validation procedures may live in a guide explicitly routed from
the applicable `AGENTS.md`; moving them out of a README MUST preserve that route.

Choose file boundaries by maintenance and use, not by a mandatory directory
template. A small component may keep its normative detailed design in `design.md`
and its operating procedures in `operations.md`. Use `design/` or `operations/`
when several documents benefit from separate ownership, review, or task-based
reading. An operating procedure explains how to perform a task; a detailed-design
requirement constrains the component that supports it. Keep those purposes
distinct even when both concern operation. Do not create empty files, directory
layers, or one file per operation merely for consistency.

## Write Operating Procedures For Humans And Agents

Keep each procedure with the service or capability whose maintainers own the
operation. A Human and an agent performing an operator task use the same
procedure; a coding assistant reads it when development affects that operation.
Put procedures spanning several services with the owner of the
overall operation. Provide a top-level entry point at `docs/README.md`, organized
by operator objective, so neither Humans nor agents must guess a service's
directory. An index entry contains the task, any necessary applicability note,
and a link; it MUST NOT copy the procedure or its behavioral rules.

Keep the choices a person makes and the results they need to interpret
in the user guide. When a skill handles a step automatically, explain its
effect where that helps a decision. Put command arguments, result fields
and retry rules used only by the skill or automation in the owning
operation reference. Link the skill directly to that reference.

Open an operating guide with the task it supports and the outcome a reader
can expect. Explain how the parts of the task relate before giving individual
instructions. Place examples after the operation they illustrate. Reserve
questions for actual interface labels, sample requests or other material
where the reader needs the wording.

Name the **Continuous Assurance Toolkit** in full where the product could
be confused with a plugin or the practice of continuous assurance. Preserve
the names of the standalone **Continuous Assurance** plugin and **Continuous
Assurance MCP**. Use *the toolkit* once the subject is clear.

Introduce a **system model** by its full name at each independent entry
point. Use *model* thereafter until another meaning, such as a language
model, could cause confusion. Distinguish the model from its Design Graph
and from the modeler that constructs it. Use *compact modeler* for the
software and *Perspective group* for the unit of construction. Keep command
names, flags, paths and field names literal.

Use connected prose for explanations and direct instructions for actions.
A short **bold lead** can help readers locate a step or choice. Keep its
conditions, rationale and expected outcome together. Avoid repeated
second-person phrasing when the subject is already clear. When introducing
related terms together, apply emphasis consistently to the terms that
readers need to distinguish, such as **system model** and **Design Graph**.

A procedure MUST establish its prerequisites, actions, expected observations,
and relevant failure and recovery paths. Identify the selected service or
configuration before issuing commands. Keep credential values and other local
state out of committed examples. Link to a governing requirement when its
rationale or constraint affects the operation; do not make the operator assemble
a procedure from implementation requirements.

## Preserve Useful Diagrams

Keep Mermaid diagrams that provide durable visual references for Human review.
Their repeated use is a continuing purpose even when an assistant could
reconstruct a similar picture. Preserve familiar names, layout, and level of
detail unless a represented change or a readability problem requires revision.

A diagram MUST identify its subject, scope, and necessary relationship meanings.
Make clear whether it depicts required design or current implementation. Identify
its governing specification or source basis in a source comment or existing
navigation entry. Supporting diagrams follow that basis; a diagram carrying
unique normative requirements needs an explicit declaration of that role.

A Mermaid file does not require an explanatory Markdown companion. Retain a
companion's requirements or continuing decision rationale at their appropriate
owner. Keep only the legend or navigation needed to interpret and locate the
diagram; generate a narration of the diagram when requested. Update affected
diagrams when their represented meaning changes, not for unrelated code edits.

## Use Complete, Concrete Language

Apply the shared [readable technical prose rules](readable-technical-prose.md)
to each retained passage. Minimality concerns how much knowledge is maintained,
not how few words express a necessary requirement. Assume a technically capable
reader who is new to the component. Name the actor, action, affected object,
conditions, and consequence whenever omitting one would require prior context.
For example, a domain requirement can say “If preparation of a replacement corpus
snapshot fails, the previous usable corpus snapshot remains available to the
user.” Do not shorten this to “A failed replacement preserves usable knowledge”
in a specification.

Use “assign responsibilities” rather than “allocate responsibilities.” Prefer
“the authoritative specification,” “permission to publish,” or “the Human
decides” when those phrases express the intended meaning of “authority.” Do not
mechanically replace a term when doing so changes its meaning. Introduce terms
before using shorthand, and keep ordinary adjectives that clarify their nouns.

## Review A Documentation Change

Before delivery, check that every retained passage has a continuing purpose,
each requirement has one authoritative definition, specification dependencies
follow the permitted direction, and affected references and diagrams still
agree. Check that domain language stays independent of architectural choices
and that READMEs route readers without embedding operating procedures. Verify
operating steps against the supported commands and
observable results. Preserve the rationale, qualifications, and rejection or
recovery conditions of requirements that move; a shorter document must not
silently weaken them. Review the resulting text without relying on the authoring
conversation, using the repository's required validation checkpoint.
