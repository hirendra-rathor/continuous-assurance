# Subsystem Interfaces Representation Profile

## Applicability

1. **The Subsystem Interfaces profile and its governing model.** Apply this
   profile with its [Semantic Model](../semantic-model.md) and the
   [representation conventions](../../representation-conventions.md). This
   document, its bound templates, and the manifest-selected
   [shared Aspect fields](../../shared-fields.profile.md) form one profile.

2. **Shared encoding.** The
   [Corpus Markdown Convention](../../../../../contracts/continuous-assurance/corpus-markdown-convention.md)
   and [Perspective authoring guide](../../../../../contracts/continuous-assurance/authoring/perspective/main.md)
   govern the shared encoding.

## Facet Templates

| Facet kind | Template | Authoring structure |
| --- | --- | --- |
| `subsystem-interfaces:interfaces` | [Interfaces](interfaces.template.md) | The form and supported process locality of an interaction boundary, with its provider and consumer roles and any unresolved bindings. One required Aspect. |
| `subsystem-interfaces:exchanges` | [Exchanges](exchanges.template.md) | Communicated work or information, direction, and useful source correspondence. One required Aspect. |

## Aspect Declaration Rules

Apply the [shared heading
rules](../../../../../contracts/continuous-assurance/corpus-markdown-convention.md#headings-and-aspect-declarations)
and the [compact account
requirements](../../representation-conventions.md#aspect-declarations).

| Template region | Extraction rule |
| --- | --- |
| H3 fields | These templates define no further nesting. |

## Declaration Comments

1. **Populating Facet files.** Apply [Using A Facet
   Template](../../../../../contracts/continuous-assurance/corpus-markdown-convention.md#using-a-facet-template)
   and the [constraint
   meanings](../../../../../contracts/continuous-assurance/corpus-markdown-convention.md#profile-supplied-constraints)
   when populating files.

2. **Reusable template declarations.** Only when defining or revising
   reusable templates, use the [declaration-comment
   syntax](../../../../../contracts/continuous-assurance/authoring/semantic-area/main.md#declaration-comments).

## Field Encoding

Use the [field
encoding](../../representation-conventions.md#field-encoding) and the field
declarations in the selected template and shared profile.

## Observed Section Layouts

In a source checkout, the [qualification fixtures](../../../qualification/README.md)
exercise these layouts on bounded fictional sources. The wheel omits these
optional examples; they are not required to use this profile. They do not
establish qualification of a completed real-system corpus or impose their
implementation shapes on a subject.

## Value and Qualification Rules

Apply the [account and gap
requirements](../../representation-conventions.md#accounts-and-gaps) with this
model’s source-basis rules.

1. **Keep provider and consumer roles distinct from message direction.**

2. **An exchange belongs to at most one interface boundary.** Unresolved
   correspondence remains a gap and cannot justify a second binding.

## References, Evidence, and Gaps

1. **Evidence and relationship rules.** Use the [evidence
   rules](../../discovery-and-review.md#evidence) and
   [relationship rules](../../discovery-and-review.md#relationships).

2. **References and registered relationships.** The model defines permitted
   targets and dependencies. A reference does not assert a registered
   relationship.

## Source Conformance

1. **Shared conformance rules.** Apply the [conformance
   rules](../../representation-conventions.md#source-conformance).

2. **Location of Subsystem Interfaces files.** Use `subsystem-interfaces/` as
   the Perspective directory within the model so the source policy can identify
   its files.
