# Representation Quality

This foundation supplies the shared quality bar and profile selector for an
already selected durable representation. Apply it only when selected under
[Foundation Routing](../foundation-routing.md#selection-procedure), which owns
foundation applicability, dependencies, and the exclusion for work that only
uses established contracts. The criteria below make representations useful,
reviewable, maintainable, and fit for their consumers.

## Profile Selection

Read this core file and each generic profile that matches an independently
reviewed representation kind carried by the artifact:

| Representation kind | Generic profile |
| --- | --- |
| graph | `guidance/foundations/modeling/profiles/graph-quality.md` |
| comparison table, matrix, or list/register whose ordering is not the review surface | `guidance/foundations/modeling/profiles/tabular-and-collection-quality.md` |
| structured prose | `guidance/foundations/modeling/profiles/structured-prose-quality.md` |
| sequence, timeline, ordered list, or state machine | `guidance/foundations/modeling/profiles/sequence-and-state-quality.md` |
| hierarchy or taxonomy | `guidance/foundations/modeling/profiles/hierarchy-and-taxonomy-quality.md` |
| schema contract | `guidance/foundations/modeling/profiles/schema-quality.md` |

Add each specialized profile whose condition applies:

| Specialized representation | Additional profile |
| --- | --- |
| semantic-model projection or cross-model integration map | `guidance/foundations/modeling/profiles/semantic-model-graph-quality.md` |
| decision record | `guidance/foundations/modeling/profiles/decision-record-quality.md` |
| schema for a durable semantic object | `guidance/foundations/modeling/profiles/semantic-object-schema-quality.md` |

1. **Specialized profiles and their dependencies.** Each applicable specialized
   profile supplements its generic profile. It does not replace it. Select more
   than one specialized profile when more than one condition applies. Both
   `semantic-model-graph-quality` and `semantic-object-schema-quality` also
   require `modeling-and-representation`. The `decision-record-quality`
   profile requires `modeling-and-representation` when the record defines or
   changes a semantic boundary or representation-fit decision. For a contract-
   or workflow-only decision, this profile does not require that foundation.

2. **Naming, selecting, and recording profiles.** The governing workflow
   `SHOULD` name the exact profiles when the complete set of representation kinds
   is fixed before execution. When the work itself determines any part of the
   set, the workflow may name only this entry point. Use the tables above to
   select every applicable profile, including profiles for required
   representation kinds, and record the selected profiles in the produced
   artifact or active-task summary.

3. **Multiple generic profiles.** Read multiple generic profiles only when the
   artifact contract or named consumer treats multiple representation kinds as
   independently reviewed semantic surfaces. Incidental explanatory prose,
   tables used only for layout, references, ordered values in a storage format,
   or nested structures that merely implement a containing representation do
   not select additional profiles.

4. **Reopening the representation decision.** Profiles evaluate a
   representation after selection and do not replace its governing selection
   decision. If a profile exposes a mismatch with the information shape or
   consumer, reopen that decision instead of forcing the artifact to satisfy
   an unsuitable profile. When `modeling-and-representation` applies, rerun
   its representation-fit test.

## Operating Force And Specialization

All profile criteria, including direct imperatives, are `SHOULD`-level defaults
under the obligation vocabulary in `repository-invariants` unless a rule
explicitly says `MUST` or `MUST NOT`.

1. **Recording departures.** Record every departure in the artifact, author
   handoff, or review report. Name the reason and expected effect on fidelity,
   the consumer, and any gate.

2. **Specializing defaults.** A more specific artifact schema or contract may
   specialize these defaults. It does not waive a repository invariant or a
   profile's explicit `MUST` requirement unless the governing instruction
   precedence explicitly authorizes that override.

## Shared Quality Bar

1. **Shared inspection criteria.** The representation and its governing
   contract, considered together, `SHOULD` make each of the following
   inspectable.

   - The consumer, reviewer, or downstream workflow served
   - The knowledge or information unit carried by each major representational
     element
   - The intended review, comparison, traversal, or update path
   - The smallest useful scope that satisfies the artifact objective
   - Stable names or handles for information that downstream workflows must
     reference

2. **Additional modeling criteria.** When `modeling-and-representation` is
   selected, the representation and contract `SHOULD` also make each of the
   following inspectable.

   - Applicable boundaries among authored knowledge, evidence, scenario-local
     knowledge, workflow state, audit data, and presentation state
   - The support state for load-bearing descriptive claims
   - Assumptions, uncertainty, contradictions, evidence gaps, and residual risk

3. **Repeating contract context.** Do not copy contract-owned context into
   every artifact instance merely to make the criteria self-contained. Repeat
   a value in the artifact only when an independent consumer would otherwise
   lose required context.

4. **Information left implicit.** Prefer representations that reduce hidden
   reconstruction work. If a reviewer must infer a modeled unit, support state,
   relationship meaning, ordering rule, comparison basis, or update boundary
   from unrelated surrounding text, sharpen the structure or explain why the
   compact form better serves the consumer.

5. **When to add structure.** Good representations are not necessarily dense.
   Add structure when it makes claims easier to inspect or maintain. Do not
   add structure that creates artificial concepts, fake ordering, meaningless
   axes, or mechanically repeated content.

## Representation Kind, Serialization, And Layout

Distinguish the three levels of a representation.

1. **Representation kind.** Apply semantic quality criteria to the semantic
   review surface, such as structured prose, a comparison table, matrix, list,
   register, sequence, timeline, state machine, hierarchy, taxonomy, graph,
   or schema.

2. **Serialization format.** Apply syntax and schema validation to the file
   syntax, such as Markdown, YAML, JSON, or CSV. A sequence may serialize as
   YAML records while retaining ordering as its semantic review surface.

3. **Rendered layout.** Apply readability or accessibility checks to the
   visible form, such as prose sections, a Markdown table, bullets, a tree,
   or a diagram. A matrix and a register may both render as Markdown tables
   while remaining different representation kinds.

When more than one level affects the contract, name the representation kind,
serialization format, and rendered layout that are independently constrained.

## Semantic Units And File Granularity

Apply this section only after the governing task or workflow has authorized
durable output. Co-design how semantic units map into representational elements
and serialized files, but do not force a one-to-one mapping.

1. **Semantic-unit boundaries.** Preserve a semantic-unit boundary when
   grouping multiple units into one representational element or spreading one
   unit across several elements.

2. **File boundaries.** Choose file boundaries by change locality, review
   locality, and the integrity rules that must be checked together. A file per
   semantic entity can create needless fragmentation. Group or split files
   when doing so reduces unrelated co-change, keeps jointly validated rules
   together, or lets one gate evaluate one coherent artifact objective.
