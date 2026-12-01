# Captured Corpus Navigation And Reading

The reader lets a person choose a Perspective, find a Facet within a Facet Kind,
and read its Aspects with qualifications, evidence, and source locations. Facet
Kinds organize navigation and may contain several Facets. The selected
Perspective identifies the modeled system and governing Semantic Area release. Captured current-file inputs and local tooling
inputs remain distinct from any modeled source revision.

## Interfaces And Ownership

The [component diagram](corpus-reading.mmd) follows one request from the browser
to the retained capture. The application composes shared services; it neither
parses declarations nor compiles another graph.

Reader construction follows the [snapshot loading requirements](workspace-snapshots.md).
The reader consumes the shared graph and lens exchanges and adds a transient
page envelope with publication context, navigation, article outlines, diagram
results, and presentation diagnostics. Page objects are not published into the
corpus. The application MUST satisfy these additional constraints:

- Reading queries use a 50,000-work budget and decode captured UTF-8 only after
  joining byte pages. Display text is limited to 4 MiB per file.
- HTTP responses pass both the OpenAPI envelope and the complete
  [reading schema](../../../contracts/continuous-assurance/schemas/design-explorer-reading.schema.yaml).
  Connection and evidence records reuse the shared graph schemas.
- Lens catalog and evaluation queries use the reader's public Graph Access
  instance and the same work bound as general connections.
- Presentation owns Markdown formatting and the HTML allowlist. The shared
  [Mermaid renderer](../../../src/continuous_assurance/_tools/visualizers/mermaid/design.md)
  sanitizes captured diagrams without deriving graph claims.

The reader reuses `GraphAccess.describe()` for compact repository and area
provenance. Page context never reattaches build file inventories. Navigation and
map discovery use summary nodes, retaining authored headings and source locations
for labels, ordering, and anchors. Facet pages request `detail="full"` through
paginated containment to retrieve Aspect evidence without a lookup per Aspect.
The system status view continues to expose the associated build report.

## Reading And Navigation

### Application Shell

The header identifies Continuous Assurance and Design Explorer, and links to
**Explore** and **Reference**. The selected system remains visible in the overview
and reading navigation; the header does not repeat its name. Browser tabs retain
the checkout or single readable system, the current view, and Design Explorer.
Definitions remain usable independently of model loading.
Both sections share typography, panel and focus colors, and graph background.
Each known Semantic Area uses the same identifying color on its catalog card,
Perspective card, and graph. Additional areas use a neutral color. A distinct
outline identifies graph selection independently of area color; teal identifies
keyboard focus. Readers open the **Design graph** or choose a Perspective card
to read its topics. Detail navigation identifies the system and links to the
overview, Design graph, and available Perspectives.

The shared header offers a keyboard-accessible light/dark switch on every page.
Dark is the initial appearance; a saved choice applies before the page paints
and persists across Explore and Reference. Denied or exhausted browser storage
must not prevent switching for the current page. Both appearances retain the
same layouts, controls, category hues, selection and focus distinctions.
Source diagrams retain their authored colors inside their own rendering surface.

The ordinary reading interface calls Facets **topics**, Facet kinds **topic types**,
and Aspects **sections**. These are display labels; stored identities, authored
subject prose, and graph semantics remain unchanged. Reference explains these
aliases and how a Perspective applies a Semantic Area to a system. It retains
formal definitions, field structures, and permitted relationships.

Perspective links precede the
selected Perspective's Facet kinds, so changing those kinds does not move the
Perspective list. Readers can drag the divider or focus it and use the arrow
keys to resize the navigation pane. Its width is bounded to leave room for the
article and follows the reader between browsing pages in the same tab.
Double-clicking the divider or pressing Enter while it has focus restores the
default width for the current window size. The pane
remains visible while the page scrolls and becomes a keyboard-accessible menu
on narrow screens. The header grows with its content,
and the shell measures its rendered height to keep sticky navigation and canvas
layouts below it when text size or viewport width changes. Page owners explicitly
opt into the pane; maps and utility pages keep their own layout. The model definitions catalog provides one card per area. Its definition readers
use the left pane to list sibling areas and mark the current one. The system overview keeps source and model locations and package details in a
disclosure. Area
cards use a consistent outline icon family and the first sentence of each
definition; opening a card retains access to the full definition.

