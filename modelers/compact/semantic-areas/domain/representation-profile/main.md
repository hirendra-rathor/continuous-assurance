# Domain Representation Profile

## Applicability

1. **The Domain profile and its governing model.** Apply this profile with its
   [Semantic Model](../semantic-model.md) and the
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
| `domain:purpose-and-scope` | [Purpose and Scope](purpose-and-scope.template.md) | The activity the system supports, its beneficiaries, and its scope. One required Aspect. |
| `domain:intentions` | [Intentions](intentions.template.md) | A concise inferred effect and beneficiary, with only the scope needed to interpret it. One required Aspect. |
| `domain:domain-concepts` | [Concepts](domain-concepts.template.md) | Recognizable domain meaning and distinctions from adjacent concepts. One required Aspect. |
| `domain:domain-participants` | [Participants](domain-participants.template.md) | A system-specific participant with one classified role, its contribution and scope. One required Aspect. |
| `domain:required-capabilities` | [Required capabilities](required-capabilities.template.md) | Useful domain work and its basic result. One required Aspect. |
| `domain:domain-rules` | [Rules](domain-rules.template.md) | One bounded constraint and its subjects and applicability, with source support. One required Aspect. |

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

1. **Participant role and stake.** The participant's `role-kind` contains one
   literal from the model's
   [closed role vocabulary](../semantic-model.md#domainparticipant-role).
   The title and prose identify the participant and its stake in this system.

2. **Intention titles.** Write intention titles in the participant’s voice,
   beginning with “I want”.

3. **Wording a source-supported rule.** Rule titles and statements use **MUST** or
   **MUST NOT** for source-supported constraints under their stated conditions.

Intentions and rules express inferences from behavior. The model context
establishes that basis once for all such accounts.

## References, Evidence, and Gaps

1. **Evidence and relationship rules.** Use the [evidence
   rules](../../discovery-and-review.md#evidence) and
   [relationship rules](../../discovery-and-review.md#relationships).

2. **References and registered relationships.** The model defines permitted
   targets and dependencies; a reference does not assert a registered
   relationship.

## Source Conformance

1. **Shared conformance rules.** Apply the [conformance
   rules](../../representation-conventions.md#source-conformance).

2. **Location of Domain files.** Use `domain/` as the Perspective directory
   within the model so the source policy can identify its files.
