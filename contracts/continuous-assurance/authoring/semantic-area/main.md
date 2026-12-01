# Semantic Area Authoring Guide

Use this guide to capture a reusable Semantic Area in the package defined by
the [Corpus Exchange Interfaces](../../corpus-interfaces.md#semantic-area-packages).
Its templates supply document structure and field guidance. This guide defines
the model tables and template declaration syntax used to describe reusable
areas. Apply the [Corpus Markdown Convention](../../corpus-markdown-convention.md)
for the instance structure and constraint meanings those definitions govern.

The modeling method owns evidence discovery, concept exploration, sequencing,
and review gates, as described by the
[Modeling Approach Specification](../../../../product/design/modeling-approach-specification.md).
Keep the reusable instructions for recognizing and modeling knowledge in the
area's `local-methods/` directory. This guide supplies their document shape as
well as the forms for recording the model and profile; it does not
require a complete area package before exploratory modeling can begin.

## Package Documents

Use these templates in the selected area's directory. Reviewed reusable areas
live under `modelers/<modeler>/semantic-areas/<area>/`.

| Template | Result within the area | Content owner |
| --- | --- | --- |
| [Semantic Model](semantic-model.template.md) | `semantic-model.md` | Competency questions, Facet Kinds, Aspect meanings and multiplicity, relationships, value definitions, dependencies, and unresolved knowledge. |
| [Representation Profile main document](representation-profile.template.md) | `representation-profile/main.md` | Applicability, Facet-template bindings, area-specific constraints, and the basis of observed layouts. |
| [Facet layout](facet-layout.template.md) | `representation-profile/<facet-layout>.template.md` | Facet, Aspect, and local field declarations, including nested sections. Self-contained templates also declare Evidence locally. |
| [Local method](local-method.template.md) | `local-methods/<facet-method>.md` | Information needed, criteria for identifying and recording the subject, and naming guidance for one facet's competency question. |
| [Artifact topology](artifact-topology.template.md) | Package-wide `semantic-areas/artifact-topology.md`, or a local topology when artifact structure differs. | Artifact boundaries, reader routes, traceability, and placement for reusable areas and populated Perspectives. |
| [Manifest](manifest.template.yaml) | `manifest.yaml` | The area identity, release version, direct dependencies, and package file bindings. |

The Representation Profile comprises its main document, the bound Facet
templates, and any shared fields selected in the manifest. Each completed Facet template creates one facet file in a system's
corpus. It remains a template after the area is authored; the model, profile's
main document, local methods, artifact topology, and manifest become ordinary
documents with the result names above.
Policy modules and their tests live in `validation-policy/` and enforce the
area's declared rules through the exchange interfaces.

The [Perspective authoring guide](../perspective/main.md) covers applying an
area to a system. The shared Perspective template supplies system context;
the area's Facet templates supply the facet files.

## Filling The Markdown Templates

When completing the model, the profile's main document, a local method, or the
artifact topology, replace each `{{placeholder}}` with content for the selected
area. Remove instructional comments and unused placeholder rows. Retain the fixed
level-two sections and repeat only the structures identified by the templates'
comments. Resolve documentation links relative to the resulting document's
location. Typed corpus references follow the convention's selected system root.

### Local Methods

1. **Facet method.** Open each facet method with its model-defined competency
   question. Use the [Local method template](local-method.template.md) to record
   the inputs and criteria in separate dashed lists. Each input names a kind of
   information. Each criterion states one judgment about recognition, boundaries,
   capture, or the extent of the inquiry. Include conditional inputs, relationship
   ownership, unresolved cases, and stopping conditions wherever they affect a
   judgment. Reference a neighboring method for a relationship it owns instead of
   maintaining the same criterion at both endpoints. The method headings structure
   reusable instructions. They are not Facet or Aspect declarations and do not
   require declaration comments.

2. **Area entrypoint and shared basis.** Keep area-specific working guidance and
   links to the facet methods in `local-methods/main.md`. Reference the selected
   modeler's discovery and review basis for shared evidence discipline, canonical
   identity handling, investigation limits, and review expectations. Facet methods
   state the subject-specific judgments that apply that basis.

3. **Granularity and investigation.** The area entrypoint supplies a
   `Granularity and Investigation` table so that a modeler can recognize useful
   boundaries before loading a detailed method. Use one row per declared Facet
   kind, with columns `Facet method`, `Apply the subject boundary`, and
   `Bound the inquiry`. Link the method in the first column and summarize its
   criteria for grouping or separating subjects and its questions for establishing
   a supported account in the other two. Keep detailed reasoning in the Facet
   method. The summary introduces no additional rule and does not replace the
   method, Semantic Model, or Representation Profile. Update the row and its
   method together when their shared meaning changes, and check that every
   declared kind has a row.

Keep workflow coverage and completion rules in the invoking workflow.

### Semantic Model And Facet Layouts

1. **Semantic Model.** Fill the model using
   [Semantic Model Declarations](#semantic-model-declarations) and
   [Closed Value Definitions](#closed-value-definitions).

2. **Facet layouts.** In the profile's main document, link each Facet Kind to its
   authoring layouts. Create those layouts from the
   [Facet layout template](facet-layout.template.md). Fill the declaration names,
   descriptions, and attributes for the selected kind, repeat its Aspect and field
   blocks, and retain only the nested structure supported by the model or reviewed
   layout. Refer to the model for closed value sets and their meanings. Keep
   `{{subject_title}}` and instance-content placeholders for corpus authors to
   fill later, renaming content placeholders to describe their fields. Retain
   declaration comments in the resulting Facet template and remove its opening
   instructions.

Each Facet template has one H1 and all of its applicable Aspects in the same file.
Several Facets may share a kind and layout while retaining separate identities and
facet files. The table gives the role of each heading.

| Heading | Role |
| --- | --- |
| H1 | The Facet subject's display title; its comment describes the model-defined Facet boundary. |
| H2 | One permitted Aspect kind, with its description and requiredness. |
| H3 | A local field, a selected shared field, or the Aspect's Evidence section. |
| H4–H6 | Declared child sections of an object field, retaining their parentage within the same Aspect. |

## Semantic Model Declarations

Semantic Models contain definitions in prose and tables. Their title supplies a
display label. Their manifest supplies the stable Semantic Area identity and
release. They require no node or registry declaration fences. Changing the title
does not change identity.

The [Semantic Model template](semantic-model.template.md) supplies the common
outline and repeated sections. Replace its placeholders with definitions for the
selected area. Keep competency questions, semantic boundaries, relationships,
applicability, imported meanings, and unresolved knowledge explicit. Apply the
shared [structural normalization](../../corpus-markdown-convention.md#structural-names)
and [identity forms](../../corpus-markdown-convention.md#identity-and-ownership)
when naming definitions.

1. **Facet Kinds.** The `## Facet Kinds` table has columns `Facet kind`,
   `Section`, `Modeling concern`, and `Facet boundary`. Each row declares one
   qualified Facet Kind and names its unique H2 section. The
   [layout for authored labels](../../semantic-area-layout-labels.yaml) permits a
   final `Label` column when readers need a different display name, for example
   when the name already identifies another section. With no label, the section
   title supplies the display name. Identity cells contain the qualified identity
   as plain text or one Markdown code span.

2. **Aspect Kinds.** Current Semantic Models use one direct `Aspect kind`,
   `Meaning`, `Multiplicity` table in each Facet section. Every row names a
   distinct qualified Aspect Kind within that Facet and supplies its meaning and
   multiplicity.

3. **Profile bindings and field declarations.** The profile's `Facet Templates`
   table maps every Facet Kind to one manifest-bound template. Field declarations
   belong in the profile's template comments, using
   [Declaration Comments](#declaration-comments). Semantic Model tables must not
   declare fields, and templates cannot invent kinds absent from the model.
   Placeholder text and sample cells never supply types by inference.

### Relationship Tables

Under `## Relationships`, the predicate table defines Relationship Claim
predicates. A separate `Content reference` table can explain relationships within
typed fields without declaring additional predicates or Claims. Retain either or
both tables as needed. Remove unused tables and placeholder rows. If neither table
is needed, describe that absence in prose.

1. **Predicate table columns.** When defining predicates, use a single table with
   columns `Predicate`, `Source kind`, `Target kind`, `Meaning`, `Outgoing count`,
   `Scope`, and `Cycles`. Use `Source kind` and `Target kind` for new tables. The
   reader also accepts `Source Aspect kind` and `Target Aspect kind` as a pair for
   all-Aspect endpoints. Combining a name from each pair is invalid. All cells
   declared by the selected layout are required.

2. **Predicate labels.** With the authored-label layout, insert `Label` after
   `Predicate`. Write a short verb phrase that reads from the source to the
   target. Omit an endpoint noun when the endpoints supply its meaning. Different
   predicates in the table may share a display label when their directed endpoint
   pairs are disjoint. If they allow the same source and target kinds, keep the
   words that distinguish their roles.

3. **Endpoint kinds.** Each endpoint cell names one qualified kind or
   comma-separated alternatives. Alternatives must be distinct and must all be
   Facet Kinds (`area:facet-kind`) or all be Aspect Kinds
   (`area:facet-kind:aspect-kind`) on that side. Kinds may be plain text,
   individually wrapped in code spans, or share one code span around the complete
   cell. Each permitted source kind may connect to each permitted target kind. The
   lists do not pair alternatives by position. A claim still connects one source
   to one target. Mixed Facet/Aspect pairs remain explicit. Endpoint kinds from
   this area must be registered in this model. Foreign kinds must resolve to a
   registered kind with a selected area release.

4. **Scope and cycles.** `Scope` is `same-perspective`, `cross-perspective`, or
   `cross-repository`. `Cycles` is `allowed` or `forbidden`.

5. **Endpoint checks and policy rules.** The [profile implementation contract](../../corpus-interfaces.md#profile-declaration-implementation)
   defines the endpoint checks and their relationship to dependency validation.
   Claim decoding checks the declared endpoint kinds. Area policies check
   cardinality, scope, cycles, and maintenance consequences. If the meaning
   permits only some source/target combinations, define and test that restriction
   in the area's validation policy. Endpoint lists alone cannot enforce it.
   Use separate predicates when the relationships have different meanings.

Missing or unknown columns, duplicate predicate tables, and invalid rows in
predicate definitions produce model-definition diagnostics.

## Closed Value Definitions

A Semantic Model has one `## Value Definitions` section. Boolean and numeric
fields retain their native types. Boolean and numeric value types do not imply
that every type has an accepted corpus Markdown encoding.

1. **Value sets and their rows.** Each closed string value set has a direct
   level-three heading containing only its area-qualified identity, followed by
   one table with `Value` and `Meaning` columns. Every data row defines a
   distinct, nonempty string, written as a JSON value in a code span, and explains
   its meaning. The table cannot be empty. An area with no closed value sets
   states that in prose and has no child headings in this section.

   For example, `### example:availability` identifies a reusable value set. Its
   rows might define `"available"` and `"unavailable"`.

2. **Field bindings.** Aspect Kind definitions name the set used by each
   constrained field. Profiles describe the field's encoding and refer to that
   definition. They do not repeat the allowed values.

3. **Template and populated values.** In a reusable Facet template, write
   `{{choose a value}}` where the corpus author must choose from a declared set.
   Put it in the field body for a scalar, in a list item for a collection, or in a
   cell for a constrained table column. In the populated Facet, supply the value
   or values the source supports.

Duplicate identities or values, missing meanings, and malformed sections are
invalid definitions.

## Semantic Explanations And Diagram Layouts

1. **Reading routes and shared topology.** Use `explanations/main.md` to introduce
   the area's reading routes and link each diagram to its defining Markdown. Keep
   one shared [artifact topology](artifact-topology.template.md) and companion
   Mermaid view beside the area directories when they use the same artifact
   structure. Retain area-specific reading guidance in each index. A distinct
   artifact structure may need a local topology, but a change of subject alone
   does not.

2. **Traceability views.** For the maintained areas, use
   `facet-traceability.mmd` to connect local Facet kinds,
   `aspect-traceability.mmd` to expose the same relationships at their registered
   Aspect or whole-Facet endpoints, and `<facet>.mmd` for each Facet's incoming
   and outgoing relationships within and across Perspectives. Include all local
   Aspects in the local Aspect map and all focal Aspects in each Facet view,
   including those without registered connections. The selected modeler package's
   `semantic-areas/facet-traceability.mmd` projects cross-Perspective
   relationships onto Facet kinds. Use this systematic set in place of thematic
   selections, whose omissions are difficult to review. Keep competency questions
   and kind definitions in the Semantic Model.

3. **Topology and subject boundaries.** The topology's Markdown explains the
   subject boundaries, composition rules, reader routes, and traceability
   consequences. Preserve reusable meaning in its canonical model or method,
   including meaning learned from a concern-specific analysis. Scenario-local
   composition and alternatives stay with that bounded analysis. A diagram node
   alone does not justify a new reusable subject.

4. **Markdown authority and diagram sources.** Markdown is the normative basis for
   downstream work. A manually maintained Mermaid source is a subordinate authored
   view, and its caption or source comment identifies the owning Markdown and the
   question it supports. Link nodes to definitions or explain their mapping in the
   adjacent Markdown.

5. **Diagram arrows and grouping.** Traceability arrows retain registered
   predicate labels and direction. Distinguish a projection onto a containing
   Facet from the predicate's actual endpoints. Grouping frames do not assert
   relationships. The artifact-topology view instead labels artifact roles
   explicitly. Neither view registers Relationship Claim predicates nor overrides
   the model's reference direction.

6. **Diagram maintenance.** Record accepted meaning in the governing Markdown when
   Human intent is first expressed visually, then synchronize the view. Render and
   inspect changed diagrams. Check their names, directions, qualifiers, and gaps
   against their owners.

7. **Populated system diagrams.** An optional template for a populated system
   diagram belongs under `representation-profile/`, with its purpose,
   applicability, and Markdown owner described in the profile. Such a template
   guides visual selection and layout. It is not another Facet declaration or
   manifest-bound Facet template. Its populated instance belongs beside the corpus
   knowledge it explains.

Call a view mechanically derived only when a named generator and declared inputs
can reproduce it. These explanatory files do not extend the package manifest or
change the candidate profile loader's support boundary.

## Declaration Comments

Retain the declaration comments in a reusable Facet template. A comment precedes
every heading, including the H1 title and Evidence. Allow only whitespace between
its closing marker and the heading.

1. **Comment structure.** Start with one descriptive paragraph, followed by
   optional attributes on separate `Key: value` lines. The blank line before them
   is optional. The first line beginning with a space-free key and colon starts
   the attributes, so description text must precede it. Heading text supplies the
   local name. Its parent headings and the profile's Facet-template binding supply
   context. Do not repeat `Field`, `Aspect kind`, or `Description` labels in the
   comment.

2. **Descriptions and shared rules.** Descriptions preserve meaning and guide
   semantic review. A type declaration alone cannot explain what a field asserts.
   Place common area-specific rules in the profile and refer to them from Aspect
   descriptions. Link the convention for shared rules.

3. **Attribute syntax and defaults.** Keys contain no spaces. Attributes are
   optional when the applicable shared contract already supplies their rule.
   Omission never invents a type, default, or weaker constraint. Retain explicit
   values when relocating existing rules. Use `true` and `false` for boolean
   attributes and nonnegative integers for `Minimum`.

4. **Targets and closed value sets.** `Target` may be omitted on a non-reference
   child section, and `Values` may be omitted where no closed value set is bound.
   Reference fields still require a target, and a closed-set binding must remain
   explicit.

The [profile-supplied constraints](../../corpus-markdown-convention.md#profile-supplied-constraints)
define each attribute's meaning, defaults, and permitted values for instance
authors. Encode the attributes at the positions given in the table.

| Heading or declaration | Attributes |
| --- | --- |
| H1 | Descriptive paragraph for the Facet. |
| H2 Aspect | `Required`. Self-contained templates also declare `EmptyEvidence` here. |
| H3 Evidence | Descriptive paragraph. When areas share a profile, that profile owns this section and its `EmptyEvidence` attribute. |
| H3–H6 field | `Type`, `Required`, `Target`, `Values`, and `Minimum` where permitted by the field type. |
| Object's direct collection | `Content`, with `Target` for references or `Column.<name>.<attribute>` declarations for records. |
| Record column | `Column.<name>.Type` and optional `Description`, `Required`, `Target`, `Values`, or `Minimum`. |

The [shared profile reader](../../corpus-interfaces.md#profile-declaration-implementation)
interprets these comments. Policy authors must update their checks and positive
and negative cases when the declarations change. Prose comments do not
automatically synchronize Rego rules.

## Nested Sections

Declare the heading tree using the convention's
[heading rules](../../corpus-markdown-convention.md#headings-and-aspect-declarations)
and [nested-field grammar](../../corpus-markdown-convention.md#nested-fields).
Keep only the structure needed by the model or reviewed layout.

1. **Objects and collections.** Choose `Type: object` for a section with children.
   Use `Content: strings`, `booleans`, `references`, or `records` when its direct
   body permits a collection. For a required collection, declare a named
   collection child with `Required: true`. `Content` alone does not require it.

2. **Record column types and constraints.** For each record column, declare
   `Column.<normalized-name>.Type` in the section's comment. Column constraints
   and requiredness defaults follow the
   [shared constraint meanings](../../corpus-markdown-convention.md#profile-supplied-constraints).
   Columns must be scalar. Sample cells do not define their types.

3. **Record column descriptions.** The reader derives the column's description
   from its heading in that section's template table, retaining capitalization and
   punctuation and removing an enclosing code span. For example,
   `Column.reader-question.Type: string` with a `Reader Question` column heading
   supplies the description `Reader Question`. An optional
   `Column.<normalized-name>.Description` overrides that description when
   additional explanation is useful. If a column has no heading in the template,
   its declared normalized name supplies the default description.

4. **Variable titles.** Use `{{source_account_title}}` only at the declared
   variable-title position under an object. The convention governs its collision
   and instance replacement rules.

5. **Minimum constraints.** Omit redundant `Minimum: 0` declarations. Object
   sections do not accept `Minimum`.

## Manifest And Policy Bindings

The manifest template selects the current layout with a shared profile. The model
and profile paths are fixed.

1. **Area and release.** Replace `{{area_slug}}` with the allocated area name.
   Supply the area's declared release as `area_version`, following the
   [versioning rules](../../../../product/design/versioning-specification.md#initial-development).

2. **Collections and file bindings.** Fill the manifest's collection placeholders
   with YAML arrays. JSON arrays are also valid. Use `[]` for an area with no
   direct dependencies. List every Facet template, policy module, and policy test
   under its role, using paths relative to the area directory. File bindings
   contain paths. Maintainers do not supply member digests.

3. **Shared profile.** Fill `shared_profile` with a binding governed by the
   [Semantic Area layout](../../semantic-area-layout-labels.yaml), such as
   `shared_profile: {path: shared-fields.profile.md, fields: [references, qualifications, evidence]}`.
   The path names a regular file directly inside the selected area set. Give this
   profile one H1 and an `## Aspect fields` section. Each H3 declares a scalar or
   list field with the usual adjacent comment and sample body. Every area must
   select `evidence`. The other selected names apply to every Aspect in that area.
   Keep these headings in the shared profile and omit them from local templates.
   When qualifying the templates, the validator combines both sources.

4. **Dependency versions.** Each dependency names its upstream area and accepted
   versions. A bare version such as `0.1.0` accepts only that release. A quoted
   range such as `">=0.1.0 <0.2.0"` includes its lower bound and excludes its
   upper bound. Use a range only for releases whose compatibility has been
   reviewed. Major zero does not imply compatibility.

5. **Policy bindings and tests.** A policy binding states its `source` or `graph`
   phase and its fully qualified diagnostic entrypoint. Include tests for accepted
   and rejected inputs for the rules the policy enforces. The exchange interfaces
   define the shared value-set policy library supplied to these modules.

## Conformance

The templates own the common document outline and its authoring guidance. This
guide owns definition syntax, the convention owns instance Markdown and context
rules, and the interfaces own package and software exchanges. Each completed
Semantic Model owns its area meanings. Following a template does not establish
that those meanings are useful or that the resulting corpus Claims are supported.

Check completed documents and their references against those owners.

1. **Validator and test coverage.** The Semantic Area validator checks manifests,
   file membership, and policy bindings. Policy tests exercise semantic rules. The
   retained example packages and their structure tests exercise earlier example
   releases. Maintained-area package tests and compiler integration tests exercise
   profile declarations, bounded sections, and the real source and graph policies.
   Manifest and policy checks do not establish a complete Markdown front end or
   replace the modeling method's review of definitions and populated knowledge.

2. **Worked examples.** The [illustrative area packages](../../examples/corpus/semantic-areas/README.md)
   are optional worked examples of completed artifacts. All authoring requirements
   come from this guide, its templates, and the linked governing contracts.
