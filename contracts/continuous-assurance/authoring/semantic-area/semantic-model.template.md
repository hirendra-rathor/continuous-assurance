<!--
Use with main.md to author semantic-model.md. Replace {{placeholders}}, remove
these instructional comments, and retain the fixed level-two sections.
Use main.md#semantic-model-declarations and main.md#closed-value-definitions
for definition syntax. Repeat only the structures identified below.
-->

# {{area_title}} Semantic Model

## Purpose and Scope

{{owned_modeling_concern_and_boundary_with_neighboring_areas}}

## Competency Questions

<!-- Add one row per question, identifying the definitions that carry its answer. -->

| Question | Concepts and relationships used to answer it |
| --- | --- |
| {{competency_question}} | {{answering_concepts_and_relationships}} |

## Facet Kinds

<!--
Add one row per Facet Kind. Repeat the following Facet section for each row;
its heading must match that row's Section cell. A Facet boundary explains what
one Facet represents and when another Facet of the same kind is needed.
-->

| Facet kind | Section | Modeling concern | Facet boundary | Label |
| --- | --- | --- | --- | --- |
| `{{area_slug}}:{{facet_kind_local_name}}` | {{facet_section}} | {{modeling_concern}} | {{boundary_of_one_facet}} | {{display_label}} |

## {{facet_section}}

<!--
Add one row per permitted Aspect kind. Preserve its meaning and applicability;
its field descriptions and representation constraints belong in the profile.
-->

| Aspect kind | Meaning | Multiplicity |
| --- | --- | --- |
| `{{area_slug}}:{{facet_kind_local_name}}:{{aspect_kind_name}}` | {{aspect_meaning}} | {{aspect_multiplicity_and_applicability}} |

## Value Definitions

<!--
Repeat this subsection for each closed string value set, using
main.md#closed-value-definitions. If there are no sets, retain Value Definitions
with a sentence saying so and no child subsections.
-->

### {{area_slug}}:{{value_set_local_name}}

| Value | Meaning |
| --- | --- |
| `{{json_string_value}}` | {{value_meaning}} |

## Relationships

<!--
Keep either or both tables below when their definitions are needed. Remove
unused tables; if neither applies, retain this section with a sentence saying
so. Predicate rows declare Relationship Claim kinds. Content-reference rows
explain references inside fields and do not declare additional predicates.
Use main.md#semantic-model-declarations for endpoint alternatives, Scope, and
Cycles. Explain conditional cardinality in Outgoing count. Define whole-Facet
predicates only when the modeled subject supplies a more faithful endpoint than
an Aspect. Explain provenance obligations in the accompanying text. Use the example table
below for valid and invalid claims and their maintenance conditions.
-->

| Predicate | Label | Source kind | Target kind | Meaning | Outgoing count | Scope | Cycles |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `{{area_slug}}:{{predicate_local_name}}` | {{directed_verb_phrase}} | `{{source_kind}}` | `{{target_kind}}` | {{relationship_meaning}} | {{outgoing_cardinality}} | {{relationship_scope}} | {{cycle_rule}} |

| Content reference | Source | Target | Meaning and constraint |
| --- | --- | --- | --- |
| `{{reference_field}}` | `{{source_aspect_kind}}` | `{{target_aspect_kind}}` | {{reference_meaning_and_constraint}} |

### Predicate Examples and Maintenance

<!--
When examples apply, use one row per declared predicate. Identify the example
as hypothetical, contrast a supported claim with an overclaim, and state what
change would require reconsideration. Keep the declarations in the Predicate
table above. Omit this subsection when the area has no predicate examples.
-->

| Example | Valid | Invalid | Guidance |
| --- | --- | --- | --- |
| `{{area_slug}}:{{predicate_local_name}}` | {{supported_claim_and_premises}} | {{unsupported_claim}} | {{change_requiring_reconsideration}} |

## Dependencies and Unresolved Knowledge

<!--
Name imported meanings and link to their semantic owners. Explain why this area
consumes them, what changes require reconsideration, and any unresolved mapping.
When no area dependency exists, state that. Describe how missing, unknown, or
unsupported knowledge affects completeness; do not manufacture defaults.
-->

{{dependency_meanings_ownership_and_knowledge_requirements}}
