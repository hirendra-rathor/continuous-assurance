# Corpus Markdown Convention

Use this contract to write populated Facet files and their system context under
a selected Semantic Area release. The release supplies the Semantic Model,
Representation Profile, and Facet templates that name the permitted kinds,
predicates, fields, and knowledge requirements. Apply their local constraints
with the shared Markdown and context rules below.

Corpus Layout supplies the enclosing directory and context boundary; Semantic
Area Layout supplies the Markdown grammar. Changing named definitions through
that grammar does not require parser changes.

## Using A Facet Template

Select the template bound to the required Facet kind in the area's profile.
If the manifest binds a shared profile, use its selected H3 sections after the
local fields of each Aspect. Include Evidence for each Aspect and add the
Facet-level relationships table from the representation conventions when recording
claims. Replace the template's subject title and content placeholders, applying the descriptions
and constraints attached to its headings. Retain required Aspects and fields;
omit optional ones only when the model's applicability rules permit it. Remove
the declaration comments from the populated file: an instance cannot redefine
its governing contract. Use the [Perspective authoring procedure](authoring/perspective/main.md)
to place the file and record its context.

If the selected definitions cannot express the supported knowledge, return
that limitation to the area maintainer. Use the
[Semantic Area authoring guide](authoring/semantic-area/main.md) only when
defining or revising the reusable model, profile, or templates.

## Profile-supplied Constraints

A self-contained profile keeps declaration comments in the local Facet template. With shared
fields, the local template declares its Aspects
and local fields. The shared profile declares the fields selected by the
area's manifest. Each declaration describes what its Aspect or field asserts
and supplies the applicable constraints below.

