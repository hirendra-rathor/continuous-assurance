---
name: design-proposal
description: Draft a proposal linking domain, architecture and implementation. Use when a developer asks to plan a software or workflow change or revise a design proposal. The assistant diagrams the change across six design perspectives, showing how the parts work together and what test would distinguish the proposed behavior from today’s. Excludes implementation-only requests and reviews of existing pull requests.
---

# Design Proposal

Prepare a proposal the developer can assess and revise before implementation.
Start from their request, a supplied issue, or the current discussion. A direct
request for implementation alone does not require a proposal.

Investigate the repository read-only. Present and revise the proposal in the
current chat. Write a separate proposal document when the developer requests one.

## Establish the change

1. **Requested outcome and scope.** Establish the requested outcome, scope,
   constraints, and acceptance criteria from the supplied request and discussion.
   When an issue supplies the work contract, read it in full.

2. **Evidence from the affected repositories.** For each affected repository,
   read applicable instructions, governing design and contracts, and implementation.
   Follow the [source evidence guide](references/using-source-evidence.md).
   When a registered Design Graph is available, use the relevant facets
   and their relationships across the six perspectives to frame the comparison.

   [Trace one relevant case](references/using-source-evidence.md#follow-a-representative-case)
   through its callers, decisions, state, and tests in the source. Identify the
   revision or local changes when the comparison depends on them.

3. **Comparison baseline.** Establish the existing implementation or operating
   arrangement used as the comparison baseline. Distinguish observed behavior,
   governing requirements, and proposed behavior. An approved requirement or
   delivered supporting tool does not establish that affected components or
   workflows already behave as proposed.

4. **Unresolved decisions.** Preserve relevant uncertainties and unresolved
   decisions, including previous behavior that cannot be established. Ask for
   missing information when it changes a material decision; otherwise state the
   assumption needed to make the proposal reviewable.

5. **System boundary and affected facets.** Read the
   [system language guide](references/software-system-language.md) to establish the
   system boundary and its consumers, including when the system is a library or
   framework. Use [Proposal decisions and checks](references/proposal-decisions-and-checks.md)
   to establish the required domain intentions and select the other affected facets from the six
   perspectives. Investigate deeper behavior when the change or a governing
   requirement makes it material to the proposal.

## Present the proposal

Use the shared guides for subject names, relationships, implementation context, and
evidence. Organize the technical explanation by the affected facets. If an open
choice needs its own heading, nest it under the affected facet's heading, such as
`### Migration options` under `## Subsystem Interfaces`.

1. **Opening sentence and overview.** Begin every proposal with one sentence
   stating who needs the requested outcome and why. Follow it immediately with a
   rendered overview in six side-by-side perspective columns, read from left to
   right. Include at least one box for each of the
   [four required Domain facets](references/diagrams.md#expanded-summary).
   Name the principal participants and show which capability
   serves each intention and who provides it. Connect each domain rule to the intention it
   protects or the capability it constrains. Trace the change through its
   implementation to a check that distinguishes the proposed outcome from today's
   behavior. Even when one component changes, show the surrounding callers and
   guarantees that explain its scope. Mark unchanged subjects as `context`.

2. **Collaboration diagrams.** Introduce the technical explanation with one or
   more rendered diagrams showing how the affected parts collaborate. Follow the
   developer's case through the participants that actually do the work. For a small
   change, one call from its caller through the responsible component to the result
   can suffice. When the developer specifies an expected value, carry it through to
   the check.

3. **Facet names and explanations.** Use the system language guide's facet names in
   headings, table columns, or bold prose to identify the affected subjects. Use
   **State Management** for the state account. Introduce each new concept where the
   reader first needs it. Keep rationale and constraints with the facet they
   affect, and explain material failure consequences and uncertainties. Retain
   **Intentions** even when they are unchanged.

4. **Existing and proposed behavior.** Lead each facet paragraph with the concrete
   subject. For every materially changed subject, explicitly compare its existing
   behavior or responsibility with the proposed one and explain the consequence.
   Include the previous behavior needed to understand the difference; a description
   of the proposed result alone is insufficient. For a new subject, state what is
   missing today and identify the proposed addition. Do not invent previous
   behavior to complete a comparison. Distinguish proposed interfaces and entry
   points from existing ones. Explain mechanism, failure, and recovery details when
   they affect the proposed behavior or an approval decision.

   1. For a breaking change, present the migration decision in the paragraph or
      table for the affected facet. For example, compare immediate enforcement
      with a deprecation period alongside the interface that changes. Explain
      when existing callers first encounter the failure under each option and
      put the choice to the developer.

   2. When the requirements leave two reasonable rules open and the same input
      would produce different results, show that input and both caller-visible
      outcomes where the rule is explained. Recommend a rule and explain its
      tradeoff in that same paragraph or table.

Let the diagrams carry the relationships. A single-component proposal may need only
a few paragraphs around the figures. For a substantive proposal, aim for 800–1,100
words of prose or fewer, including table text, with space for material comparisons
and uncertainties.

The [diagram guide](references/diagrams.md) explains how to draw the overview and
the collaboration diagrams and where a sequence, instance diagram, or decision
table can clarify the case. For both views, follow the proposal guidance on
[choosing context, comparing subjects, and marking changes](references/proposal-decisions-and-checks.md#select-useful-surrounding-context).
Keep diagram sources and rendered images with the response, outside the repository
unless the developer requests another location. Use the diagram guide's
[delivery instructions](references/diagrams.md#examples-and-rendering) for inline
images and text terminals.

## Revise and conclude

1. **Approval or revision in this chat.** Ask the developer to approve the proposal
   or request revisions. In that closing question, refer back to the consequential
   open choices already compared in their facets and ask the developer to decide.
   Finish the proposal turn awaiting that decision. Keep revisions and their
   approval in this chat so the accepted scope remains identifiable.

2. **Revisions and dependent corrections.** When feedback changes a premise,
   subject, or decision, update the affected passages, diagrams, and verification
   connections together against the same comparison baseline. When the developer
   asks for selected sections, return those sections and any dependent corrections,
   including a fresh rendering of each affected diagram. Refer back to the parts of
   the proposal that still apply.

3. **Approval and implementation.** Approval accepts the presented design and
   scope. If the developer asked only for a proposal, acknowledge approval and end
   the turn. Begin implementation when the developer requests it, including when
   they previously asked you to implement the change once they approved the
   proposal. Bring any material departure from the approved design back for review
   before implementing it.