### Model And Perspective Navigation

Perspective links and overview cards use the same navigation order as the
Semantic Area catalog: Domain, Architecture, Subsystem Design,
Subsystem Interfaces, State Management, and Verification. The packaged
`semantic-sources.yaml` supplies this display preference for compact
areas; additional areas remain discoverable after those entries.

The system overview uses captured system labels. The overview’s **Graph details** disclosure retains each Perspective’s governing
area version and validation result, including unavailable Perspectives. Model capture details
identify the corpus and its declared members. Available
Perspectives supply the same navigation references to the overview and reader
pages, grouped by captured system identity. The pane never infers that identity
from a repository name or an identifier prefix. The snapshot store supplies the
fixed workspace context to every reader response, so labels and Overview links
also work for direct links. Navigation failures retain the current reading page and
report a presentation diagnostic; the server logs the exception for diagnosis.
Available Perspective cards open from anywhere on their surface and show hover
and keyboard focus feedback. Their diagnostic disclosures remain independently
operable. Unavailable dependencies and diagnostics remain visible in the overview. Graph
details retains compilation, validation, coverage, source, and package metadata.
A readable graph with incomplete or unconfirmed checks receives a neutral
**Update recommended** explanation with the reason and instructions to ask the
coding assistant to update it and complete its checks. Earlier qualification
that no longer applies also receives an update recommendation and points to its
diagnostics. Incomplete checks alone do not justify deleting the graph.

The system response links only available Perspectives. Reader construction or
overview failure adds a presentation diagnostic while preserving the status
response and its validation evidence. The Perspective response
groups Facets by their declared kinds and includes links to each Aspect. Kind
labels and order come from the governing captured definition. Undeclared kinds
follow defined kinds in captured path order and use readable labels from their
identifiers. If that definition is unavailable or names another release, the
page retains its captured groups, reports the scoped diagnostic, and marks its
context incomplete. Within a file, Aspects and nested H3–H6 sections follow
captured source position. Separate Facet files use captured path order because
the corpus defines no cross-file ordering declaration. The selected Facet kind controls the list in the reading
pane. The sidebar exposes every returned kind. On narrow screens the existing
Navigation menu exposes that same list; there is no duplicate select control.
Selecting a kind displays its topics without leaving the Perspective and moves
keyboard focus to the group heading.

Selecting a topic title expands its captured article directly beneath the title.
The browser loads it on first visible expansion and retains it while switching
kinds or collapsing the topic. Loading failures offer Retry within that topic;
other topics remain usable. Articles retain qualifications, diagnostics,
supporting material, diagrams, and source evidence. Each provides **Open full
article** and **Show in design graph**, preserving the selected subject.
Topic titles and article sections form a nested heading hierarchy. A persistent
live region announces loading, completion, and failure without moving focus.
The browser retains the selected kind and expanded topics within the snapshot.
Reading pages omit the repeated system/area/version metadata bar, connection
question actions, and textual connection tabs. Incomplete-scope notices and
diagnostics continue to qualify the visible content.

Design Explorer displays lowercase Aspect and field names in sentence case: hyphens
become spaces and only the first letter becomes uppercase. This applies to
navigation, articles, outlines, connections, and map labels. Captured profile
definitions distinguish fixed field names from authored source-account titles,
and compiled source locations identify their headings. Supporting documents,
subject titles, source-account titles, field prose, and other authored spelling
retain their presentation. Fixed fields nested under a source-account title
still use sentence case. Source bytes, content keys, identities, and heading
anchors remain unchanged.

In closed scalar and list fields, display each classification with an uppercase
initial and preserve the rest of its spelling, including hyphens and acronyms.
Use the same wording in the map controls, classification captions, and inspector.
Filters compare the values recorded in the model.

### Articles And Outlines

