# Workspace Preparation

Preparation implements the [selected model workspace contract](../../../contracts/continuous-assurance/model-workspace.md).
The shared resolver supplies the calling source worktree and selected model
directory. The combined first-group entry can register a new model after
source admission. Operators and agent skills consume the returned paths.
The operation consumes no enclosing corpus catalog. New-layout preparation reads
available Git facts and distinguishes a directory outside Git from an unavailable Git inspection.

## Preconditions And Result

The caller supplies the source directory, declared source scope,
modeler identity and optional package directory, and intended corpus, namespace,
Modeled System, and source Repository identities. Titles are derived mechanically
when omitted, and a canonical origin URL is retained when available. Reuse
preserves existing labels and checks the supplied Repository locator and binding.

Creation and association use the deterministic registry operations. Lookup
returns the active selection or a diagnostic. A reader can associate an
existing model by writing only to their private registry. Creating a model
also requires write access to the destination. Preparation validates the selected
package through the existing modeler resolver. It validates context
syntax through the shared schema validator and checks the declared identities
and Repository association before writing. New initialization writes source and context metadata
using the installed default layout. Repeating preparation preserves the declared layout. Agent
Tools selects the target commit at checked lifecycle entry.
Package or layout conflicts require explicit operator correction or a rebuild
in a separately selected workspace; preparation never rewrites old model data.

The result conforms to the [preparation result schema](../../../contracts/continuous-assurance/schemas/workspace-preparation.schema.yaml).
`ready` establishes setup readiness only. Paths identify this invocation under
the stable-input assumption; callers must not treat saved output as a durable
binding or an immutable source observation. `created` names additions relative
to the model root, and is empty when matching preparation makes no changes.
The transient result identifies the Repository, canonical repository path and
relative scope. Saved source metadata omits the host path. Neither establishes a
construction completion decision.

## Validation And Preservation

Preparation fails fast when a prerequisite cannot support a safe write. All
input and destination checks precede creation. Metadata must remain within
`model/`. A source directory or selected source scope inside the model is invalid.
The model directory must also be outside the source checkout. Source
eligibility and model-content validation belong to the source and validation tools.

Preparation rejects a container holding nested compact or detailed model payloads,
so a mistaken root selection cannot initialize an additional model beside them.
Other operator files beside `model/` are permitted. Setup validates all existing
context, source and evidence metadata together before creating a missing member.
It rejects symlinks and does not guess the binding of existing model content.
An interrupted initialization containing only valid setup metadata can be
completed on retry.

After preflight, preparation creates missing directories and installs a complete
new context without replacing any existing destination. It never rewrites
retained metadata or model content. An I/O failure may leave newly created
directories; its diagnostic identifies completed additions and tells the operator
to correct access or conflicts before retrying. Preparation removes temporary
context files after installation or failure and reports a cleanup failure with
the path that needs correction. Staging names begin with `.#workspace-`, so the
layout's editor-file exclusion also covers files left by interrupted writes.
A retry preserves those files and can install the missing context. Unsupported
atomic file installation is a write failure, not permission to overwrite the
destination.
Setup and Agent Tools share the atomic file publisher. It synchronizes the
complete file before installation and the destination directory afterward;
each caller retains its own containment checks and error diagnostics.

The operator declares single-writer operation and keeps selected resources and
roots stable. These checks do not provide an atomic multi-file transaction or a hostile
filesystem sandbox. A known change requires a new preparation.

## Registered model reads

An MCP session can read any model in the user's protected clone registry.
`registered_binding` matches a main worktree to its registered common directory
or its local `core.worktree` backlink,
or finds a linked worktree through the common directory’s worktree records and
verifies its reciprocal Git pointers. It checks every matching record so stale
registry keys and worktree records cannot hide the current binding. Multiple
verified registrations report `corpus.workspace-ambiguous` before model access.
The binding records the clone ID, the
selected model, and the filesystem identities of the directories used for capture.
Its `current` check lets the session discard work after reassociation or directory
replacement, including when the change occurs while compilation is running.

## Registry Transactions

The registry writer uses the existing protected-state and process-lock
facilities. It holds an exclusive operating-system lock on
`state/clone-registry.guard` across reading the registry, allocating or reusing the clone
ID, validating or preparing the destination, and atomically publishing the new
mapping. The model lifecycle's separate single-writer declaration still governs
authored content after preparation. A competing CA registration reports
`corpus.workspace-registry-busy` before destination mutation. An editor can
save changes while CA prepares the model. Before writing a changed mapping,
CA revalidates the file and uses the latest settings. If the file disappeared
or its clone mappings changed, CA reports the same retryable error and retains
any model files already prepared.

All CA writers of `config.json` must hold the same guard from read through
publication so concurrent updates to different sections preserve each other.
The guard remains in place across configuration file replacements. Retain it during
contention, since deleting it can let another writer lock a different file
under the same name. Registration stops before preparation and publication
if lock acquisition fails. Process exit releases the operating-system lock.
After acquiring it, the next writer can safely discard a previous writer's
staging file, including a partial JSON document.
It validates the staging path as protected state before removal. Readers
have no cleanup responsibility. Registration requires a filesystem that
supports process locking and atomic publication.

A failed preparation preserves the prior mapping and reports any files already
created.
For a new clone, deterministic ID allocation lets a retry with the same registry
reuse a partially prepared personal directory. Reuse still checks its metadata;
content is never adopted merely because its path exists. If intervening registry
changes prevent reuse, preserve the unregistered directory for operator inspection
rather than overwrite or delete it.

## Qualification

Use real schemas, supplied modeler manifests, and disposable filesystem roots
for the compact package. Cover a personal model in the CA home, a directory
inside a shared repository, the root of a dedicated model repository, and
explicit source/model directories outside Git. Use synthetic manifests for
identity conflicts, and verify that the detailed reservation fails without substituting
compact or writing setup content. Verify repeated preparation leaves
bytes and modification times unchanged, preserves authored model and record
files, and completes missing metadata. Cover every preparation rejection
code and verify that preflight failures leave existing content unchanged.
Inject inaccessible-path and write failures where host permissions cannot supply
a reliable scenario. CLI qualification establishes argument handling, JSON
results, exit status, and operation from a working directory outside the source.

Exercise creation from both the main and a linked worktree, including removal
of the originating feature worktree and independent registration of a second
clone of the same remote. Compare the returned roots and registry entries.
Exercise CI creation in an empty shared destination, then associate another
clone with the result. Failed or competing registrations must preserve valid
entries and authored payloads. Verify contention, release after process exit,
retry after partial preparation, protected-state rejection, and identity
agreement between Git-based and bounded discovery. A read from a different
worktree must find the shared model while verifying receipts against the
worktree actually checked.

## Recorded Source Boundary

`source_revision` checks the source Git root and selected model directory
for the compact model lifecycle and shared recorded model reader.
The source revision belongs to the declared source Repository. Git supplies one
whole-checkout status at each construction group entry and at reconciliation
entry and finish. Committed-source checks also verify HEAD, index fidelity,
model storage and available remote identity. The model can finish on accepted
working files without a verified commit. The lifecycle's
[storage observations](../../../contracts/continuous-assurance/model-lifecycle.md#model-storage-observations)
separate the producer's storage HEAD from a reader's verified publication commit.
The strict reader checks the selected checkout and remote identity. Source
observation remains distinct from preparation readiness,
semantic eligibility, Git history, and publication. The operator keeps the
selected source and model directories and their contents stable during the operation.
