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

Design Explorer calls the shared [`read_workspace` reader](../../../src/continuous_assurance/corpus_runtime/design/recorded-reader.md)
with its `WorkspaceSelection` and author-reported inspection enabled. A model
without independent local provenance can expose readable scopes and its author's
claim, but has no qualification and an incomplete inspection report. The overview recommends updating the graph when its checks are incomplete. Its
Diagnostics disclosure explains when a recorded pass could not be verified.
A reload cannot replace locally qualified evidence with an unverified capture.
That reader owns recorded lifecycle admission,
source revision and cleanliness checks, external storage checks, and graph
preparation. Design Explorer does not run authoring validation or invoke OPA during
Open or Reload. A committed model storage claim requires its own Git evidence.

With lifecycle receipts, Design Explorer also permits browsing a preserved model when current
source, resources, or storage no longer satisfy that admission. The historical
attempt, passing checks, candidate receipt, semantic-record receipt, identities,
and scope must still agree. Missing, malformed, nonpassing, or inconsistent
records and changed model bytes remain failures. Design Explorer selects the warning. The shared reader uses the graph it already
prepared and verifies that the captured inputs stayed stable.
The shared reader defaults to current-qualification admission. The MCP server requests inspection of readable scopes and reports source currency separately.

This fallback records `design-explorer.qualification-stale` as a warning in preparation
diagnostics and identifies storage as a local-file capture without a verified
storage commit. Readers can inspect the reason for stale qualification in the
system overview’s **Diagnostics** disclosure. The recorded pass describes the
model at the time of validation. Before displaying a reader or the System Map,
the browser checks the active snapshot ID and returns to the overview if Reload
has replaced the requested snapshot.

The shared filesystem adapter captures current model and supporting files and
keeps construction, review, and validation records outside reading content.
Inputs and bindings remain stable during acquisition. Captured content retains
`source: local-files`; the selected source checkout's commit and any external
model storage commit remain separate metadata. Direct local model edits retain
the user's model review obligation; reads add no fingerprints or fresh full
validation to establish trust.

## Retain And Replace

The shared `SnapshotStore` owns pending builds, qualification, retained results,
Graph Access instances, and atomic replacement. The Design Explorer specialization
adds page readers and a source-status observation retained with each build. The snapshot and all dependent reader, diagram, lens,
and System Map resources belong to one generation. Requests cannot mix a new
snapshot with a retired reader.
The overview acquires its build, navigation, source observation, and reload
status through one capture operation. If replacement interrupts acquisition,
the request reports `snapshot-unavailable`; an acquired response may finish
with its complete retained context after replacement.

Reload refreshes the same binding and identities, then uses the shared lifecycle
to retain available Perspectives or reject the replacement. The latest rejected
build remains separate from the active build’s evidence. Admission failures
report the shared reader's diagnostic without inventing a build. A binding or identity
change reports `corpus.input-selection-invalid` with instructions to reopen the workspace.
Other expected replacement rejections retain their explanation under
`design-explorer.reload-rejected`. A stale detail request reports `snapshot-unavailable`;
the browser opens the active overview and explains why it moved.
Unexpected load failures retain a `design-explorer.load-failed` diagnostic and log
their cause on the server. A valid Reload that cannot replace the capture returns
503 `reload-failed`, preserving the active snapshot and any rejected build evidence.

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

Shared runtime tests qualify recorded admission, catalog preservation, direct-file
capture, registered personal and shared directories, explicit non-Git source/model
pairs, reload failure, identity changes, and read-only operation.
Design Explorer tests qualify the fixed overview, matching resource supply, unavailable
models, retired routes/options, reader recovery, isolation, and HTTP protection.
They prohibit policy execution on reads and reloads, preserve active metadata on
rejected admission, and distinguish a recorded pass from failed preparation.
Browser scenarios cover navigation, definitions, connections, maps, and Reload.
Installed-wheel qualification checks packaged definitions and startup outside the
tooling checkout. See the [capture diagram](workspace-snapshots.mmd).