Facet articles retain each evidence description and show a compact source
reference beneath descriptions of local-file evidence. The reference displays the
filename and any recorded inclusive line range; repeated filenames include
enough parent path or repository identity to distinguish them within the article.
Source References linked within running prose use an inline control to preserve
the sentence; this presentation does not turn the link into declared evidence.
A keyboard-accessible disclosure reveals the full repository-relative path and
repository identity. Missing ranges remain omitted. These locations use the
captured Source Reference's recorded `repository`, `path`, and `lines` fields,
not the context file that declares the reference or a parsed URI. Other evidence
links retain their existing presentation.
The same display applies to standalone Facets, expanded Perspective articles,
System Map inspectors, and the Facet's source disclosures. The Sources tab
distinguishes repeated filenames across all of the Facet's Aspects.

Each topic page presents the captured article and an **On this page** outline,
with tabs for supporting material and sources. Facet articles omit the reserved
top-level Relationships section in both inline and standalone reading, as they
already do in the graph inspector. Nested prose headings remain intact, and the
outline contains only retained headings. Links to a removed Relationships heading
retain an anchor that reveals a link to the focused design graph only when visited.
Evidence labels consider only the retained article. The graph exposes the original claims
with their evidence and qualifications. Source disclosures retain
locations and evidence; the article retains qualifications and nested content.
The outline shows two levels of the retained heading hierarchy. It omits
the first H1 when the page header already displays that title. Each heading
belongs to the nearest preceding heading of a lower rank; headings without such
a parent remain root entries, including leading subsections and later H1 parts.
Root entries use decimal numbering; their immediate children use a lettered list
that restarts at each parent. Deeper descendants remain in the article and keep
their fragment anchors, but do not appear in the outline.
Connections preserve authored direction, predicates, conditions, evidence, and
declaration locations. Typed Content References remain distinguishable from
Relationship Claims. Query truncation or unavailable connected scopes yields an
incomplete notice and diagnostics rather than an exhaustive count.

Graph Access's `document` operation supplies heading, link, and code facts in
source order. Explicit `corpus:` links may include an available canonical target.
Aspects, Facets, and Perspectives link to their pages, and safe URI targets link
externally. A local-file Source Reference retains its evidence disclosure without
a navigation link. Other typed targets must pass the same captured-text
eligibility check as ordinary relative links. Rejected targets report a local
diagnostic. Relative links use captured file bindings and heading fragments.
Heading anchors use captured line positions. The presentation renderer uses the
capture parser's shared CommonMark and table configuration, with separate mutable
parser instances. It binds each Markdown heading by captured line and level, leaving
raw HTML headings outside the outline. If a heading cannot be matched, the reader
omits that heading and its descendants from the outline and reports a local
diagnostic while retaining the article. Only document-level heading facts
structure the outline; quoted and list-local headings retain their anchors without
changing section ancestry. The reader determines ancestry before filtering
unmatched document headings so a missing parent cannot move its children under
another section.
Labels use plain inline text. If a heading has no display text, its usable authored
label or title supplies the page label, with the identity as the final fallback.
Authored fragments derive from displayed text without decoding character
references again or collapsing whitespace. They preserve Unicode combining marks,
map each ASCII space to a hyphen, and use GitHub-style duplicate suffixes such as
`overview-1`. Rendering never decodes corpus declarations.
If the bounded document query cannot return complete metadata, the reader shows
escaped captured text with a diagnostic instead of rejecting the entire page.

### Supporting Documents And Diagrams

Supporting Markdown must be declared through the corpus context when it is
outside the Facet grammar. Supporting document and diagram URLs use opaque
handles issued by the active reader. Their responses retain the captured file
binding so source disclosures identify the repository and full path. Resolution
checks Perspective availability, the 4 MiB display limit, and UTF-8 decoding
before returning a link. Successful eligibility checks are cached without
retaining another copy of the text. Unsupported destinations,
missing headings, and unsafe URLs produce local diagnostics while the rest of
the article remains readable. Raw paths are not browser selectors.

