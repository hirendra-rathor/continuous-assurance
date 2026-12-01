# Readable Technical Prose

Apply these rules to prose in persisted artifacts and to every Human-facing
assistant message, including questions, explanations, reviews, progress
updates, and handoff summaries. Write so a technically capable reader can
understand each statement on the first pass. Give each action a subject that
can perform it. When describing a call, name the caller and the operation
to the extent the evidence identifies each. For a responsibility, describe
the work and name its holder when known. If an unresolved identity affects
what the reader can conclude, state that limit.

When several modifiers encode actions, conditions, timing, or relationships,
turn them into clauses or separate sentences. Describe a sequence in the order
its actions occur. For example, “The compiler records the bytes when it first
reads each source. Before it publishes the result, it reads each source again
and stops if any source changed.”

Describe an artifact's purpose and scope in terms of the subject matter and
work it supports. Do not inventory neighboring documents and summarize what
each owns; those summaries duplicate navigation and create maintenance
coupling when document responsibilities change. Keep document inventories and
ownership maps in navigation or routing entry points. Retain targeted
references when they supply evidence, identify a required input, or direct
the reader to a contract or operation needed for their work.

Keep compact terms that are established in the active context and remain
immediately clear, such as “schema-validated YAML.” The rule is not to remove
technical terms or all compound modifiers. Expand an unfamiliar internal term
at first use, and replace compressed implementation shorthand with what the
component does or what the consumer can observe. For example, replace
“symbolically resolved, repository-contained paths” with “The compiler resolves
symlinks in each path and rejects paths outside the repository.”

Do not use adjectives such as “exact” or “precise” merely to claim completeness
or correctness. Name the enforced property, boundary, or comparison. In a
list, keep each bullet centered on one result or one closely related sequence;
do not join independent behaviors only to make the passage shorter. Before
persisting an artifact or sending a message, rewrite any phrase that the reader
would have to expand into a sentence to recover its meaning.

## Organizing Markdown Instructions

1. **When to number items.** Use numbered items under a heading when they help
   readers follow a sequence or refer to distinct rules and decisions. Leave
   a single point in prose, even when it takes several sentences. Retain
   lookup tables and any headings, columns, or list markers a template requires.

2. **What belongs in one item.** Group the instructions for one decision or
   step with their conditions, exceptions, and any rationale or example needed
   to apply them. Use a short bold lead when it helps readers find the item.
   Choose wording that covers the full rule without implying a new obligation.

3. **List scope and step references.** Put a shared prerequisite before the
   list it governs. Keep a rule that applies to the whole section outside
   individual items. Nest steps only when they belong to the parent step. If
   “step 3” could refer to two items, name the procedure or step.

When changing only the presentation, retain wording that already reads
clearly. Match each original instruction to the revised text, then check each
new item and lead for added or duplicated instructions. Check who acts,
whether an action is required, permitted, or prohibited, and any order that
affects the outcome. Check list nesting in the Markdown source and its
rendered form. Keep the same references and verify their destinations,
including heading anchors.
