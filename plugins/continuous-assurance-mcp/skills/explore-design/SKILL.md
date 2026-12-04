---
name: explore-design
description: Explore a system by tracing a behavior across its components. Use when a developer asks how a system works or what a change would affect. The assistant uses the relevant design perspectives and cites code, tests, and documentation to show which component applies a rule, how state changes, and what callers see on success or failure. By default it shows a six-perspective overview followed by one or more collaboration diagrams. When a registered Design Graph is available, the assistant checks its claims against the source.
---

# Explore Design

Answer the developer's question in the current conversation. Reuse the scenario, repository and level of detail already established. For an open request to explore, give a brief orientation. Explain the purpose and follow one ordinary use through the main collaborators. Stop where the developer has enough context to choose what to explore next.

Use the [system language guide](references/software-system-language.md) to choose the subjects within each perspective that explain the question. Use the [source evidence guide](references/using-source-evidence.md) to substantiate every answer from the repository’s code, tests, and documentation. When a registered Design Graph is available, follow the relevant facets and their relationships across the six perspectives and check their claims against the target worktree.

1. For a behavior question, follow an input through the decision and state change
   to the outcome the caller can observe. When one participant requests a decision
   or records its result and another makes it, identify the decision-maker and the
   rule they apply. If another event order, failure, or recovery path changes the
   answer, briefly explain what happens in that case and why.

2. For an impact question, trace the callers, guarantees, and tests that depend on
   the affected behavior.

3. For a hypothetical change, start with the difference a caller would observe.
   Several implementations may produce that outcome while retaining different state
   or assigning work to different participants. Distinguish the checks of the
   requested outcome from checks that depend on a particular implementation, and
   state the assumption behind the latter.

If a reference is stale or a dependency is unclear, use symbols, callers, or version history to locate the relevant code. Verify the claim at the revision under discussion. If the evidence covers only part of the path, say what it establishes and what would settle the remaining question.

Lead with the answer. Name the participants and explain how they work together, citing the source that supports each consequential claim. When documentation and implementation differ, locate the disagreement and explain its consequence. Label inferences, untested failure paths and open questions where they affect the answer.

When suggesting wording a developer could publish, read it on its own against the boundary cases in the source. Include the conditions a caller needs to predict the outcome.

After the opening answer, show a rendered six-perspective overview followed by
one or more rendered collaboration diagrams by default. Follow the
[shared diagram guide](references/diagrams.md) to draw, render, and deliver both
views. It defines the separate overview boxes and four required Domain facets.
Use neutral boxes for the existing behavior and label
any inferred or hypothetical effects where they occur. The [line-counter
example](references/diagram-examples.md) follows the same input through both
views.

For each collaboration, choose the simplest view for the part the reader would otherwise have to reconstruct. A sequence diagram or timeline can show event order, an interaction diagram can show responsibilities and exchanges, and a state diagram can show which transitions are possible. Reuse an existing overview or collaboration diagram when it answers that part of the specific question. Check the visual’s [meaning and legibility](references/using-source-evidence.md#render-and-inspect-diagrams) and show it inline when the client supports it.

Investigate by reading the repository. Keep diagram sources and rendered images with the response, outside the repository unless the developer requests another location. Running the application, editing the developer's files, or writing a separate report requires a request that calls for that work.

If the developer asks for a proposal and `design-proposal` is installed, carry the established context into that skill. Use the same plugin namespace as `explore-design`, or the unqualified name for a standalone install.