Markdown images retain their alt text, with a link when the destination is an
eligible captured diagram, text document, or safe external URL. An image inside
an authored link supplies only its alt text; the enclosing link owns navigation,
so the image destination is not resolved. An unsupported standalone destination
leaves readable alt text and a local diagnostic; an empty alt uses “Image”. These
inline links do not manufacture source facts or source spans. Blocked HTML bodies
remain suppressed across adjacent Markdown tokens, including images and code.
If a blocked element has no closing tag, the reader shows the complete escaped
captured source with a render diagnostic and omits article navigation. It does
not present a partial article as complete or guess where the element should end.

Mermaid fences and captured `.mmd` links open a diagram page. Rendering failure
retains the source and reports a local diagnostic. The browser contains the SVG
in an HTML-parsed `srcdoc` frame with an empty sandbox and a restrictive meta CSP;
scripts and external resource loads are disabled, and diagram styles cannot alter
the application. The shared renderer's browser qualification covers this insertion
path separately from its XML graph mount. Fit, zoom, breadcrumbs, and return-to-origin
navigation remain presentation behavior. No diagram edge becomes a corpus claim.

## Connected Views And Lenses

Existing direct connection and question URLs remain available for qualified
queries and saved links. Ordinary reading directs users to the graph instead.
The graph inspector also lists incoming typed Content References under
**Referenced by**, preserving source links and incomplete-query qualifications
without presenting those references as relationship claims on the canvas.
Reading pages retain the response’s completeness and diagnostic evidence, but
explain unavailable related information without implying that they display
connection counts. Lens-specific warnings appear only on connected pages;
optional API lens decoration remains available for existing consumers.
The shared lens service
captures the [reviewed question policy](../../../contracts/continuous-assurance/lenses.yaml)
and predicate registry once per reader. It discovers owned units through Graph
Access and tests registered endpoint constraints. New Perspective, Facet, and
Aspect instances appear after Reload without an application inventory change;
a new predicate meaning requires a reviewed question binding.

This release binds dependency, dependent, and impact questions to the universal
`depends-on` relation. Realization follows
`subsystem-design:contributes-to-required-capability`; “What tests target this?”
follows `verification:targets-for-testing`. These retain bounded contributions
and intended test targets without asserting complete realization, actual checking,
or successful verification. The existing `what-verifies-this` lens identifier
remains stable for reader links.
The compact modeler has no motivation predicate, so the default policy does not
offer a “Why is this here?” question.

### Request Validation

The runtime MUST validate query encoding, size, selectors, and bounds before
looking up a reader. It shares the supported route inventory with the HTTP
server and uses `HttpResponses` for both HTTP and direct-call errors.
An unconfigured corpus returns `503 snapshot-unavailable`. A stale reader link
may recover through the active model’s overview; if that overview is
unavailable, the browser shows the failure with retry and overview actions.

`connected-model` takes `snapshot_id`, `focus_id`, and `lens_id`.
`facet-connection` takes `snapshot_id` and `focus_id` and offers general
connections, claims in both directions or only incoming or outgoing claims,
outgoing References, and incoming Referenced by. Both
routes accept `aggregate`, `limit`, `support_limit`, and a continuation cursor;
only the general connection route accepts `category` and `direction`. Selectors
and bounds are validated before reader construction. The shared service owns
lens semantics, and the application owns labels, links, and page composition.

The runtime rejects queries longer than 16,384 characters, more than 32 fields,
malformed percent escapes or UTF-8, duplicate or empty values, and control
characters. Names and decoded values are limited to 8,192 characters. Numeric
bounds use positive ASCII decimal digits without leading zeroes; their length
is checked before integer conversion. Rejections return a bounded
`invalid-request` message without reflecting the submitted value.

### Question Availability And Evidence

The query catalog includes a question only when the captured query finds support.
Omitted questions retain their reason: no registered predicate, incompatible endpoint
kinds, no recorded support, or incomplete evaluation. A broken presentation
policy or rejected question evaluation reports a diagnostic while articles and
direct connection views remain available. A direct question request returns
`503 view-unavailable` when its policy could not be loaded. Reload constructs a
new service and retries the policy. Restart Design Explorer after editing tooling
resources because Reload does not invalidate prepared schemas or standalone
definitions. Catalog entries report scope completeness
independently of their one-record catalog probe's remaining pages.

