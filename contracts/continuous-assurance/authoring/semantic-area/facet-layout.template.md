<!--
Use with main.md to author representation-profile/<facet-layout>.template.md.
Fill the declaration names, descriptions, and attributes for one Facet kind.
Repeat the complete H2 block for each permitted Aspect and its H3 field block
for each declared field, including references and qualifications where required.
This example uses a self-contained template. With a shared field profile, omit
EmptyEvidence and the Evidence section from this file. The manifest-selected
shared profile supplies Evidence and the selected common fields for each Aspect.

The H4–H6 chain demonstrates optional nested sections. Keep only supported
sections, repeat siblings at their own level, and set field_type to object if
the field retains declared children. Use the declared scalar or collection type
for a field without children. Replace field_target and field_values with the
declared target and value-set binding, or None. when none applies. Replace all
attribute placeholders under main.md#declaration-comments and
main.md#nested-sections. The optional child attributes below are examples, not
defaults. Apply ../../corpus-markdown-convention.md#profile-supplied-constraints
and #aspect-content for constraint meanings and instance encodings. Declare
record columns and object collections using the guide's syntax; do not infer
their types from sample values.

Keep subject_title and the *_content placeholders for corpus authors to fill
later, renaming content placeholders for their actual fields. Remove this
instructional comment when creating the reusable Facet template. Retain each
declaration comment immediately before its heading. Add prose, list, or table
placeholders inside fields according to their declared encodings and layouts.
-->

<!--
{{facet_description}}
-->
# {{subject_title}}

<!--
{{aspect_description_and_applicable_common_rules}}

Required: {{aspect_required}}
EmptyEvidence: {{aspect_empty_evidence}}
-->
## {{aspect_kind_local_name}}

<!--
{{field_description}}

Type: {{field_type}}
Required: {{field_required}}
Target: {{field_target}}
Values: {{field_values}}
-->
### {{field_name}}

{{field_content}}

<!--
{{section_description}}

Type: object
Required: false
-->
#### {{section_name}}

{{section_content}}

<!--
{{subsection_description}}

Type: object
Required: false
-->
##### {{subsection_name}}

{{subsection_content}}

<!--
{{detail_description}}

Type: string
Required: false
-->
###### {{detail_name}}

{{detail_content}}

<!--
Source Reference links supporting this Aspect's assertions, or No evidence
supplied. State any support gap in qualifications under the area's evidence rules.
-->
### Evidence

No evidence supplied.
