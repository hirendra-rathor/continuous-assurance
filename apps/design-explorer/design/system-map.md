# Design Graph

The Design graph lets a reader discover the captured system's Perspectives,
Facet kinds, Facets, and Aspects and follow Relationship Claims across
Perspective boundaries. It uses the Semantic Area Explorer's frame controls,
palette, and graph viewport controls. Selecting a card opens its inspector.
The overview also has disclosure controls for Perspectives and Facet kinds.

## Discovery And Counts

Opening the map discovers all available Facets, Aspects, and incident
Relationship Claims through Graph Access. The adapter follows every query
continuation before returning the inventory. It reads Facet-kind and Aspect-kind
definitions retained in the qualified snapshot, using the same prepared
area releases as compilation and source validation. Each Perspective selects its governing
area version, with area-specific diagnostics when that release is unavailable.
Standalone definitions do not supply the denominator for a captured corpus.
Facet files follow captured path order and Aspects follow authored position,
even when relationships discover their endpoints before the inventory does.
The adapter retains the resulting overview for the immutable snapshot's lifetime
and returns isolated copies. Failed builds remain retryable.
Discovery uses compact node records. Map envelopes retain compact capture
provenance from the snapshot description and omit file inventories, including
the per-scope file lists used internally for content eligibility. Bounded child
pages reuse returned node records when composing map nodes.

Topic Connections opens Perspective frames and their Facet-kind groups, showing
every discovered Facet. Each Perspective includes a box for every defined Facet
kind, including kinds with zero discovered Facets. A reader can collapse each
kind independently to focus on other kinds. Readers inspect a Facet’s Aspects in its article. Returning to the overview restores the open groups. Kind boxes are presentation groups; corpus
ownership remains Perspective → Facet → Aspect. A discovered Facet remains
navigable when its definition is unavailable, with an unknown possible-aspect
count rather than a fabricated denominator.

Perspective and kind counts include their collapsed Facets. When all defined Aspects are loaded, a topic reports **Details loaded**. Otherwise
it reports the discovered and possible counts as details. Inspection retains
undiscovered kinds and their required or optional status. Successful discovery
metadata appears in **Loaded graph details**; incomplete discovery, unavailable
definitions, limits, and diagnostics remain visible without opening it.
Discovery establishes what the captured corpus contains, not whether its
specification is complete or whether every claim is true.

There is no initial Facet sample, canvas subject budget, or child-list window.
Relationship discovery follows every query continuation automatically.
Search filters the full discovered Facet-kind and Facet lists.
Graph Access still owns query safety and Perspective availability. Per-Perspective
qualifications distinguish incomplete inventory, unavailable definitions, and
incomplete relationship discovery. Incomplete inventory counts say “At least”;
unknown definitions display “?” as the denominator. Failed requests use the
existing error and Retry controls. Deterministic snapshot qualifications have
no Retry action because repeating discovery cannot change captured definitions
or query limits.
Unavailable Perspectives remain visible in the rail with their diagnostics and
any blocked dependency identities. Query availability does not supply separate
compilation or validation states; those remain in the snapshot's build report.

## Reading And Exploration

The system overview header links to **Open design graph**. Perspective, Facet, Aspect,
and connected readers offer **Show in design graph**. A map URL identifies its captured
snapshot and optional corpus focus. Opening a different subject reveals its
containing Facet, Facet-kind group, and Perspective, even if saved navigation
has hidden that subject. Reloading or returning to the saved selection preserves
collapsed groups, hidden Perspectives, and the viewport around that selection.
A focus absent from discovery receives a dedicated Graph Access lookup;
an unavailable or unknown subject produces a visible error instead of silently
opening the overview. When a reader follows a Facet article link to another Design Explorer reader in the same tab, **Return to origin** restores the selected subject or connection and its view.
Links to headings in the open article scroll within the inspector. Readers use
the view tabs and canvas controls to navigate the map.

Return state retains expansion, selection, revealed paths, Perspective visibility,
Facet-kind and Facet search text, and both viewports in snapshot-scoped session storage. The inventory
and claim contents are acquired from the snapshot API instead of copied into
browser storage. Writes coalesce after 200 ms of inactivity and flush on pointer
release, article navigation, and page exit. If the browser refuses storage, the
map removes the older record and shows a warning with Retry saving. The active map remains
usable; returning then reopens the URL's subject without claiming to restore the
exploration. Snapshot retirement follows the existing reader recovery behavior.

