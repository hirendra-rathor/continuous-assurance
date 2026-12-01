# Shared Aspect Fields

Each area's manifest selects the fields to use in every Aspect of its Facets.
When populating a Facet, append the selected sections after the local fields of
each Aspect. Remove declaration comments and replace the examples with the
subject's supported content. Omit optional fields when they add nothing.

## Aspect fields

<!--
Distinct references to consumed Aspects in this area or a declared upstream area. These references do not assert a registered relationship.

Type: references
Required: false
Target: aspect
-->
### references

None.

<!--
Record only a subject-specific uncertainty or missing correspondence that changes the reader’s interpretation. Keep a necessary condition beside the subject meaning or connection it qualifies. Omit this field when there is no additional qualification; do not repeat the model-wide source basis or inventory uninvestigated detail.

Type: strings
Required: false
Minimum: 1
-->
### qualifications

- {{supported_extent_and_material_limits}}

<!--
Cite inspected Source References supporting the retained account. Missing source support belongs in the construction record until a supported account can be retained.

EmptyEvidence: true
-->
### evidence

No evidence supplied.
