# Architecture Representation Profile

## Applicability

This profile applies the [Corpus Markdown Convention](../../../../../corpus-markdown-convention.md)
to the bounded [Architecture Semantic Model](../semantic-model.md).
The [example context](../../README.md) supplies the queue-system fixtures.

## Facet Templates

| Facet kind | Template | Authoring structure |
| --- | --- | --- |
| `architecture:subsystem` | [Subsystem record](subsystem-record.template.md) | One Boundary section and one Responsibility Allocation section. |
| `architecture:decision` | [Decision record](decision-record.template.md) | One Choice section, followed by a Relationships table when claims apply. |

The populated templates represent `architecture/subsystem/queue.md` and
`architecture/decision/queue-capacity.md` within the selected system root.

## Aspect Declaration Rules

| Template region | Extraction rule |
| --- | --- |
| `## Boundary` | One Boundary Aspect with `scope` and `excludes` fields. |
| `## Responsibility Allocation` | One Responsibility Allocation Aspect with a `responsibilities` field. Each table row supplies one record of responsibility, outcome, requiring choice, and source support. |
| `## Choice` | One Choice Aspect with `choice`, `disposition`, and `rationale` fields. |

Heading normalization gives the Aspects the fragments `#boundary`,
`#responsibility-allocation`, and `#choice`. Each content table belongs to its
field and contributes no additional Aspect identities.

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
encodings](../../../../../corpus-markdown-convention.md#aspect-content). The
`rationale` object combines introductory prose with its operational
considerations table. In `excludes`, an empty collection means no exclusions.
The `responsibilities` table uses the columns declared in the Subsystem
template. Its first two columns contain strings and its last two contain typed
reference links. Write `disposition` as a value from the model's [value
definition](../semantic-model.md#architecturedecision-disposition).

The model requires unconditional Relationship Claims, expressed as `None.` in
`Conditions`. The convention defines the table columns and evidence encoding.

## Observed Section Layouts

The populated templates are bounded examples of the queue-system Facets listed
above. Their fields illustrate the shared encoding with the model's local
meanings and constraints.

## Value and Qualification Rules

Apply the [shared constraint
meanings](../../../../../corpus-markdown-convention.md#profile-supplied-constraints)
with this model and its bound templates.

## References, Evidence, and Gaps

The capacity Choice's Relationships table references the queue's admission
responsibility with
`[Admission](corpus:/architecture/subsystem/queue.md#responsibility-allocation)`.
The Source link addresses `#choice` in the same file. Responsibility records
reference the requiring choice with
`[Capacity choice](corpus:/architecture/decision/queue-capacity.md#choice)`.
Both `corpus:/` paths start at the selected system root.

Evidence links identify the fictional Source Reference in the shared context.
Every Aspect and claim supplies its own evidence. Missing reference targets
and unknown dispositions remain diagnostics or modeling gaps.

## Source Conformance

The shared convention determines heading roles, field boundaries, and duplicate
name checks. The model determines content, required rationale, relationship
endpoints, and direction. The template declarations provide the field encodings used by structural validation.
