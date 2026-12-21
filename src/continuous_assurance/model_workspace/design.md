# Workspace Preparation

Workspace preparation MUST follow the [selected model workspace contract](../../../contracts/continuous-assurance/model-workspace.md)
without consulting an enclosing catalog. First-group creation may register a
model after source admission. Preparation MUST distinguish a non-Git directory
from a failed Git inspection.

## Preconditions And Result

The caller supplies the source directory, declared source scope,
modeler identity and optional package directory, and source Repository ID. The graph uses
the Repository title for the system unless the caller supplies a display title, and a canonical origin URL is retained when available. Reuse
preserves existing labels and checks the supplied Repository locator and binding.

1. **Selection and creation.** The rules for [selection and preparation](../../../contracts/continuous-assurance/model-workspace.md#selection-and-preparation)
   apply to both operations. Association writes only to the private registry.
   Creation also requires write access to the destination. Before any write, the
   modeler resolver must check the package and the shared schema validator must
   check the context. Preparation MUST also verify the declared identities and
   Repository association.
2. **Layout preservation.** New source and context metadata use the installed
   default. Existing layouts MUST survive reuse. Conflicts require explicit
   correction or a separate rebuild. Agent Tools selects the target commit at
   lifecycle entry.
3. **Result scope.** In the [preparation result](../../../contracts/continuous-assurance/schemas/workspace-preparation.schema.yaml),
   `ready` means setup only. The `created` list MUST identify additions relative
   to the model root and remain empty on unchanged reuse. Repository identity,
   canonical path and relative scope describe this invocation only. Saved
   metadata MUST omit host paths. Consumers MUST NOT infer a durable binding,
   immutable observation or completion from the preparation result.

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

The resolver MUST check all matching records in the user's
[private registry](../../../contracts/continuous-assurance/model-workspace.md#clone-registry-and-private-state)
so stale entries cannot hide a valid binding.

1. **Main worktree.** The registered Git common directory MUST match the
   worktree's own `.git` directory or identify the worktree through a separate
   Git directory's local `core.worktree` backlink, including for submodules.
2. **Linked worktree.** The common directory's worktree record MUST identify the
   root. The root's Git pointers MUST lead back to that record
   and common directory.
3. **Unique binding.** The resolver MUST skip stale candidates and reject
   multiple verified registrations with `corpus.workspace-ambiguous` before
   model access. The resolver MUST retain the clone ID, selected model and
   directory identities to detect reassociation or replacement even
   during compilation.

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

1. **Deployment.** Tests MUST use real schemas, the compact manifest and
   disposable roots for personal, shared, dedicated-repository and explicit
   non-Git models. They check CLI arguments, JSON and exit status from outside
   the source and use synthetic identity conflicts. Selecting the detailed
   reservation must neither substitute compact nor write files.
2. **Preservation.** Tests MUST compare bytes and modification times on reuse,
   including authored content and records. Coverage includes completion of
   missing metadata, every rejection code and preflight preservation of inputs.
   Permission and write failures that are unreliable to reproduce require
   deterministic injection.
3. **Clone identity.** Tests MUST compare bounded and Git discovery, returned
   roots and registry entries across main and linked worktrees, removal of the
   original worktree and a second clone of the same remote. Receipts MUST match
   the actual worktree. The CI case requires creation in an empty shared
   destination and association of another clone with the result.
4. **Transactions.** Tests MUST cover protected state, contention, process exit
   and retry after partial preparation. Valid entries and payloads
   MUST survive failure.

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
