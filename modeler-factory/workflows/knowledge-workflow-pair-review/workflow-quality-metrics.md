# Workflow Quality Metrics

Use these metrics for lightweight review of knowledge-artifact workflow pairs.
The metrics are diagnostic, not a substitute for findings.

Do not produce numerical precision scores. Use categorical ratings:

- strong;
- adequate;
- weak;
- missing;
- not applicable.

## Metric List

| Metric | Question |
| --- | --- |
| Objective Clarity | Does the workflow say what artifact, decision, or review output it produces? |
| Scope Boundary | Does it prevent expansion into adjacent work? |
| Representation Fit | Does the workflow choose a suitable representation for the knowledge shape and explain why that representation is not a misfit? |
| Representation Quality | Does the workflow define or reference repository-local preferences for what makes the chosen representation useful, reviewable, maintainable, and fit for its consumer? |
| Concept Appropriateness | Does the workflow include rationale for concept names, attributes, definitions, representation, and evidence? |
| Concept Boundary Quality | Does it guide atomic versus composite concept decisions? |
| Relationship Modeling Quality | Does it guide relationship representation, splitting, orientation, evidence, and first-class modeling decisions when relationships need independent reasoning? |
| Evidence Discipline | Does it distinguish exact support, adjacent support, contradiction, and unknowns? |
| Author/Reviewer Separation | Does the paired review workflow independently check the authoring output without assuming author intent was correct? |
| Artifact Contract Alignment | Does the workflow align with the relevant schemas, templates, vocabularies, or context contracts? |
| Deterministic Validation | Does it assign schema, reference, vocabulary, generated-artifact, and formatting checks to tools where possible? |
| Semantic Review Coverage | Does it cover judgment-heavy failure modes that tools cannot decide? |
| Human Gate Quality | Does it identify where human review is required and what the human decides? |
| State And Audit Behavior | Does it update backlog, progress, run logs, emitted context, or task-specific state artifacts in the right place? |
| Feedback Capture | Does it provide a mechanism for repeated human corrections to become instructions? |
| Portability | Is the workflow written independently of one assistant surface or harness? |
| Minimality | Does it avoid over-instructing agents with irrelevant foundations or broad rules? |

## Output Profile

Use the rating headings as grouping buckets. Put each applicable metric under
exactly one rating. Omit empty rating groups or write `None`. Put a metric under
`Not applicable` only when the workflow does not discover, define, revise, or
review that kind of knowledge, and state the reason.

```text
Overall recommendation:

Strong:

Adequate:

Weak:

Missing:

Not applicable:

Residual risks:
```

Ratings should cite evidence from the workflow pair, nearby run history, git
history, or pull requests.

## Interpreting Ratings

- Strong means the workflow gives enough guidance that a capable agent should
  usually do the right thing without extra human prompting.
- Adequate means the workflow is usable, but may rely on implicit context or
  reviewer judgment.
- Weak means the workflow gives partial guidance but likely produces repeated
  review feedback.
- Missing means the workflow lacks the expected instruction or mechanism.
- Not applicable means the metric does not fit the artifact class or current
  workflow maturity.