| Attribute | Meaning |
| --- | --- |
| `Required` | Whether this Aspect is required in every applicable Facet, or this field is required when its containing Aspect or section is present. The model's applicability rules still govern Aspect omission. |
| `EmptyEvidence` | Whether the structural reader accepts an empty evidence collection. Self-contained templates declare this on each local Aspect heading. Shared profiles declare it on the shared Evidence heading. Each Aspect still requires an Evidence heading and must meet the area's support and qualification requirements. |
| `Type` | The declared field value type: `string`, `strings`, `boolean`, `booleans`, `reference`, `references`, or `records`, encoded as described in [Aspect Content](#aspect-content), or `object` for a Markdown account with declared child sections. |
| `Target` | The permitted reference target kind. `None.` means this is not a reference field. |
| `Values` | The model-owned closed string value set, or `None.` when no closed set applies. It does not authorize a second vocabulary in the profile. |
| `Content` | The permitted encoding of an object's optional direct collection: `strings`, `booleans`, `references`, or `records`. |
| `Column.<name>.<attribute>` | A constraint on a named scalar table column. Columns default to required and use the same `Required`, `Target`, `Values`, and `Minimum` rules as fields. |
| `Minimum` | Minimum decoded string length or collection size, defaulting to zero. Use it only for an actual length or count requirement. Object sections do not accept it. |

Reference targets name a context node kind or a qualified Facet or Aspect Kind.
`aspect` permits any registered Aspect but still requires an Aspect target;
`facet` alone is invalid. References must resolve within the declared
Perspective dependency boundary.

Requiredness concerns presence. An omitted optional field differs from a
present empty field. A string may be empty when its minimum is zero, including
the default, provided it satisfies any declared closed value set. A collection
must satisfy its minimum size even when the empty-collection notation is used.
Objects may have empty prose or no children; their child declarations and
semantic policies establish their content obligations. Evidence and support-gap
rules inspect actual content, not character counts or empty headings.

## Documents And Selected Context

Corpus documents are UTF-8 CommonMark with pipe tables. A leading UTF-8 byte-order
mark is accepted as an encoding signature and excluded from Markdown parsing;
captured text and source coordinates retain it. A selected system root
and its metadata establish the system namespace, Modeled System, Perspectives,
selected Semantic Area releases, dependencies, and evidence-source records.
The root contains the Perspective directories and may be nested within a
repository. `corpus-context.yaml` is its entrypoint. The
[workspace contract](model-workspace.md) places it under `model/` in the selected
model. A directory outside a selected root does not become a Perspective merely
because its name matches an area.

Facet files use this layout relative to their selected system root:

```text
<area-name>/<facet-kind-name>/<subject>.md
```

The first directory identifies a Perspective and matches its Semantic Area
name. The second identifies a Facet kind registered in that area. Each subject
file contains one Facet and all its Aspects. Several files may share a kind.
The area name, Facet-kind name, Aspect-kind name, and subject stem use lowercase
slugs: words separated by hyphens. The subject stem excludes `.md`.

Metadata, navigation, and supporting documents are selected with roles outside
the Facet grammar. Unknown directories or documents in a selected modeling
position produce diagnostics; they must not silently disappear. Supply metadata
using [Context Metadata](#context-metadata).

When only Facet Markdown is allowed, keep supplemental material outside the model content tree.
The [context schema](schemas/corpus-context.schema.yaml) determines whether the `documents`
collection is required. Use `documents: []` when required. Lifecycle preparation omits the
optional collection, which must be empty if supplied.

## Structural Names

Table-column labels may be plain text or one Markdown code span. Read a code
span's text before matching the label. Match structural heading names and
table-column labels by trimming surrounding whitespace, converting ASCII
uppercase letters to lowercase, and replacing each
run of spaces or tabs with one hyphen. Preserve other characters. Normalize
both authored names and the names supplied by selected definitions for
comparison. The selected definitions must be unambiguous under this rule.

For example, `Responsibility Allocation` and `responsibility-allocation` both
identify `responsibility-allocation`. `Relationships` and `relationships` both
identify the reserved Relationships section. Unknown names and duplicates
within the same structural scope produce diagnostics after normalization.

Retain the authored spelling in captured source and compiled heading metadata.
A reader may display lowercase structural names in sentence case by replacing
hyphens with spaces and capitalizing the first letter, such as
`scope-and-conditions` becoming “Scope and conditions”. This presentation does
not change identities, content keys, source locations, or reference fragments.
Other authored spelling, including acronyms, remains intact. Paths, qualified
identities, field values, and headings within field content keep their own
meaning; this matching rule does not rewrite them. Reference fragments use the
canonical normalized names.

## Identity And Ownership

Identities are qualified addresses derived from the selected context and the
authored structure. An Aspect kind name is the final component of its kind
identity: `boundary` in `architecture:subsystem:boundary`, for example.

| Entity or definition | Identity form |
| --- | --- |
| Semantic Area | `area:<area-name>` |
| Facet Kind | `<area-name>:<facet-kind-name>` |
| Aspect Kind | `<area-name>:<facet-kind-name>:<aspect-kind-name>` |
| Perspective | `<system-namespace>:<area-name>` |
| Facet | `<perspective-id>:<facet-kind-name>/<subject>` |
| Aspect | `<facet-id>:<aspect-kind-name>` |
| Relationship Claim | `<facet-id>:relationships/<key>` |

A system namespace identifies one Modeled System across the selected
repositories. Namespace assignment prevents collisions. A Facet is owned by
the Perspective supplied by its path; an Aspect is owned by its containing
Facet. Their kinds must agree with that ownership and the selected Semantic
Model. The name `relationships` is reserved for claim identities and
cannot name an Aspect kind.

For namespace `queue-system`, file `architecture/subsystem/queue.md` produces
Facet `queue-system:architecture:subsystem/queue`, with kind
`architecture:subsystem` and owner `queue-system:architecture`. Its `boundary`
Aspect has identity `queue-system:architecture:subsystem/queue:boundary`.

Changing a namespace, Perspective directory, Facet-kind directory, subject
stem, or normalized Aspect-kind name changes the corresponding addresses.
Moving the whole system root without changing that context or relative
structure preserves them. Editing the Facet's H1 title or changing heading
capitalization without changing its normalized name also preserves them.
Duplicate addresses are invalid even when contents match.
References to changed addresses require corresponding updates; the compiler
does not infer aliases from similar names.

Area predicates and value sets use `<area-name>:<name>`. Other context
identities use `<namespace>:<name>`, such as `demo:queue-system` or
`repo:example`. The name after the colon may contain slash-separated slugs.
Governing versions remain separate from identity.

## Headings And Aspect Declarations

A Facet file has exactly one document-level H1, at its start. Its text supplies
the human-readable Facet title. Each document-level H2
names a registered Aspect kind and declares one Aspect, except the reserved
`Relationships` heading. A Facet has at most one Aspect of each kind; the
Semantic Model determines which kinds are required.

Each direct H3 beneath an Aspect names a profile-declared field or the reserved
`Evidence` field. A field extends to the next document-level heading of the
same or higher level. An `object` field may own declared child sections at the
immediately next heading level, stopping at H6. Other field types cannot own
headings. Fenced code is opaque, including Markdown-looking text inside it.

Authored headings supply labels under the [structural-name presentation
rules](#structural-names). Changing their capitalization does not change the
normalized identity. Child sections remain within their Aspect; they do not
introduce additional Aspects or Relationship Claims.

An Aspect's content is an object with profile-declared fields. A table becomes
an array of row objects with scalar column values; rows have no independent
Aspect identity. Rationale, explanation, and qualifications use declared fields
with their own types and requiredness. `Evidence` is reserved for supporting
Source References and cannot also name a content field.

Every semantic passage belongs to a field, evidence, or a Relationship Claim.
Unowned preambles, unknown structural headings, duplicate fields, and content
outside an assigned region produce diagnostics.

## Aspect Content

The profile supplies each field's type and requiredness, preserving the model's
permitted knowledge states. Headings match declared names through structural normalization.
Use these Markdown representations for the declared field types:

| Declared value | Markdown representation |
| --- | --- |
| String | Paragraphs and optional fenced code form one Markdown string. Exclude the identifying heading and surrounding blank lines; preserve internal paragraph breaks and spacing. |
| Boolean | Plain `true` or `false`, decoded only in a boolean field. The same text in a string field remains a string. |
| Typed reference | One Markdown link. |
| Simple-value collection | One ordered or bullet list, with one string, boolean, or typed reference per item in authored order. The profile declares one item type for the collection. |
| Record collection | One pipe table. Each data row supplies one object whose scalar columns and types are declared by the profile. |
| Empty collection | The complete field body is `None.`, decoded as an empty array. A record table with no data rows also supplies an empty array. |
| Object | Introductory text, optionally one declared table or list, then declared child headings. Only headings recurse; prose must precede collections and children. |
| Evidence | Source-reference links, one per list item. `No evidence supplied.` records an empty evidence array. |

Each simple-value list item contains one paragraph and may wrap across lines.
Remove its marker and continuation indentation; retain inline Markdown in a
string item. Nested lists, multiple paragraphs, headings, tables, and block
quotes or code blocks are invalid inside these items. A string item containing
`None.` is literal text. Prose outside the list is not another item.

For a record collection, match column labels to the profile's declared column names
through structural normalization. Decode each cell as its declared string,
boolean, or typed reference; cells cannot contain collections or further record
objects. Preserve row order. Unknown or duplicate columns, blank cells, and
rows with the wrong number of cells produce diagnostics. An optional field may
be omitted by omitting its column for the whole table. Required fields must
have columns and values in every row.

For example, a `responsibilities` field can contain records with `Responsibility`,
`Required Outcome`, `Selected or Required By`, and `Source Support` columns.
The [queue template](examples/corpus/semantic-areas/architecture/representation-profile/subsystem-record.template.md)
illustrates this structure. Its template comments declare each column's scalar
type. A string leaf cannot contain a table or list.

Omission, an empty collection, unknown knowledge, and not-applicable knowledge
remain distinct. The model determines what an empty collection means for its
field and how qualifications express gaps. The front end must not substitute
a missing value, coerce a string into another type, or reinterpret content to
make it valid. Field types are required interpretation inputs.

Escape literal pipes as `\|` within content-table cells. A list-like prefix in
a table cell remains inline text. Reference-like or colon-prefixed continuation
lines remain prose when they do not begin a new Markdown block. Ordinary inline
links, emphasis, and code remain string content.

### Nested Fields

Only headings introduce recursive content. A child follows its immediately
shallower parent without skipping a level; returning to an earlier level closes
intervening sections. Nesting stops at H6. Sibling names must remain unique
after normalization, and names beginning with `_` are reserved. Scalar and
collection fields cannot own child headings.

An object may contain introductory paragraphs and fenced code, followed by one
collection permitted by its `Content` constraint, then declared child sections.
No prose follows the collection in the same direct body. Multiple collections,
or a table together with a list, require separate declared child headings.
`Content` permits a collection without requiring one. A collection that must
be present has its own named child section with a collection type and
`Required: true`. Column requiredness concerns the columns of a supplied table,
not the presence of that table.

In an object with `Content`, a direct body consisting only of `None.` supplies
an empty collection and empty prose. Omitting the collection leaves it absent.
`None.` remains literal text in a string.

The placeholder `{{source_account_title}}` permits one authored title at its
specifically declared position under an object. Fixed sibling names are
reserved at that position; choose a different title for a source account with
a colliding name. Replace the placeholder in the instance and supply at most
one sibling that does not match a fixed name. It permits no arbitrary fields
elsewhere. Sections remain optional unless the governing contract requires them.

### Unsupported Content

Blockquotes, raw HTML, embedded images, thematic breaks, indented code,
definition lists, task lists, footnotes, and link-definition blocks are
unsupported in corpus field content. Use inline image links and fenced code
where applicable. Unsupported structures produce located diagnostics rather
than being silently flattened or discarded. Numeric and null fields have no
accepted Markdown encoding. Extending
these encodings requires a concrete model use and corresponding contract and
validation changes.

## References, Relationships, And Evidence

Within a typed reference, `#boundary` addresses the `boundary` Aspect in the
same Facet. Use `corpus:/` followed by a Facet file path to address another
Facet within the selected system root, as in
`[Queue](corpus:/architecture/subsystem/queue.md)`. Add the Aspect-kind fragment
to address one of its Aspects:
`[Admission](corpus:/architecture/subsystem/queue.md#responsibility-allocation)`.

Resolve the path after `corpus:/` from the selected system root of the authored
document. It must follow the Facet file layout and identify a file within that
root. The same path therefore has the same meaning from every Facet in that
root. Use `corpus:<qualified-identity>` for context records or targets in other
selected roots and declared dependencies, as in
`[Design](corpus:demo:evidence/design)`. These forms define typed corpus
references; ordinary file-relative links remain Markdown navigation.

A typed content reference does not declare a separate Relationship Claim.
Links within string content remain content; proximity to an assertion does not
make them typed references or evidence. An Aspect's
canonical fragment is its normalized kind name. Corpus renderers resolve
`corpus:` destinations to navigation URLs and provide matching Aspect anchors.

Only the reserved H2 `Relationships` region declares separate Relationship
Claims. It contains one table with these columns in this order:

```markdown
## Relationships

| Key | Source | Predicate | Target | Conditions | Evidence |
| --- | --- | --- | --- | --- | --- |
| governs-admission | [Capacity choice](#choice) | architecture:governs | [Admission](corpus:/architecture/subsystem/queue.md#responsibility-allocation) | None. | [Fictional design assumption](corpus:demo:evidence/design) |
```

In `architecture/decision/queue-capacity.md`, this row states that the Choice
governs the queue Facet's Responsibility Allocation Aspect for admission.
`Source` and `Target` each contain one reference link; `Predicate` is the
registered qualified name of the relationship from source to target.
`Key` is a lowercase slug, unique among the
Facet's claims, and expands under its reserved `relationships/`
namespace. Reordering rows preserves their claim identities; changing a key
changes its claim identity. Every data row declares one claim, and malformed
rows produce diagnostics. An empty table declares no claims.
`Conditions` containing `None.` means unconditional applicability. The
encoding of nonempty condition collections is unsupported.
`Evidence` cells contain source-reference links separated by spaces, or
`No evidence supplied.` for an empty evidence array.
Structural cells (`Key`, `Predicate`, and `Conditions`) accept plain text or
one code span. The empty-evidence marker in a cell follows the same rule.
String content retains its authored Markdown; this rule does not unwrap it.

The optional `Context` column follows `Target`, before `Conditions`. Its
nonblank Markdown explains the relationship's meaning, extent, rationale, or
limitations and is preserved on the claim. Omitting the column means no context
was supplied. Context does not replace explicit evidence or turn a qualified
predicate into an unqualified one; it supplies the explanation needed to
interpret the assertion.

For a predicate registered on whole Facets, authors may omit the entire
`Source` column. The containing Facet then supplies the source identity and
undergoes the same endpoint-kind checks as an explicit reference. A blank
Source cell does not select this default. Aspect sources always require an
explicit reference. For example, the State Management
`stores` predicate permits:

```markdown
## Relationships

| Key | Predicate | Target | Context | Conditions | Evidence |
| --- | --- | --- | --- | --- | --- |
| stores-checkpoint | state-management:stores | [Checkpoint](corpus:/state-management/state-elements/checkpoint.md) | Retains the committed checkpoint; storage does not confer transition authority. | None. | [Checkpoint storage evidence](corpus:demo:evidence/checkpoint-storage) |
```

The example requires a selected Source Reference named
`demo:evidence/checkpoint-storage` supporting the storage claim, as required by
the State Management model. Whole-Facet predicates relate the modeled subjects,
not every assertion inside their files.
An author must select narrower Aspect endpoints when those express the claim
more faithfully. Neither a nested heading named Relationships nor ordinary
table columns declare claims outside the reserved H2 region.

Evidence names Source Reference records identifying the material consulted and
its local-file basis or immutable revision. It is explicit for each Aspect or
claim and is not inherited from adjacent sections. Empty evidence is accepted only when the governing
model permits that knowledge state. A source span identifies where a statement
was authored; it does not establish supporting evidence for the statement.

Containment, `models`, `applies`, `provides-source-for`, `grounded-by`, and
declared dependency edges are derived from structural declarations and selected
context. Ordinary links create no dependencies, inverse Claims, or authored
navigation rollups.

## Context Metadata

At the selected system root, `corpus-context.yaml` identifies the Corpus, namespace, Modeled
System, and selected layout. When the layout requires a package reference, the context records
the selected modeler’s `id` and `revision`. A reader checks the available package against that
selection. Each Perspective has an `id`, `system`,
`semantic_area`, `version` and explicit `depends_on` entries. The [context schema](schemas/corpus-context.schema.yaml) defines the
permitted fields.

For a prepared lifecycle model, `model/source.yaml` binds the source Repository and
`model/source-references.yaml` holds the
[evidence anchors](model-lifecycle.md#captured-metadata). A local anchor names a Repository, a
relative path and an optional line range. An immutable anchor records a URI and revision. The
source of a claim remains the file in which its declaration was captured.

Additional context kinds require registration in the selected Semantic Area.
The Perspective's system and area must agree with its derived identity.
`version` selects the governing Semantic Area release and is the Perspective's
only version field. `depends_on` contains unique `{target}` records directed
from consumer to dependency, with an empty list when there are none. These
records contain no `accepts` range or revision selector; the supplied model
basis fixes the selected dependencies. Dependencies must resolve within that
selection, whether it contains local candidates or published corpus inputs. Each
Perspective uses its selected area release throughout.

For a prepared workspace, copy the selected package's `id` and integer `revision`
from `modeler.yaml` into the context’s `modeler` mapping, following the
[package-reference contract](modeler-package.md#corpus-context-reference).
An existing modeler-aware context governs package selection; an invocation
must agree with it. Neither corpus context nor area manifest contains
`tooling_version` or another software compatibility requirement.

A knowledge edit under the same governing area retains the Perspective's area
release. An area upgrade records the release against which the whole applicable
Corpus was reviewed, under the [versioning rules](../../product/design/versioning-specification.md#partial-maintenance-and-area-upgrades).

### Shared Perspectives Across Roots

Each selected corpus identity has one context that declares its member set.
Roots in different repositories may share a namespace and Modeled System.
Use distinct corpus identities for those contexts, declare shared context
objects once, and include each participating repository in the Modeled System.
Declare each shared Perspective in one context, even when other roots supply
some of its Facets. A change to those Facets requires the operator to consider
the whole Perspective and reconcile affected knowledge. The complete captured
member set identifies the scopes to check; file placement creates no separate
version or acceptance boundary.
