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

The explorer MUST confine area files to their owner and reject redirection of
shared files. It uses shared Markdown syntax facts for optional metadata and
shared Mermaid and article renderers with area-scoped reading links.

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

1. **Shared interpretation.** The explorer MUST use the same definition reader
   as validation and compilation. It MUST NOT parse model prose, discover corpus
   instances or import the former Concept Register parser. Local definitions
   belong to `repo:semantic-areas` with `source: local-files`, independently
   of corpus commits.
2. **Package and model releases.** Installed and explicitly supplied packages
   MUST meet the [workspace compatibility requirements](../../../../design/workspace-snapshots.md#select-and-capture).
   The catalog MUST identify the supplied package and releases independently of
   model validation and report missing or mismatched resources. Corpus reading
   uses the [recorded governing releases](../../../../../../product/design/architecture-specification.md#corpus-source-loader).
3. **Discovery and order.** The explorer MUST provide routes for every
   discovered area and no others. It uses `semantic-sources.yaml` solely for
   [navigation order](../../../../design/corpus-reading.md#model-and-perspective-navigation).
   An unreadable manifest supplies diagnostics but no identity. A known area
   MUST retain its card and diagnostics if its definition fails. The explorer
   MUST NOT derive a path from the area ID.
4. **Catalog lifetime.** The catalog MUST retain the result of first use until
   restart, including acquisition failures. Independent areas MUST remain
   usable. Tooling and area files stay fixed. Repairs or edits to definitions or
   schemas require a restart. Model Reload leaves the catalog unchanged.
5. **Shared presentation.** The explorer MUST apply
   [sentence case](../../../../design/corpus-reading.md#model-and-perspective-navigation)
   even to nested fields and table columns. The exchange preserves authored
   labels, IDs, names and locations. Node details MUST carry each kind structure
   once. The area page and inspector share a renderer.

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

The [component diagram](component-design.mmd) identifies the boundaries for
these checks.

1. **Definitions.** Tests MUST cover real maintained definitions, captured
   bytes, field order, version rejection and independent failures. They MUST
   verify HTTP schemas, graph identities, availability and parser isolation.
2. **Navigation.** Node tests MUST cover visibility and focus. Chrome tests
   without a corpus MUST cover keyboard and row selection, responsive
   disclosure, new tabs, escaping, diagnostic locations and graph controls.
3. **Explanations.** Tests MUST cover discovery in all six areas, malformed or
   missing metadata, unsafe paths, symlinks, anchors and retained bytes. Browser
   tests MUST use real diagrams for canvas interaction, source navigation,
   return, direct links and recovery after rendering failure.
