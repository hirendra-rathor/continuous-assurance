# Design Explorer Workspace Snapshots

Design Explorer serves the calling worktree's selected model for the lifetime
of its process. It obtains both roots through the shared workspace resolver.
This specializes the domain’s [model workspace boundary](../../../product/design/domain-specification.md#selected-models-and-evidence)
and the shared [snapshot replacement rules](../../../src/continuous_assurance/corpus_runtime/design/snapshot-replacement.md).

Opening from the main or a linked feature worktree uses the clone's existing
association. Startup reports an absent or inaccessible model. Reload checks
the retained source and model selection before replacing a snapshot.

## Access From A Browser Or HTTP Client

Each server binds its session to its own loopback origin, including the port.
The CLI opens a private launch file by path. Its ticket is short-lived and
redeemable once, including when two clients request an exchange concurrently.
The local file posts the ticket in a form body so browser history contains
only a public launch URL. The landing page relays the submitted ticket without
reading server state. It clears the public bootstrap fragment and redeems the
ticket from the server's own origin. The browser keeps the resulting bearer
credential in tab storage. An authorized tab may
answer a new tab on the same origin through a BroadcastChannel. Only the public
identifier that selects the active channel is shared in persistent browser storage.

The HTTP handler checks Host, browser origin metadata, and the session before
reading workspace metadata, testing whether an area exists, acquiring a snapshot,
rendering either kind of diagram, or reloading. A browser navigation may receive
fixed HTML for any area name. The page resolves area membership through the
authenticated catalog. Browser requests send the bearer only to this origin and
reject redirects. Server shutdown invalidates both the ticket and the credential.
The session exchange and authenticated fetches use CORS request mode on their
locally checked URLs so Firefox and WebKit retain the POST Origin under the
page's no-referrer policy. A rejected origin gets a specific launch diagnostic.
The [launch sequence](browser-session.mmd) follows the session through its first
workspace request.

## Select And Capture

The command uses `--source-root`, defaulting to the current directory, and
opens `model/corpus-context.yaml` beneath the resolved model root. For a source
outside Git, `--model-directory` supplies the model for this process. For a Git
worktree, an explicit model directory must agree with its registered selection;
changing it requires `ca associate-model`. Design
Explorer verifies the selected layout and recorded qualification, preserves the declared
corpus, Modeled System,
and Repository identities, and selects definitions from the same modeler under the
[reading compatibility rule](../../../product/design/versioning-specification.md#modeler-reference-in-corpus-context).
The `source.yaml` binding identifies the source Repository used for capture;
that Repository must belong to the selected Modeled System. Missing or
inconsistent declarations are rejected. This is a Design Explorer selection boundary,
not a restriction on shared Corpus Graphs or catalog consumers.
The default package comes from the running installation’s resources; an explicit
`--modeler-root` may supply another package with matching area releases. Tooling resources remain fixed
until restart. Workspace metadata preserves the recorded modeler revision;
snapshot inputs identify the supplied revision. Startup, capture, and snapshot
qualification must permit this difference without weakening area or layout checks.

1. **Author-reported models.** Open and Reload MUST support
   [inspection](../../../src/continuous_assurance/corpus_runtime/design/recorded-reader.md#imported-claims-and-local-provenance)
   without invoking OPA or running authoring validation. Design Explorer MUST
   recommend an update for incomplete checks and explain unverified passes in
   **Diagnostics**. A committed storage claim needs its own Git evidence.
2. **Stale evidence.** Browsing after source, resource or storage drift requires
   agreement among the historical attempt, pass, candidate and semantic-record
   receipts, identities, scope and model bytes. Design Explorer MUST reject
   missing, malformed, nonpassing or inconsistent records. For permitted stale
   access, preparation diagnostics MUST show
   `design-explorer.qualification-stale` and its reason. Storage counts as local
   files with no verified storage commit.
3. **Source identity.** Design Explorer MUST capture current model and
   supporting files under `source: local-files` and exclude construction, review
   and validation records from reading content. Callers MUST keep inputs and
   bindings stable during capture. The source checkout commit is distinct from
   any external model storage commit. Local edits still require user review.
   Reading adds no fingerprints or validation to establish trust.

## Retain And Replace

1. **Consistent acquisition.** Readers, diagrams, lenses, System Map and source
   observation MUST belong to the [same generation](../../../src/continuous_assurance/corpus_runtime/design/snapshot-replacement.md#accept-or-reject-the-replacement).
   Design Explorer MUST acquire overview navigation, build, observation and
   reload status together. A request with a complete acquisition may finish
   after replacement. Interrupted acquisition MUST return
   `snapshot-unavailable`.
2. **Stale links.** The client MUST check the snapshot ID before showing a
   reader or map. On `snapshot-unavailable` for a stale request, it MUST open
   the active overview and explain the change.
3. **Rejected reloads.** For a valid request that cannot replace the snapshot,
   Design Explorer MUST return 503 `reload-failed`, retain the active result and
   keep rejected build evidence separate. It MUST preserve admission diagnostics
   and report a changed identity or binding as `corpus.input-selection-invalid`
   with instructions to reopen. Other expected rejections carry
   `design-explorer.reload-rejected` and the reason. Unexpected load failures
   require a log of the cause and a retained
   `design-explorer.load-failed` diagnostic.

Nonpassing recorded lifecycle qualification is an admission failure, so Design Explorer exposes the
shared diagnostic rather than presenting that authoring run as a new capture.
The producer's failed checks remain available in `validation.yaml`, accessible
through the [operator's diagnostics procedure](../operations.md#reload-and-recover).
Keeping that report outside the overview preserves the active capture's own
validation basis and does not invent a graph-preparation attempt.

## Present The Workspace

The root page is the system overview. It displays available Perspectives,
qualification diagnostics, and modeler details. Readers open Perspectives from the cards and the System Map from the overview header. Semantic
Areas exposes reusable definitions and explanation graphs from the same package,
independently of model validation. The System Map and all connected readers keep
snapshot-qualified links. The browser tab retains the selected system or checkout name so separate
instances are distinguishable; Graph details retains the full source directory.

The overview's `qualification` retains the shared reader's recorded lifecycle qualification and
current preparation metadata. Its `validation` projects the producer's recorded checks into the shared exchange;
historical checks and Perspective availability are not rewritten as current
results. The overview uses the snapshot's `availability` for current query
availability. Failed preparation exposes its diagnostics and no available
Perspectives even when the earlier validation passed. The HTTP boundary checks
these shared exchanges for both the active result and any failed replacement.
The overview separates recorded validation from graph preparation. **Graph details**
shows the Git commit used for the graph and the state of the local checkout.
The full commit, source and graph directories, and modeler revision remain
available in **Technical details**. A failed replacement preserves the active
capture. The checkout observation time, validation attempt identifiers, and
per-Perspective check results stay out of the interface.

A source-status observation compares
local Git history with the modeled source commit and reports working
tree changes separately. It is sampled at capture start and replaced with that
build. It does not establish when the graph was created. Rejected replacements
retain the active observation. It neither polls
nor fetches. The reader uses the source commit identified by the model's recorded evidence.
If Git cannot compare the commits, **Local checkout** includes the recorded reason
when available. Missing or invalid source binding evidence reports unknown,
without inventing a model creation commit. See [source-distance operation](../operations.md#interpret-source-commit-distance).

The API has no repository/publication selection parameters, catalog endpoint,
configuration mutation, or saved selection. Its overview returns a `workspace`
object describing the fixed process binding; this operational context does not
replace the domain identities in graph results. Only Reload replaces the retained model snapshot. The [shared visualizer HTTP boundary](../../../src/continuous_assurance/_tools/visualizers/core/design.md)
owns Host checks and browser security headers. Design Explorer additionally
requires IPv4 loopback binding, permitted route methods, bounded JSON reload bodies,
a loopback reload client, and local path containment. Published corpus, workspace, reload, and
definition exchanges are validated before delivery; the internal catalog, graph,
and explanation projections retain their producer checks, and the review document
uses the shared visualizer contract. Query names, required values, and scalar
bounds come from the published parameter schemas. Route handlers own conditional
combinations such as System Map options and definition versions.

## Verification

Tests MUST follow the [application verification instructions](../AGENTS.md#verification).
The [capture diagram](workspace-snapshots.mmd) illustrates the capture and
admission steps covered by runtime tests. Design Explorer tests MUST cover
the fixed overview, matching resources, unavailable models, retired routes and
options, HTTP protection and reader recovery. Tests MUST prohibit policy
execution on reads and reloads and verify that rejection preserves active
metadata and that a recorded pass remains distinguishable from
failed preparation.
