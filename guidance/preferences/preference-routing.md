# Engineering Preference Routing

This router selects human engineering preferences after governing foundations,
workflows, and artifact contracts establish the task's authority and validity
rules. Preferences are strong defaults for choices that remain open; they are
not another foundation and do not add authority or scope.

## Applicability

Select preferences when the task creates, materially revises, or semantically
reviews one or more of these software-engineering outputs:

- software architecture, an architectural decision, or a system RFC;
- software behavior, protocol, component, or implementation design;
- executable code, tests, qualification harnesses, or engineering tooling;
- runtime or deployment configuration and operational software contracts; or
- implementation-facing documentation, review guides, or diagrams.

Selection follows the output and decisions the task owns, regardless of whether
execution is interactive or non-interactive. For a mixed task, select
preferences only for the software-engineering portion.

Do not select engineering preferences merely because a workflow reads source
code, uses an implementation as evidence, or writes a repository artifact. In
particular, do not select them for:

- semantic models, world-knowledge schemas, taxonomies, or knowledge graphs;
- research, evidence, source-corpus, or model-conforming instance artifacts;
- execution or deterministic validation of an established workflow or artifact
  contract when no engineering artifact or decision changes; or
- workflow-instruction authoring that does not also own software architecture,
  executable tooling, or another software-engineering output listed above.

Consuming an engineering artifact does not inherit the preferences used to
create it. Semantically reviewing an engineering artifact does select the same
categories needed to judge the choices that artifact owns.

## Preference Force And Precedence

Apply a selected preference whenever the choice it governs arises. Depart when
a more-specific human instruction, `AGENTS.md`, workflow, contract, foundation,
or concrete task condition makes another choice better; make the departure and
its material consequence visible in the handoff or review result.

A preference never authorizes broader edits, destructive action, merge,
publication from `main`, unrelated external mutation, or bypass of a Human
gate. When a preference duplicates or conflicts with a canonical foundation or
more-specific owner, follow that owner and report the preference for narrowing
or removal. Do not load unselected preference categories for general context.

## Category Selection

Select the smallest union whose conditions match the active engineering and
collaboration decisions.

| Category | Path | Select when the task owns |
| --- | --- | --- |
| System Architecture | [`system-architecture-preferences.md`](system-architecture-preferences.md) | System boundaries, authority, ownership, identity across surfaces, component composition, configuration boundaries, or deployment evolution. |
| Design Method And Modeling | [`design-method-and-modeling-preferences.md`](design-method-and-modeling-preferences.md) | Unresolved software behavior, cross-system sequencing, design progression, current-versus-target design, or implementation decomposition. |
| Documentation And Review | [`documentation-and-review-preferences.md`](documentation-and-review-preferences.md) | A durable engineering explanation or review surface, or a material code change involving module responsibilities, cross-component flows, authority, state transitions, or failure and recovery. |
| Collaboration And Delivery | [`collaboration-and-delivery-preferences.md`](collaboration-and-delivery-preferences.md) | Work tracking, implementation or review work-item planning, or Human-assistant delivery coordination. |
| Operational Safety And Integrations | [`operational-safety-and-integrations-preferences.md`](operational-safety-and-integrations-preferences.md) | Automation rollout, external-system mutation, credentials and machine identities, retries, uncertain effects, recovery, preservation, or destructive cleanup. |
| Verification And Qualification | [`verification-and-qualification-preferences.md`](verification-and-qualification-preferences.md) | Executable code or tests, integration qualification, tunable behavior, failure simulation, or generated and visual engineering artifacts that require verification. |

## Common Combinations

These examples apply after the applicability check above. In every case, add
Collaboration And Delivery or Operational Safety And Integrations when their
conditions in Category Selection apply. Add other categories when the task owns
their decisions; a normal selection does not replace those conditions.

| Engineering work | Normal selection |
| --- | --- |
| Software architecture or system RFC | System Architecture; Design Method And Modeling; Documentation And Review. |
| New feature or material refactor | System Architecture; Design Method And Modeling; Documentation And Review; Verification And Qualification. |
| Narrow local bug fix | Verification And Qualification. |
| Implementation documentation or diagrams | Documentation And Review; Verification And Qualification. |
| External integration or runtime-control change | System Architecture; Operational Safety And Integrations; Verification And Qualification. |
| Test or qualification-harness change | Verification And Qualification. |
| Engineering review and remediation | Select the categories that govern the reviewed artifact. |

An explicit engineering workflow should name every category that always applies
in its required reading and use this router only for conditional additions. A
workflow that does not produce or semantically review software-engineering
outputs should not reference these preferences.
