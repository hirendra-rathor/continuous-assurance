# Source Layout Reader Requirements

These detailed-design requirements govern declarative directory inspection and
Markdown structural reading. They specialize the
[Markdown Front End architecture](../../../product/design/architecture-specification.md#markdown-front-end)
and the [layout selection rules](../../../product/design/versioning-specification.md#source-layout-contract-versions).

## Source Layout Contracts

The [workspace layout](../../../contracts/continuous-assurance/corpus-layout-release-resources.yaml)
defines membership for a prepared model. The [layout selector](selection.py) associates each
supported declaration with its definition.
The [Semantic Area Layout](../../../contracts/continuous-assurance/semantic-area-layout-labels.yaml)
defines area membership and the grammar for model, profile, template, and instance
Markdown, including shared field declarations, directed predicate labels, and
optional Facet-kind display names. The unreleased product supports only the
current distributed definition of each family.
Each layout MUST validate against its declared schema and
the closed operations in the
[layout definition language](../../../contracts/continuous-assurance/schemas/layout-definition.schema.yaml).
Descriptions explain operations; readers MUST NOT interpret prose as an operation.
Selection from captured entrypoint metadata MUST follow the
[Source Layout Contract Versions](../../../product/design/versioning-specification.md#source-layout-contract-versions).
The workspace layout reads source declarations and an optional evidence catalogue under the
[lifecycle contract](../../../contracts/continuous-assurance/model-lifecycle.md). Authoring can
inspect members without a recorded pass. Selection rejects unsupported
versions with
`layout.version-unsupported` before member inspection. The diagnostic names
the supported versions without prescribing a migration target. Conformance
to another layout requires its source representation, not merely a changed
version field.

Capture capacity failures retain `layout.input-limit-exceeded` in structural
results. The located-diagnostic adapter restores `corpus.input-limit-exceeded`
for compiler and application consumers, preserving the source location and
preventing a partial inventory from appearing complete.

Heading selection groups normalized titles by the nearest owning heading once
per grammar rule. Reusing those groups preserves document order, binding counts,
and ambiguous-selection diagnostics without rescanning all headings per owner.

Readers MUST enforce these structural rules:

1. Evaluate each `children` list against immediate directory entries. Match
   basenames with the declared path variables, retain their captures, and
   require exactly one matching rule per consumed entry. Enforce the declared
   file type, cardinality, unmatched-entry policy, and symlink boundary.
   Apply the tree's `ignore_basenames` globs at every depth before matching;
   excluded directories are not traversed and excluded entries are not counted.
   Count matched entries before checking their file type or path, so a rejected
   entry does not also appear missing. Ambiguous matches prevent cardinality
   checks for their affected rules; independent checks continue.
   A `role` classifies a member's purpose; an optional `entity` identifies the
   represented unit. Every used role and entity MUST have an inventory entry.
2. In the current Corpus Layout, `model/` contains its context, source declarations,
   optional evidence catalogue, and Perspective directories. Each Perspective contains at least one Facet-kind directory;
   each kind directory contains at least one subject Markdown file. Authors
   create the directory with its first subject and remove it with its last.
   Files directly inside a Perspective and deeper organizational directories
   are invalid unless the selected layout explicitly permits them.
   Keep supporting files outside `model/` when the layout admits only Facet Markdown.
   The [context convention](../../../contracts/continuous-assurance/corpus-markdown-convention.md#documents-and-selected-context)
   explains when the context must declare an empty `documents` collection.
3. Read YAML members through their own `schema` declarations. The layout MUST
   NOT duplicate their field structures. Rego and explanatory assets marked
   `opaque` are classified but not interpreted by the layout reader.
4. Select Markdown headings by declared level and normalized name.
   `within` selects descendants of each heading matched by an earlier rule.
   If selected owners nest, assign each descendant to its nearest selected owner.
   Quoted and list-local headings MUST NOT change structural ancestry.
   `for_each` evaluates once per earlier record; `title_from` obtains the
   heading name from that record. It does not imply heading containment.
   Output MUST retain the source-row binding for `for_each` selections.
   Section records retain direct body text with its original line endings,
   trimming surrounding whitespace, and `heading_line`; `parent`
   identifies the containing structural heading's line, including non-emitting
   anchors. Table row `line` identifies the row and `heading_line` its owner.
5. Decode only declared tables, sections, and adjacent declaration comments.
   Enforce column ordering, allowed values, required attributes, cardinality,
   and uniqueness where specified. Table labels map to stable output fields;
   instance field meaning remains governed by the selected Semantic Area.
   An optional table MUST declare identifying columns so an incomplete header
   is rejected rather than treated as explanatory content. Each alias group
   applies as a whole. Scoped `unmatched_descendants: reject` rejects nested
   declarations without rejecting explanatory headings elsewhere.

Definition validation MUST fail before source inspection for unsupported
operations, undeclared names, impossible bounds, or inconsistent rule
references. Source inspection MUST aggregate independent failures and retain
usable siblings. An unusable root or unreadable directory stops its subtree;
an invalid table structure stops that table, and an invalid value stops its
row. Records accompanying diagnostics are inspection results, not qualified
domain declarations. Diagnostics MUST identify the source path and, for
Markdown, the rule and original line.

Output field declarations MUST NOT shadow section metadata. `unique_by` names
declared scalar output fields or section metadata; `title_from` names a string
output of its earlier rule. `allowed` contains decoded values of the decoder's
type. Caller-supplied grammars MUST pass the same operation and reference checks
as grammars embedded in a layout, before reading any member. A combined read
uses one Semantic Area Layout version; the caller supplies its Facet grammar.

Before interpreting Facet or profile declarations, Semantic Area consumers MUST
also check the selected layout against their decoder contract. The Facet decoder
uses the `facet`, `aspects`, `fields`, `evidence`, and `relationships` rule IDs,
their entity and ownership roles, and the typed output fields of claim rows.
Profile binding likewise depends on template rule roles and declared attribute
outputs. An incompatible definition raises `LayoutDefinitionError` before
document interpretation; it must not become an authored-content diagnostic.
Installed-area acquisition and reusable-package validation translate this
failure to `ToolingConfigurationError`, so commands report an unusable
installation with exit status 2. Direct layout calls retain `LayoutDefinitionError`.
Source heading levels, labels, and attribute names remain configurable when
they preserve those outputs. Generic layout inspection remains independent of
these semantic consumer requirements.

`continuous_assurance.source_layouts` owns this reusable structural reader.
It MUST consume the shared Markdown syntax and support already-normalized
documents without acquiring source files again. Semantic interpretation,
reference integrity, graph compilation, policy evaluation, and publication
remain with their existing consumers. The standalone filesystem convenience
reader requires inputs to remain unchanged during inspection and reading;
production capture ownership remains with the source loaders.

Qualification MUST exercise layout changes with unchanged reader code:
directory depth, names and extensions, counts, heading levels, table labels,
attributes, and entity categories. For each change, compare accepted sources,
rejected sources, diagnostics, and emitted records. Supporting a new kind
through existing declarations MUST NOT require a new layout grammar.

## Entrypoint Selection

Sources MUST declare `layout_version`: `corpus-context.yaml` selects the Corpus
Layout and a Semantic Area's `manifest.yaml` selects the Semantic Area Layout.
A manifest's `version` identifies the area's semantic release. A source loader
locates and captures the entrypoint before layout selection. The entrypoint's
own `schema` identifies the layout family; `layout_version` MUST equal the
selected definition's `version`. The layout's top-level `schema` validates the
definition itself, not the entrypoint.

Standalone callers MUST also supply layout inputs explicitly. A `SystemContext`
requires a Corpus Layout; model interpretation requires a Semantic Area Layout
or an explicit `tooling_root` from which to load it. Template decoding receives
both the model's selected layout and a supplied Corpus Layout. These library
interfaces MUST NOT locate external contracts through their own source paths.
A root application may choose a default tooling resource root beside its
software resources and pass that root or the selected layouts to the libraries.
