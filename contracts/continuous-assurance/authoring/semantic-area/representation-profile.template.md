<!--
Use with main.md to author the profile's main document,
representation-profile/main.md. Use facet-layout.template.md to author its
companion Facet templates. Replace {{placeholders}}, remove instructional
comments, and retain these sections.
Resolve links from the output directory: the owning model is ../semantic-model.md
and each Facet template is alongside the completed profile.
-->

# {{area_title}} Representation Profile

## Applicability

<!--
Link the owning Semantic Model, the shared Corpus Markdown Convention, and the
Perspective authoring guide. State the scope to which this profile applies.
Identify the bound Facet templates. When the manifest selects shared fields,
link their declaration file
and identify how the author applies it to each Aspect. Keep area-specific rules here; link shared instance grammar
and constraint meanings rather than copying them.
-->

{{governing_model_convention_and_perspective_authoring_links}}

## Facet Templates

<!--
Map every represented Facet Kind to its layout. Repeat rows when one kind has
several layouts. Template names describe authoring layouts, not new kinds.
Each populated template creates one Facet and all of its Aspects in one file.
-->

| Facet kind | Template | Authoring structure |
| --- | --- | --- |
| `{{area_slug}}:{{facet_kind_local_name}}` | [{{layout_title}}]({{facet_layout}}.template.md) | {{layout_structure}} |

## Aspect Declaration Rules

<!--
Link the convention's heading and nested-field rules. State only this area's
additional requirements, such as mandatory Aspects or a narrower nesting limit.
The bound local and shared declarations supply the fields and their constraints.
-->

| Template region | Extraction rule |
| --- | --- |
| {{template_region}} | {{additional_aspect_or_field_rule}} |

## Declaration Comments

<!--
For instance authors, link the convention's Using A Facet Template and
Profile-supplied Constraints sections. Route to the Semantic Area authoring
guide only when defining or revising reusable templates. Do not copy comment
syntax or compiler projection details into the instance reading path.
-->

{{instance_constraint_link_and_conditional_template_maintenance_route}}

## Field Encoding

<!--
Link the convention's Aspect Content rules. Explain only additional encoding
restrictions or examples needed for this area's knowledge. Refer to the bound
field declarations and Semantic Model's value definitions without copying their
constraints or maintaining a second list of allowed values.
-->

{{shared_encoding_link_and_area_specific_rules}}

## Observed Section Layouts

<!--
When layouts are grounded in an existing corpus, identify its immutable source
revision and selected scope. Explain which headings vary with the subject,
which source-specific layouts are optional, and how authors preserve prose,
table columns, historical qualifications, and source order. Do not promote
an instance's names, review stages, or acceptance statements into universal
requirements. If no corpus supplied the layouts, state their modeling basis.
-->

{{layout_basis_scope_and_applicability}}

## Value and Qualification Rules

<!-- Preserve area-specific cross-field value, qualification, and evidence rules. -->

{{area_specific_value_qualification_and_evidence_constraints}}

## References, Evidence, and Gaps

<!--
Link the shared reference and evidence rules. Explain this area's additional
claim context, endpoint, evidence, and gap requirements and useful examples.
Keep knowledge-state distinctions and qualifications specific to this model.
-->

{{reference_evidence_and_gap_representation}}

## Source Conformance

<!--
Link shared structural conformance rules and state additional area-specific
checks. Preserve the distinction between structural validation and supported
knowledge; refer to semantic owners without copying compiler internals.
-->

{{source_requirements_and_graph_validation_boundary}}