Subject details show ownership, discovery status, and source. In every view, selecting a Facet shows its captured article in the inspector. Readers
can read its Aspect headings, prose, and qualifications in place. The inspector
omits the article's reserved Relationships section because readers inspect
claims through the map's arrows. Claims between Aspects of the same Facet
appear under **Relationships within this topic** in its inspector. It also omits a separate Aspect-name list,
since the article already presents the Aspects.
An Aspect link centers its owning Facet and opens the original Aspect in the inspector.
Perspective and Facet-kind inspectors still offer searchable links to their children.

The open inspector requests the selected Facet's article from the snapshot's
Facet reader and reuses it when the map redraws the same selection. If the
request fails in transit, the reader can retry in place.

Readers inspect a connection's original claims by selecting its arrow in Selected connections.
Selecting a claim’s endpoint reveals and centers its subject while preserving the connection root. Inspector owner breadcrumbs inspect the owner without changing the
connected context.

The canvas places Perspectives in one horizontal row, ordered Domain
Specification, Architecture, Subsystem Design, Subsystem Interfaces, State
Management, and Verification. The map response carries this configured sequence
from Design Explorer's packaged `semantic-sources.yaml`, which also orders area
browsing. The canvas and Perspectives panel use the same ordering, placing
additional areas afterward even when definition navigation is unavailable.
Additional areas sort alphabetically by Semantic Area identifier; Perspectives
within the same area sort by Perspective identifier. Facet navigation follows
this Perspective order, including those fallback comparisons.
Each Perspective retains its enclosing rectangle and intact Facet-kind groups.
Perspectives with up to eight discovered Facets use one column of groups. From
nine Facets onward, Perspectives with multiple populated groups use two columns,
read left to right and then top to bottom. A Perspective with only one populated
group stays in one column, including its empty kind boxes. The cutoff keeps small
inventories narrow while reducing vertical length for larger inventories without
splitting a Facet-kind group.

Column count uses the full discovered Facet inventory, including collapsed
content, and does not change with disclosure or Perspective visibility. Each row
accommodates its taller group, keeping each Facet inside its kind group. Perspective widths reserve only their chosen columns and normal spacing.
Hidden Perspectives retain their horizontal space, so neighboring frames do not shift
when visibility or expansion changes. Saved positions from an older layout are
discarded.

The canvas preserves its viewport on disclosure and retains Perspective anchors.
Centering a subject includes its full width, so its Facet-kind columns and the
Perspective disclosure control remain visible. The overview draws no relationship
or dependency arrows. **Fit** includes its visible frames; the connections view
also includes its arrow labels.
Keyboard controls support selection and disclosure
with Enter or Space, panning with arrow keys, zoom with plus or minus, and Fit
with F. Tabbing to a control in a faded box brings its text and focus ring to
full opacity before the reader activates it. Focus follows control identities
through redraws, including repeated labels. Search inputs retain text selection.
Modified shortcuts remain available to the browser. Narrow layouts move the
inspector below the canvas, and phone layouts stack all three panels.

## Relationship Meaning

Guided views and Selected connections draw arrows between Facet cards. A claim
whose endpoint is an Aspect attaches to its owning Facet. The inspector lists
claims between Aspects of the same Facet under **Relationships within this topic**.

Solid arrows retain the original predicate and direction of authored claims,
including registered whole-Facet endpoints. When either original endpoint is
hidden, the browser draws a dashed navigation summary. Facet-kind groups remain
presentation groups, not semantic claim endpoints. Claims with the same
projected source, target, and predicate can share a summary; opposite directions,
different predicates, and directly visible authored claims remain separate. A
relationship wholly hidden inside one owner does not create a summary self-loop.

