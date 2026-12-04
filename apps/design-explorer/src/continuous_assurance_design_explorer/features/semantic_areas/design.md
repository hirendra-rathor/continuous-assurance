# Semantic Area Explorer Requirements

The explorer presents configured reusable Semantic Area definitions without
requiring an Assurance Corpus. These detailed-design requirements specialize the
[definition exchange](../../../../../../contracts/continuous-assurance/corpus-interfaces.md#semantic-area-definition-exchange).
It shows purpose, competency questions, governing versions and dependencies,
Facet and Aspect kinds, nested fields, predicate constraints, and source
explanations. A link between kinds describes a permitted structure or predicate;
it does not assert a relationship between system instances.

## Vocabulary And Entry Points

The header and catalog use **Design vocabulary**. It explains that the
design graph contains concrete topics and relationships, while this reference
defines their permitted kinds and meanings. A Perspective applies a Semantic
Area to a system; topics and sections correspond to stored Facets and Aspects.
The topic definitions heading introduces the formal names at every screen size. Navigation, counts, and
headings use **topic** and **section** throughout the vocabulary. The catalog
retains the selected modeler and revision. Readers select **Open definition graph**
to explore permitted types and relationships on the **Design graph vocabulary** page.

## Definition Reading

Area pages begin with purpose and scope, followed by disclosures for competency
questions, governing dependencies, and source explanations. Beneath this
overview, a left outline selects a Facet kind and links to its Aspect sections
in the central article. The article presents the Facet boundary, Aspect
definitions, field structures, and permitted outgoing relationships. On narrow
screens, the outline sits above the article. The reading view omits document
paths and line numbers.

The `facet` and `aspect` query values identify reading locations by kind ID.
An Aspect-only link selects its owning Facet. Visiting another tab preserves an
overview URL until the reader explicitly selects a kind; equivalent URL encodings
do not create another history entry. The Graphs tab retains its selected graph
or explanation article while the reader browses definitions.
Browser history restores selection and reading position; switching Facets or
visiting the Graphs and Models tabs retains opened fields for each Facet.
An unavailable kind produces a local diagnostic and a usable default selection.
Local relationship links navigate within the reader. Explicit explorer actions,
external kinds, and governing dependencies open the explorer in a new tab.

Field structures show field summaries first; opening a field reveals its
description and the summaries of its immediate children. Types and requiredness are separated by
commas. Object summaries retain a contained collection type, such as
`object of strings, required`, unless a displayed table already conveys records.
Tables use the authored column names as headers, with each column's
type, requiredness, and other constraints in the cell beneath it. Wide tables
scroll horizontally. Each Aspect provides **Expand all** and **Collapse all**
controls for its fields, including nested objects. The article also supplies
controls to expand or collapse fields across all its Aspects. The same field
presentation and per-Aspect controls are available in the explorer inspector.
The article and explorer also share predicate constraint labels and values so
the same permitted relationship reads consistently in both views. A predicate
with several permitted endpoint kinds appears in each applicable source Facet
and lists all alternatives. The definition graph shows each permitted source
and target combination under the same predicate identity; those links do not
assert multiple claims in a populated corpus.

## Explorer Graph And Derived Connections

The catalog links each area to its definition and offers one entry to the full
explorer. The list on the left lets readers choose one or more areas. Clicking
anywhere in a row or pressing Space on its checkbox toggles that area. Checking
an area shows its definitions in the graph and opens its details in the inspector.
Unchecking it clears the inspector if it was showing that area. Other areas stay
checked, and their relationships can still show definitions from unchecked areas
as context. The empty canvas points readers to the list, and unavailable definitions
retain a visible warning. An area link can still open its graph directly. Selecting a kind
highlights its incident relationships. The area inspector shows Facet and
Aspect definitions inline. Each governing dependency links its area identity
and accepted version together.

The area frame represents its model on the canvas. Facet Kind frames contain
their Aspect Kind nodes. Area dependencies connect area boundaries, whole-Facet
predicates connect Facet boundaries, and Aspect predicates retain their original
endpoints. Selecting a dependency explains which area release is required.
Selecting a predicate explains the relationship that topics or sections can have.
Selecting a container inspects its definition, while each Facet's
disclosure control hides or reveals its Aspect kinds. Following an inspector
link to an Aspect reveals it inside its collapsed Facet.

When the controls or inspector sit beside the graph, readers can resize that
pane by dragging its divider or using the arrow keys. Space released by one pane
is available to the other, up to the limit that leaves room for the graph.
Double-clicking a divider or pressing Enter while it has focus restores that
pane's responsive default. On narrow screens the inspector moves below the graph,
and on phones all three panes stack.

When a Facet is collapsed, the browser projects its hidden Aspect endpoints onto
that Facet's boundary. Dashed connections marked as derived group definitions
with the same predicate and directed endpoints. Their inspector lists the
original definitions and can expand the relevant Facets. A derived connection
does not introduce a whole-Facet predicate or a system Relationship Claim.
Internal summaries occupy selectable rows inside the collapsed Facet, with no
loop crossing its header. Definition counts include hidden Aspect kinds.
Aspect dragging stays inside its owning Facet, while external endpoints stay
inside their context region. Automatic layout preserves these positions; the
Relayout command restores authored order.

## Explanation graphs

The **Graphs** tab presents the area's authored explanation diagrams, with
the shared topology and Facet map, then local Facet and Aspect traceability,
followed by the remaining views sorted by display title. The tab is the entry
point; Area definition contains no
duplicate graph list or automatically inferred related-graph links.

The catalog discovers `.mmd` files beneath the area's `explanations/` directory
and the named `artifact-topology.mmd` and `facet-traceability.mmd` shared views
at `semantic-areas/`, when present. Shared files have one repository location
and appear in each area's catalog. Their graph IDs retain the `../` prefix
(for example, `../facet-traceability`); local IDs are relative to `explanations/`.
This keeps both views available when they share a filename and prevents links
from opening a substitute with a different scope.
An unlinked file remains available. A table row in `explanations/main.md` may
supply a title when its first cell links the graph; the second cell supplies
the question and later cells supply supporting links. The first such row wins.
Links in prose or other cells do not rename views. A nonempty authored title also
takes precedence for the common overview graphs. Without a usable title, those
graphs use their common labels and other graphs use readable filenames. The
catalog assigns each view to the overview or area-specific group and preserves
the common overview order independently of the title.
An unavailable index or diagram produces a local diagnostic and does not
remove independent views. Catalog diagnostics offer **Retry**, including when
no graphs could be read.

Selecting a graph updates the URL and renders it through the shared Mermaid
adapter and canvas. The canvas supplies selection, focus, pan, zoom, and node
dragging. The area page adds **Enlarge**, **Copy link**, and supporting-document
navigation. Selecting a linked node exposes its authored reading link; the
adapter removes raw SVG destinations and the area reader resolves local
targets in that package, the named shared explanations, or another configured
Semantic Area. A cross-area link opens the target's owning area. Links to other diagrams must name readable
catalog members; unavailable links produce diagnostics. These arrows remain
explanatory views of the area's Markdown and do not register predicates or
assert corpus relationships.

Following an explanation link opens a rendered Markdown article within the
Graphs tab. Heading fragments, browser history, and **Return to graph** preserve
reading context. Returning to the mounted graph retains its selection, viewport,
and manually arranged nodes. Switching graphs retains each graph's selection
and viewport; **Restore layout** resets the current graph's node arrangement.
Opening an article without a fragment starts at its reading panel, and returning
starts at the graph heading. Fragment navigation reuses the displayed article
without another request. Selecting the current tab or graph leaves history
unchanged; distinct destinations remain available through browser Back.
Switching area tabs preserves the definition's expanded fields and scroll
position. A direct graph URL selects the same area and diagram after reload.

`explanation_sources.py` captures files through `LocalFiles`, checks
that area files stay inside their owner and shared files do not redirect to
another path, and uses shared Markdown syntax facts for
optional presentation metadata. `explanation_graphs.py` composes the existing
Mermaid renderer and the shared article renderer with area-scoped reading links.
An article whose first heading has no display text uses its filename as the title.
Images retain readable alt text and use the same area-scoped destination rules as
links; an image inside a link supplies its alt text without resolving a separate
destination. Unsupported standalone images report a local diagnostic. If Markdown
nesting exceeds the shared parser's capacity or blocked HTML has no closing tag,
the article shows complete escaped captured source with a diagnostic and no
fragment anchors.
Successful reads are retained in the Design Explorer configuration; restart Design Explorer
after editing these local resources. Each uncached file acquisition starts its
own capture budget, so retrying an unreadable explanation cannot exhaust the
allowance for other requests. Rendering failures retain the captured
source and allow retry without discarding the graph list. The server reuses successful SVG
adaptation within one definition configuration for the same captured area, path, source, label and kind.
It resolves supporting links on each request so a previously unreadable target
can become available. While a graph request
is pending or has failed, the previous graph is hidden and **Copy link** is
disabled. The browser caches a graph only after the shared canvas mounts it
successfully; a failed mount hides the partial canvas and retries acquisition.

## Source and package boundaries

The Design Explorer feature MUST NOT parse model prose or discover corpus instances.
The shared `semantic_areas` service owns definition interpretation; the feature
adapts its results for presentation.

The packaged `semantic-sources.yaml` inventory lists
qualified area IDs in the [shared Design Explorer navigation order](../../../../design/corpus-reading.md#model-and-perspective-navigation).

The inventory does not supply labels, model paths, or semantic rules.
The model context records its compact or detailed modeler package and revision.
The running installation supplies definitions by default; `--modeler-root`
supplies an explicit package under the [workspace compatibility requirements](../../../../design/workspace-snapshots.md#select-and-capture).
The area catalog identifies the supplied package
and its releases, independently of model validation. Missing or mismatched
resources remain explicit. Corpus reading uses its recorded governing releases
under the [source-selection rules](../../../../../../product/design/architecture-specification.md#corpus-source-loader).
The inventory supplies navigation order for known IDs and does not restrict
discovery. Area page routes use the discovered area set,
so navigation preferences cannot expose an unselected area or hide a selected one.
An unreadable manifest has catalog diagnostics but cannot establish an area
identity for navigation. A discovered area with an unusable definition retains
its card and diagnostics, with no source path inferred from its ID.
`DesignExplorerConfig.definition_catalog` loads that set on first use
and retains the catalog in that configuration. A catalog with an acquisition
failure is retained with its diagnostics for the process lifetime; usable
independent areas remain available. Tooling and area files must remain unchanged
while Design Explorer runs. Restart Design Explorer after editing or repairing a definition
or schema. Reloading the model does not refresh these definitions.

`repository_sources` captures manifests and their members through `LocalFiles`.
`source_markdown` supplies syntax facts. The shared `semantic_areas` readers
assemble `ModelDefinition` with profile-backed `FieldDefinition` values and
return `SemanticAreaDefinition` through `SemanticAreaCatalog`. The same assembly
serves corpus validation and compilation. Local resources retain
`repo:semantic-areas` and `source: local-files`; they do not inherit a corpus commit.

The Design Explorer `definitions.py` adapter adds navigation links and availability.
Its catalog presents lowercase Aspect and field names in sentence case, including
nested fields and table columns. The shared definition exchange retains authored
labels; display formatting leaves IDs, field names, and source locations intact.
`graph.py` projects definitions into area, Facet-kind, and Aspect-kind nodes
with dependency, permitted-ownership, and predicate-definition links.
The graph carries kind structures once in node details. The browser uses those
details to assemble the area definition shown in the inspector.
`review_document.py` adapts that graph to the shared review transport. The
browser's common definition renderer supplies the area page and inspector.
The server does not import the former Concept Register parser.

## Interfaces and failure behavior

- `GET /api/semantic-areas/definitions` returns the shared
  [definition exchange](../../../../../../contracts/continuous-assurance/corpus-interfaces.md#semantic-area-definition-exchange).
  Optional `area_id` and `version` parameters select one governing release.
- `GET /api/design-explorer/semantic-areas` returns navigation metadata, definitions,
  and per-area availability.
- `GET /api/semantic-model/graph` returns the interactive definition graph.
- `GET /api/semantic-model/review-document` returns the same graph through the
  validated generic review interface.
- `GET /api/design-explorer/semantic-areas/graphs?area_id=<area>` returns the area's
  ordered explanation catalog, release, and diagnostics.
- `GET /api/design-explorer/semantic-areas/graph?area_id=<area>&graph_id=<graph>`
  returns one catalog member's shared Mermaid payload, captured source,
  supporting links, and any rendering diagnostic.
- `GET /api/design-explorer/semantic-areas/explanation?area_id=<area>&path=<path>`
  returns sanitized article HTML and heading anchors for an area-relative
  Markdown path. An optional `graph_id` retains the return location in links.

These application-local routes select only configured areas. A graph ID is its
path below `explanations/` without the `.mmd` extension. It must belong to the
catalog. Direct document requests can open Markdown within the selected area
and the shared field profile bound by its manifest. Each area also exposes four
shared articles (`../artifact-topology.md`, `../facet-traceability.md`,
`../README.md`, and `../discovery-and-review.md`). Links into another area
resolve through that area's configured package.

The [definition API contract](../../resources/semantic-area-definitions.openapi.yaml)
defines the shared exchange endpoint. An unavailable or different release
returns diagnostics and no replacement definition. Independent usable areas
remain available when another definition or its prerequisite fails.
Corpus preparation resolves governing definitions once and retains their
exchange in the consumer snapshot. Snapshot readers select from those prepared
definitions without parsing the captured files again or substituting current
local definitions. The explorer does not depend on Graph Access for standalone
navigation.

## Verification

The shared-service tests check real maintained definitions, captured-source
fidelity, nested field ordering, governing-version rejection, malformed
explanations, and independent failures. Design Explorer integration tests check HTTP
schemas, definition graph identities, availability, and exclusion of the old
parser from active imports. Node tests cover visibility and focus.
The Chrome smoke test covers row and keyboard selection, responsive definition
layout, navigation in a new tab, field disclosure and expansion controls,
diagnostic source locations, escaping, and graph controls with no corpus configured.
Explanation tests cover directory discovery across all six maintained areas,
missing metadata, unsafe paths and symlinks, retained input bytes, article
anchors, and failure recovery. The browser scenario uses real explanation
diagrams to verify shared-canvas interaction, source navigation and return,
direct links, responsive layout, and retry after a rendering failure.

The [component diagram](component-design.mmd) depicts the current implementation
of these definition and presentation requirements.
