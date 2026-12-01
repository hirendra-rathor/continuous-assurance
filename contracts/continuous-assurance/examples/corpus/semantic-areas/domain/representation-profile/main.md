# Domain Representation Profile

## Applicability

This profile applies the [Corpus Markdown Convention](../../../../../corpus-markdown-convention.md)
to the bounded [Domain Semantic Model](../semantic-model.md).
The [example context](../../README.md) supplies the queue-system fixtures.

## Facet Templates

| Facet kind | Template | Authoring structure |
| --- | --- | --- |
| `domain:lifecycle` | [Lifecycle](lifecycle.template.md) | One State section and one Transition section, each with H3 fields and evidence. |

The populated template represents `domain/lifecycle/work.md`.
It illustrates a retry within one nonterminal State, which the model permits
as a cycle. Additional Lifecycle subjects use separate files.

## Aspect Declaration Rules

| Template region | Extraction rule |
| --- | --- |
| `## State` | One State Aspect with `label` and `terminal` fields. |
| `## Transition` | One Transition Aspect with `from`, `to`, and `trigger` fields. |

Heading names follow the convention's normalization rule. The State and
Transition have fragments `#state` and `#transition` within their Facet file.

## Declaration Comments

Apply [Using A Facet
Template](../../../../../corpus-markdown-convention.md#using-a-facet-template)
and the [constraint
meanings](../../../../../corpus-markdown-convention.md#profile-supplied-constraints)
when populating files. Only when defining or revising reusable templates, use
the [declaration-comment
syntax](../../../../../authoring/semantic-area/main.md#declaration-comments).

## Field Encoding

Use the [shared field
encodings](../../../../../corpus-markdown-convention.md#aspect-content):
`label` and `trigger` are Markdown strings, and `terminal` is a boolean. Write
`from` and `to` as links to State Aspects. The example's two
`[Waiting](#state)` references preserve the Transition's direction while
identifying the same State as both source and target.

## Observed Section Layouts

The populated templates are bounded examples of the queue-system Facets listed
above. Their fields illustrate the shared encoding with the model's local
meanings and constraints.

## Value and Qualification Rules

Apply the [shared constraint
meanings](../../../../../corpus-markdown-convention.md#profile-supplied-constraints)
with this model and its bound templates.

## References, Evidence, and Gaps

Use `No evidence supplied.` for the explicit evidence gaps permitted by this
illustrative model. Missing States and unknown terminal values remain modeling
gaps; labels do not supply omitted values.

## Source Conformance

The shared convention determines heading roles, field boundaries, and duplicate
name checks. Model validation determines State and Transition content,
reference targets, and the prohibition on transitions out of terminal States.
The template declarations provide the field encodings used by structural validation.