Hovering, focusing,
or selecting an arrow reveals its label at full opacity, even on a faded arrow.
Selecting a Facet in a guided view also shows the predicates along its incoming
and outgoing paths. In Topic Connections, every revealed arrow shows its predicate.
Captions occupy free space beside their arrows, avoiding cards and other
captions. A short leader connects a displaced caption to its arrow.
Topic Connections shortens long predicate names to fit the space between cards.
For a summary, the hover tooltip retains
the full predicate name, gives the supporting count as “Derived from 2 section relationships”, and previews up to three supporting claims with a remaining
count. Endpoint names include the owning Perspective for kind groups and for
claims crossing Perspectives; Aspect names also include their Facet. This
distinguishes repeated names without relying on frame colors. Selecting
the arrow makes every supporting original claim available with its endpoints,
context, any structured conditions, and the cited source. Each evidence
disclosure names its source and offers the recorded external link or the
local repository path and line range. An unresolved reference retains its ID
and a diagnostic alongside the available sources. The inspector renders up to 25
claim cards at a time, with Previous and Next controls and the full count.
Map redraws retain the current page; selecting another subject or connection
starts at the first page. Paging limits rendered cards, not discovery or
relationship counts. The summary asserts that the contained subjects are
connected; it does not create a new claim about the Facets or their kinds.
Partial discovery remains visible beside those summaries.

Perspective dependencies and content references are outside the map's
relationship layer. When a reader selects a `verification:targets-for-testing`
connection, the inspector identifies it as test intent and points the reader
to the test source for an assessment of actual checking.

### Facet Focus

Selecting a Facet in the overview establishes its connected context across
Perspectives and shows its details in the inspector. A Facet
is reachable if a path of discovered Relationship Claims leads to it from the
selection without reversing direction through the map's Perspective order.
Calculate upstream paths toward earlier Perspectives and downstream paths
toward later Perspectives independently, starting both at the selection. Paths
may skip Perspectives and branch, but a reached Facet cannot start a walk in the
opposite direction. Thus a Domain Facet can reach Architecture and Verification without
returning through them to another Domain Facet; an Architecture selection shows
both its upstream Domain context and its downstream realization and verification.
This order governs connection navigation, not semantic dependency or claim direction.

The first step may remain within the selected Perspective, including a
connection to another Facet kind. Those direct local neighbors may start paths
in either direction; every later step must cross Perspectives in the path's
chosen direction. Traversal follows both incoming and outgoing claims while
arrows retain their original predicates and directions. Track visited Facets
separately for the two walks and retain every qualifying connection.

Reachability uses original Facet and Aspect endpoints, mapping each Aspect to
its owning Facet for navigation. It does not traverse containment, kind groups,
or Perspective dependencies. Paths include every discovered predicate;
disclosure and Perspective visibility affect drawing without changing which
Facets are reachable. In particular, two unrelated Facets in one collapsed
kind cannot connect otherwise separate paths.