Each page preserves authored direction, qualifications, evidence records,
source locations, and captured repository revisions. Whole-Facet claims remain
authored. Derived Facet summaries disclose their bounded support ranges and
expand into the underlying Aspect relationships. Content References cannot
satisfy a question binding. Load more appends the next records or support chunk;
counts describe the bounded query, and unavailable scopes or exhausted work
budgets remain visible. The browser retains diagnostics and incomplete coverage
from every loaded page. Errors preserve the loaded pages so the person can retry.
Connected pages and graph inspection resolve evidence from each Claim,
including incoming Claims authored on other Facets. Missing or unavailable
evidence retains its identity and diagnostic while other records remain readable.

### Navigation And Query Caches

Connected pages are composed from Graph Access's cached results and do not
retain another page cache. The reader caches up to 4,096 successful identity
lookups for its immutable snapshot and returns detached node copies; failed
lookups remain retryable. It composes the shared Perspective navigation once per
reader, shares concurrent requests, and returns detached navigation copies.
Failed navigation composition remains retryable without retaining a partial
list. General continuations bind all graph query options; lens continuations
also bind the captured question policy. Reload retires both.
The browser retains return-to-origin navigation across article, Aspect focus,
question, summary, and reference views, and recovers stale links to the selected
model’s overview.

## Snapshot Lifecycle And Verification

The reader locks only handle and cache updates. Requests for the same uncached
page share a future; composition and Mermaid rendering run outside the lock, so
cached and unrelated pages remain responsive. The reader retains the 32 most
recently used pages and uses Graph Access's separate query cache. Page eviction
does not invalidate issued handles. A failed page computation releases its
waiters and permits retry. Mermaid caches successful SVG by captured source,
installed tools and excluded content roots. The reader caches successful diagram
pages so a failed render can be retried in the active snapshot.
Readers and page handles MUST follow the runtime's
[snapshot lifetime](../../../src/continuous_assurance/corpus_runtime/design/snapshot-replacement.md#accept-or-reject-the-replacement):
retain readers while their snapshot remains active and retire them with that
snapshot. A stale browser link returns to the
active model’s overview with an explanation, where the user can enter its current Perspectives.

`test_corpus_reading.py` uses disposable local model workspaces, the real compiler and
policies. It checks
Facet multiplicity, authored order, H6 sections, qualified references, evidence,
recorded lifecycle admission, retained readers after rejection, current-file
content, cache reuse, stale snapshots, unsafe navigation, renderer failures,
and response validation. Controlled concurrency
tests check responsive status and page reads, shared construction, retirement,
interrupts, and eviction by recent use. Graph Access integration
owns document pagination, work limits, and capture fidelity. Browser smoke uses
the real HTTP server, Chrome, and Mermaid to exercise navigation, tab keyboard
behavior, fragments, return-to-origin, isolated diagrams, and Reload recovery.

`test_connected_views.py` checks all five question results, shared response
schemas, supporting provenance, generic references, rejected query options,
continuations, policy isolation, retained connections after rejection, and
dynamic additions after Reload. Its browser smoke checks saved question URLs, derived-support disclosure,
source evidence, Aspect navigation, references, pagination with transport retry,
mobile layout, return-to-origin, and stale-link recovery.

`test_connected_resilience.py` checks unavailable-scope responses using injected
query availability. It keeps that defensive reader boundary separate from
recorded lifecycle admission, which requires a complete passing model.

`test_reconciled_connections.py` reuses the compact six-area integration corpus to check
incoming claims, canonical article and Aspect links, question availability,
and evidence on each support page. Its browser smoke follows incoming claims
and opens their supporting Aspects and distinct evidence
records. These fixtures qualify the application before the Assurance Corpus
contains the corresponding modeled relationships.

`test_snapshot_qualification.py` verifies local model edits, recorded lifecycle
admission, and read-only operation. It checks that rejected replacements preserve
the active source and validation metadata. Browser qualification also preserves
old reading handles after Reload rejects an invalid context or changed model
content. A preserved graph with a stale source revision opens with an update
recommendation and retains the diagnostic reason.
A recorded pass remains distinguishable from current graph preparation.