The overview keeps its Facets and enclosing groups selectable and
at normal emphasis for every selection. An outline identifies the inspected
subject. Choosing another Facet in the overview replaces the connection root
and starts all paths from that Facet alone. Choosing a Facet in Selected
connections retains the root and toggles that Facet’s paths as described under [Synchronized Views](#synchronized-views).

Only qualifying connections appear in Selected connections. A same-Perspective
connection between reached Facets is excluded unless it directly involves the
root. A connection that would reverse an upstream or downstream path is also
excluded. A summary contains only qualifying original claims. Its inspector identifies the original Aspect endpoints.

Collapsing an overview group preserves the connection root and paths through its
hidden members. Clicking bare canvas or pressing Escape clears the inspection
and the connected context. Clicking a Perspective band or group background
preserves that context. Dragging either background pans with the selection intact.

## Guided Views

The view buttons are **Domain**, **High-level design**, **Low-level design**,
**Verification**, and **Topic Connections**, in that order. A fresh map opens at Domain’s Purpose step when supported, with Topic Connections as the fallback. Explicit subject links and saved views take precedence. Each
guided view uses the same captured subjects and inspector.

Domain and the two design views open at their first named reading step. A step pairs a question
with a recommended selection so a newcomer can explore without choosing filters
first. Readers can select any named step directly.

Domain opens at **Purpose** and offers the following sequence:

| Step | Reading question | Recommended Facet kinds | Primary kind |
| --- | --- | --- | --- |
| Purpose | Why does this system exist, and whom does it serve? | Purpose and Scope | Purpose and Scope |
| Concepts | What things does the system deal with? | Purpose and Scope, Concepts | Concepts |
| Participants | Who is involved, and how do they relate to those things? | Purpose and Scope, Concepts, Participants | Participants |
| Capabilities | What capabilities does the system offer, and who needs them? | Purpose and Scope, Participants, Required capabilities | Required capabilities |
| Intentions | What outcomes are sought, and who has a stake in them? | Purpose and Scope, Participants, Intentions | Intentions |
| Rules | What rules apply, and what outcomes do they protect? | Purpose and Scope, Participants, Intentions, Rules | Rules |

When two visible concept definitions have a captured `domain:builds-upon` claim,
**Concepts** explains how to read the arrow. Its tail is the higher-level
concept and its head is a concept that directly helps define it. Select the
arrow to read what the target contributes, when the dependency applies, and
which source supports it. Concepts with no captured dependency are also visible.

High-level design opens at **Context**. Its steps introduce the system boundary,
responsibilities, collaboration, and runtime placement. Facet-kind choices cover
Domain, Architecture, and Subsystem Interfaces throughout the sequence.

| Step | Reading question | Recommended Facet kinds | Primary kind |
| --- | --- | --- | --- |
| Context | What system are we looking at, and what purpose does it serve? | Purpose and Scope, System context | System context |
| Participants | Who participates inside and around that system boundary? | System context, Architectural participants | Architectural participants |
| Responsibilities | Which required capabilities are assigned to which participants? | Architectural participants, Required capabilities | Required capabilities |
| Interfaces | Through which boundaries do participants collaborate? | Architectural participants, Interfaces | Interfaces |
| Exchanges | What work or information crosses each interface? | Interfaces, Exchanges | Exchanges |
| Runtime | Where do the participants’ responsibilities execute? | Architectural participants, Runtime units | Runtime units |

Low-level design opens at **Components**. Local capabilities then provide the
recurring context for exchanges, state use, and configuration. Facet-kind choices
cover Architecture, Subsystem Design, Subsystem Interfaces, and State Management;
Domain and Verification remain outside this view. The view does not require or
filter by a selected subsystem. Unassigned components and disconnected subjects
remain visible whenever their kind is selected.

| Step | Reading question | Recommended Facet kinds | Primary kind |
| --- | --- | --- | --- |
| Components | Which components realize the architectural responsibilities? | Architectural participants, Components | Components |
| Local capabilities | What useful work does each component offer? | Components, Local capabilities | Local capabilities |
| Exchanges | Which local capabilities contribute to the exchanges? | Local capabilities, Exchanges | Exchanges |
| State | What state does that local work read, change, or rely on? | Local capabilities, State elements | State elements |
| Configuration | Which settings affect the conditions or results of that work? | Local capabilities, Configuration controls | Configuration controls |

**Verification** opens with its test kind selected. Selecting a
test lists its recorded intended targets as plain-text bullets in the inspector.
A shared Verification subject link reveals its kind in this view and preserves the other kind choices. Readers can also enable
target kinds from Domain, Architecture, Subsystem Design, and Subsystem
Interfaces to see the original `verification:targets-for-testing` claims on
the map. A selected kind shows all its captured Facets, so readers can also
see subjects with no recorded target arrow. Predicate labels describe test
intent. The test source supplies the evidence for assessing actual checks.
The captured Verification definition determines the eligible test targets. It retains its kind
choices and camera between
visits. **Reset view** restores the tests-only selection.

Each step designates one primary kind. Every visible Facet of
the primary kind carries an inset accent strip and a **This step** header label.
The same label identifies its checkbox in the left pane. This emphasis identifies the primary kind for the selected question. The existing selection border and keyboard
focus remain independent, so inspecting another kind does not change which
Facets the step marks.

Custom filters retain the step's primary kind. Hiding that kind removes its
cards and explains how to show it again; an available kind with no discovered
Facets instead reports that absence. Neither case promotes another kind to
primary or changes the reader's checkbox choices.

Every kind belonging to the current view remains in the left pane, including defined kinds with zero
discovered Facets. Readers can change any checkbox. The **Reset this step** button stays beside the named steps. It becomes available
when a reader changes the step’s kinds, camera, or inspection. Reset restores
the recommended kinds, fitted viewport, and default inspection for that step.
Other steps retain their choices. A first visit to a step
shows its recommendation without an inherited selection that would fade its
subjects. Purpose selects and opens its article when exactly one purpose Facet
is visible; multiple purposes remain available for the reader to select.

Each step retains its kind choices, viewport, and inspected
subject when the reader visits another step or view, reloads, or returns from
an article. This includes subjects inspected outside the visible kinds; changing
a kind choice still clears an inspection that the new selection hides. Each view
restores its last active step, including its inspection when opened by a URL
that names only the view. Topic Connections retains its own inspected subject across guided-view visits
without changing its connection root. Saved kind choices from before reading steps become a customization
of that view's first step. Older high-level detail toggles become explicit kind
choices, while an older default diagram opens fitted to the first step. Existing
Domain step preferences retain their active step and saved choices when the
design views acquire steps. An empty step explains that its kind
choices show no captured Facets and offers another step or checkbox selection.
No step adds or infers corpus relationships.

Selecting a Facet kind exposes checkboxes beneath it for each closed scalar or
list field declared on its Aspects. A reader can combine values within a field
to include any match and combine fields to require a match on each. Counts
show how many captured Facets carry each value. A Facet with several values
counts once under each. **Not recorded** includes Facets with no captured value
for a field. Open prose and missing definitions supply no classification choices.
The coverage line counts Facets hidden by kind separately from those hidden
by a classification, including the provider filter. When selected kinds have
captured Facets but none match, the empty canvas directs the reader to the
classification controls. The controls retain their selections per step or
view and reset with the other kind choices.

The high-level **Interfaces** step initially selects **internal** under
Architectural participants when the governing release defines that classification.
While the parent kind is enabled and its classifications are restricted, an
interface is visible only if a recorded provider has a selected classification.
A selected consumer alone cannot qualify it. Selecting every classification or
hiding the participant kind restores interfaces with unknown providers. The
other steps initially include every classification. Explicit subject links
use a step where the subject is visible or open Topic Connections.

The filters follow the order in the
snapshot's Domain definition. Discovered kinds without a definition appear
after the defined kinds. Disconnected Facets appear alongside connected ones.
The checkbox and Facet card use one stable color
per kind. Purpose and Scope is teal, Intentions violet, Concepts
blue, Participants amber, Required capabilities green, and Rules
rose. Kind labels remain visible when colors are difficult to distinguish. If
definitions are incomplete, readers can still select discovered kinds and see
the snapshot's discovery qualifications.

The Domain view can open when Domain is the only available Perspective. Guided views use the
[view definitions](../src/continuous_assurance_design_explorer/static/continuous-assurance/map/view-definitions.mjs)
to check the captured Compact releases and required Perspectives. A disabled button identifies
the missing prerequisite. Topic Connections lets readers explore relationships even when a
specialized view is unavailable. The two design views use Perspective colors. Discovery and
snapshot qualifications remain visible.

In guided views, Facet cards show the recorded values of the closed fields that
their governing definitions declare. Captions follow field declaration order,
omit values outside the declared choices, and display repeated values once.
The visible caption fits within the card; its tooltip and accessible description
retain the complete text. In the Components step, participant classifications
distinguish an external collaborator from an internal participant whose component
correspondence needs inspection. The scope account identifies which settings and
interactions support those classifications. Without a usable definition or
recorded closed-field values, the map uses its ordinary card.

In the two design views, the left pane groups kinds by Perspective, orders them
by their definitions, and shows their captured counts, including zero counts.
It omits individual Facet lists, helper
paragraphs, and bulk-selection buttons. Selecting a kind includes every
captured Facet of that kind. Clearing it removes its boxes
and incident claims. Readers can clear all checkboxes and
receive an empty-state prompt. Shown and hidden counts distinguish filtering
from absent model knowledge. When no applicable Facets were discovered, the
prompt reports that result. The rail includes snapshot-wide availability
diagnostics.
For Semantic Areas that declare predicate labels, arrows and the inspector read
with the label from the captured registry. The claim retains its qualified ID,
so two predicates with the same wording remain distinct.
Domain, High-level design, and Low-level design include original claims between selected Facets, including
same-Perspective connections, independently of ordinary
facet-focus traversal. Overview disclosure and visibility do not alter the
guided inventory. Verification includes only the intended-target claims
described above.

Selecting a Facet keeps every displayed path into or out of
that box at normal emphasis. The map follows incoming arrows back to their
sources and outgoing arrows forward to their targets. Boxes and arrows outside
those paths fade in place and remain selectable. For example, when A and C
both point to B, selecting A keeps A → B clear while C and C → B fade.
Selecting B keeps both incoming paths clear. With no box selected, the whole
design appears at normal emphasis.

Readers can select **Interfaces** in either design view to show the interface
Facets and their recorded claims to other visible Facets. Hiding interfaces
also hides those claims.

Guided views use force-directed placement. Connected
Facets attract one another, rectangular cards repel to avoid overlap, and
disconnected components are packed onto the same canvas. Placement is deterministic
for the same subjects and connections. Changing kinds recalculates placement.
Inspecting a Facet or clearing the selection preserves the layout and camera.
Card labels identify ownership
without enclosing Perspective frames. The color key identifies Facet kinds in
Domain and Perspectives in the two design views. Proximity and
placement imply no new semantic relationship or execution order. Edge crossings
remain possible in dense graphs. Diagrams open fitted to
the full selection; **Fit** restores that view, and **Readable size** provides a
legible scale near the selected subject.

Each reading sequence retains its step state across switches and reloads.
A snapshot's System Map URL can open Domain directly by appending the
bare `domain` flag, for example `?snapshot_id=…&domain`. Each reading step has its own reset.
Following an original claim's endpoint to an Aspect opens its visible Facet card.
Containers and out-of-view capabilities can be inspected in place. An explicit
map URL to a different subject still reveals that subject. If the current step
hides it, the view opens the first reading step whose saved kind choices, or
defaults for an unvisited step, include its Facet kind. This preserves custom
filters. Subjects outside the view's kinds or hidden in every step open in
Topic Connections. Older saved subsystem scopes
are discarded when restoring low-level design; saved row-layout viewports are
also discarded so the force diagram opens in view.

## Synchronized Views

The graph exploration area opens with a resizable split between **Design graph**
and **Selected connections**. The System Map retains its horizontal overview,
fully visible subjects and selection outline. Selected connections presents
that Facet context in vertical Perspective bands, using the same configured
order and fallback comparisons. Unrelated Facets and Facet-kind groups are
omitted. Available Perspectives without reached Facets retain a labeled empty
band so their position remains recognizable. Discovery qualifications remain
visible; an empty band does not establish absent system behavior or coverage.

Both canvases share an inspector. Descriptive lists such as assigned capabilities
use plain bullets so reading them keeps the reader's place. Selecting a new
topic in the overview makes it the connection root. The right pane names that
topic and immediately shows its directly connected topics and labeled arrows.
A dotted outline marks the root. More distant topics remain faded until selected.
Selecting the root in the right pane restores any hidden direct connections and
preserves paths the reader has already revealed. The Perspective controls show each name and
Facet count joined by a line in the Perspective’s color.

Selecting a faded Facet reveals the original claims connecting it directly to
the root. If there is no direct connection, it reveals all qualifying paths
from the root to that Facet, including every intermediate Facet and every
claim along those paths. A path visits each Facet at most once. Previous
selections retain their emphasis. Selecting an emphasized Facet fades just
that Facet and hides its incident arrows. A later selection can reveal it
again. The root always retains its emphasis. Selecting a different overview
Facet starts a fresh set of paths. These operations preserve card positions
and both cameras.
Arrow inspection and inspector links preserve the chosen paths.

The selected-connections view draws only qualifying original claims, projected
to its visible Facets under the existing relationship-meaning rules.
It excludes Perspective dependencies and connections that merely join two
reached Facets without qualifying for their paths. Arrows retain their original
predicates and directions, including local, upward, and skipped-band connections.
Arrows take a short path between their endpoint cards, even when another card
lies between them. Parallel predicates use distinct curves so that readers can
inspect each arrow.
Summary inspection exposes only the qualifying claims that support that arrow.

The two viewports have independent pan, zoom, and Fit.
Overview collapse and Perspective visibility do not remove reached Facets from
Selected connections. Inspection there preserves the overview's visibility and
expansion choices.
A new focused Facet fits its connections;
subsequent inspection preserves the viewport. Inspecting an
Aspect or arrow retains the last focused Facet as context in Selected
connections.
Selecting a Perspective or Facet kind in the overview, clicking empty canvas,
or pressing Escape in the graph area clears the connected context.

Readers drag the divider between the canvases to give either one the full
graph area. Arrow keys resize the split, Home and End select the extremes,
and Enter or a double-click restores its default. On narrow screens the
canvases stack and the divider moves vertically. Each viewport carries its
own Fit and zoom controls. A fitted camera continues fitting the graph as the
pane grows or shrinks. Panning, zooming or centering a subject preserves the
reader’s chosen scale and center on subsequent resizes. Reset becomes available when the camera moves away from the fitted view.
The outer panes have separate resize dividers
and edge buttons that collapse or reopen them at their previous widths.
Selecting another subject keeps a collapsed inspector closed.

Snapshot-scoped return state retains the connection root independently of the
inspected subject, revealed facet links, both viewport positions,
view mode, split width, and panel visibility.
It stores no second graph inventory or relationship content. Restoring a saved
selection does not fit either viewport again.
Return state from an older map discards retired overview-arrow selections and
predicate filters, pins, and exploration trails.

## Implementation And Qualification

The [navigation sequence](system-map-navigation.mmd) shows discovery, local
expansion, claim inspection, and recovery across the browser and query boundary.
`SystemMap` composes Graph Access and captured reusable definitions within the
reader's snapshot lifetime. The `design-explorer-map` schema validates the complete
inventory, definition groups, original claims, navigation order, and
per-Perspective qualifications.
The existing focus, children, and neighbors API operations remain available as
bounded Graph Access pages. Ordinary expansion uses the discovered inventory;
only an explicit focus absent from discovery requires a fallback lookup.

The view controller calculates Facet reachability for Selected connections.
Selected connections reuses one projected edge set for layout, routing, drawing,
and inspection. A fully collapsed overview defers its layout until the divider or subject navigation reveals it.
Panel visibility changes and centering an already revealed subject preserve
the rendered graphs and update only presentation state and viewport geometry.
Changing the root redraws Selected connections. Toggling a path updates its arrows in place. Inspection updates the outlines and opacity of
existing boxes and arrows along with the inspector. Full rendering and
selection updates share one set of selection rules, including the predicate labels on highlighted guided paths.

Ingestion MUST build complete child and Facet indexes once, so disclosure,
counts, and inspector lists do not repeatedly scan unrelated nodes. The browser
uses the captured modeler and Perspective releases to check which guided views
are available during ingestion. Controls and selection reuse that result until
the next inventory update. Qualification
covers repeated kinds beyond the former display limits, empty kinds, complete
and partial discovery, required and optional Aspect kinds, direct and derived
relationships, canonical ownership, article return, keyboard focus, and narrow
layouts. Browser tests exercise inline Facet reading across the map views,
including omission of the Relationships section and redundant Aspect-name list
while retaining Aspect content and ordinary tables.
Selecting a relationship arrow exposes its supporting claims.
Domain checks also cover the reading sequence, primary-kind markers and guidance
independent of inspection and custom filters, customization and reset of one
step without changing another, saved-step restoration, keyboard navigation,
empty kinds, partial discovery, and narrow layouts.
HTTP and browser tests use real compiler and policy fixtures; scene
tests isolate presentation behavior. The application
[verification instructions](../AGENTS.md#verification) select the required checks.

Facet-focus qualification covers selections at both ends and in intermediate
Perspectives, independent upstream and downstream paths, excluded reversals,
direct local neighbors, excluded later local steps, alternate paths, cycles,
unrelated siblings in collapsed groups, all discovered predicates, and selection
retention during disclosure. Browser checks also verify replacement of the
connected set when choosing overview Facets with shared connections, fully visible
unrelated subjects, mouse and keyboard inspection without changing the connection
root, original Aspect inspection, and clearing selection without losing
the current view. Split-view checks compare reached Facets and qualifying claims
across layouts, exercise independent mouse and keyboard navigation, and verify
mode resizing, originating-view inspection, explicit subject navigation,
saved state, and narrow layouts.

Split-view qualification verifies matching Facet paths, exclusion of nonqualifying
claims, retained arrow meaning and supporting claims, independent viewport and
disclosure changes, selection from either pane, mode changes, narrow layouts,
and return-state restoration. Geometry checks include local connections,
parallel claims, empty bands, and arrows that skip intervening Perspectives.
