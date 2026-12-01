# Selected Model Workspace Contract

A user can associate a Git clone with one active model directory. That
directory contains `model/` and the lifecycle records that accompany it.
The [workspace layout](corpus-layout-release-resources.yaml) defines its
members. Under the [model lifecycle contract](model-lifecycle.md#captured-metadata),
`model/corpus-context.yaml` identifies the Corpus, Modeled System, modeler,
and Perspectives. `model/source.yaml` identifies the Repository, scope, and
source observations. Both files travel with the model.

## Clone Registry And Private State

CA identifies a clone by the canonical absolute path of its Git common
directory. All linked worktrees resolve to the same key. Independent clones at
different locations have distinct keys even with the same name, origin URL,
branch, or commit. The source used for modeling or validation is still the
worktree supplied by the caller.

The shared resolver removes relative components and resolves symbolic path
components to their physical directory. It retains filesystem entry spelling
where authorized access permits it. Case and Unicode variants compare equal
only when filesystem identity confirms that they name the same directory;
text normalization alone cannot merge two entries. Bounded readers use the
same comparison without listing unrelated ancestors. Git-capable callers
obtain the common directory with
`git rev-parse --path-format=absolute --git-common-dir` in the selected worktree,
ignoring inherited Git environment overrides. Before returning or changing a
clone's model, CA verifies that the worktree contains the common directory as
its own `.git` directory or that the clone's administrative records point back
to the worktree. First-time registration uses the same check before allocating
storage. Corpus MCP identifies the main worktree from the registered common directory
and linked worktrees from its administrative records. It verifies the selected
worktree’s Git metadata against that record before opening the model.

The key identifies a location, not a clone generation. Moving a clone requires
explicit association at its new location; the former entry does not move or get
pruned automatically. Recreating a clone at the same location reuses its
selection, subject to the normal source-binding and private-receipt checks.
Several clones may explicitly select the same model directory; each retains its
own registry entry and receipt scope. Model writes retain the lifecycle
requirement to declare single-writer operation.

CA stores the user's configuration in `~/.continuous-assurance/config.json`.
CA manages the `clones` section when it creates or associates a model. A
configuration without this section has no registered clones. Registration
preserves every other top-level setting. In this example the first clone has
a personal Flask model and the second uses a shared checkout.

```text
~/.continuous-assurance/
├── config.json
├── models/
│   └── flask-01/
│       ├── model/
│       ├── state.yaml
│       └── validation.yaml
└── state/
    ├── clone-registry.guard
    └── validation/
        ├── flask-01/
        │   └── model-check-<receipt-key>.receipt
        └── flask-02/
            └── model-check-<receipt-key>.receipt
```

```json
{
  "clones": {
    "/home/alex/src/flask/.git": {
      "clone_id": "flask-01",
      "model_directory": "/home/alex/.continuous-assurance/models/flask-01"
    },
    "/home/alex/team/flask/.git": {
      "clone_id": "flask-02",
      "model_directory": "/home/alex/team/assurance-models/models/flask/compact"
    }
  }
}
```

Each entry records only the readable `clone_id` assigned by CA and the
canonical absolute `model_directory`. The ID is a single directory-name
component, unique in the user's registry, and survives reassociation. Personal
and shared are deployment choices. Both use the same entry format, with no
storage type to supply or infer.

CA creates its home and managed personal-model container with owner-only access.
On POSIX it uses `0700` for these directories and `0600` for the configuration,
staging file, and guard. The protected container keeps personal model
contents private without changing the access
policy of an explicitly selected shared directory. Before using private state,
CA rejects symbolic links and Windows reparse points in its path. POSIX checks
require operator ownership, a regular `config.json` with no permissions for
other accounts, and ancestors that another account cannot replace. These checks
also apply to a configuration created before the first registration. Windows uses
the existing protected-state handle checks and trusts the operator's profile
ACLs; POSIX mode bits do not establish Windows ownership. Unsafe registry state
is an error and cannot authorize model selection.

Every model selection keeps the CA home, its registry files, the personal-model
container itself, and the private `state/` tree available for CA. This also
applies to saved associations and explicit destinations outside Git. For a
new destination, CA checks existing ancestor identities so a spelling alias
cannot place model files under private state. An operator can reassociate a
clone with a valid model to recover from an older overlapping selection.

## Selection And Preparation

From any worktree, `ca associate-model <model-directory>` selects an existing
model for the clone. On an already associated clone, this same command replaces
the selection after validating the destination; it preserves both model
payloads and the clone ID. The modeling CLI accepts `--model-directory <path>`
when a producer supplies a destination before construction. A creation request
with no destination uses the existing association if one is present.

| User's operation | Required outcome |
| --- | --- |
| Create a model in a fresh clone, from any worktree | CA allocates `models/<clone_id>/` in the user's CA home and registers it. There is no location prompt or change to the source checkout. New worktrees can use the model immediately, and removing the originating worktree preserves it. |
| Associate a shared model | CA checks the existing model's layout and declared source binding and registers its directory in place. It can be a directory inside a shared repository or the root of a dedicated model repository. Association does not copy, move, publish, or attest to the model. |
| Create with an explicit destination, including in CI | CA creates the named model directory in a prepared parent, initializes an empty destination, or opens the matching model already there, then registers the selection for the clone. It reports an unusable destination and fails without allocating a personal model. The operator arranges the shared checkout and publication. |
| Open, browse, validate, or continue work | CA resolves the existing association from the calling worktree. If none exists, CA explains how to create or associate a model. If the registered path is missing, inaccessible, or conflicts with the source binding, CA identifies the failed selection. Lookup alone leaves the registry, source, and model untouched. |
| Change an existing selection | Only explicit reassociation can replace a different registered directory. It preserves both model payloads and the clone ID. A creation request naming a conflicting destination reports the active selection. A separate clone can retain a different model simultaneously. |

Deterministic CA code performs Git discovery, allocates IDs and directories,
validates paths, and writes the private registry. Matching requests are
idempotent. Concurrent registrations must preserve other entries and produce
only one active selection for a clone. A failure must leave the last valid
association intact and allow a retry without overwriting existing model
content. CA updates the registry atomically after checking the destination. An
unreadable or malformed registry is an error. A read or a failed
association must never create a replacement model.

When a mapping changes, CA reads `config.json` again after preparation to retain
settings saved in the meantime. If the file was removed or the clone associations
changed, CA preserves the edit and reports `corpus.workspace-registry-busy`.
Otherwise CA writes the complete configuration to `config.lock`
and publishes it by renaming the file to `config.json`. A matching
registration skips staging. If a writer exits before the rename, the next registration
discards the interrupted write under the exclusive lock on
`state/clone-registry.guard`. Lookups continue to use the published registry.

CI jobs that reuse a source path and user profile reuse that profile's
association. A job requiring an independent model uses an isolated user home
(`HOME` on POSIX or the user profile on Windows) and an explicit destination.
It prepares that environment before launching CA and retains or discards the
job's private state under its normal runner policy. This uses the same registry
operations; there is no automatic reset or registry-pruning operation.

The model directory must be disjoint from the clone's source worktrees and
Git metadata. CA neither creates nor discovers a source-side `.assurance`
directory, symlink, or submodule. Selection requires no `.gitignore` edit
or search of sibling worktrees. CLI, skills, Design Explorer and MCP use the
same clone association. A published association authorizes
MCP reads from any chat connected under the operator’s CA profile. A verified
Git worktree is required for this interface. MCP verifies a main worktree
through its registered `.git` directory or a local `core.worktree` backlink,
including submodule checkouts. A separate Git directory without a verifiable
backlink returns `corpus.workspace-layout-unsupported`. The operator can select
a linked worktree or configure `core.worktree` in the registered clone's local
Git config. A bounded read of a supplied `.git` pointer can identify this
diagnostic, while model access requires verification from registered metadata. For a source directory outside
Git, CLI operations use
`--model-directory` for that explicit selection during construction,
continuation, validation, local verification, and browsing. For Git sources,
the flag must agree with the registered selection; it cannot bypass it.
Failed Git discovery in a worktree must report the failure before choosing a
model. Readers establish their applicable access boundary before inspecting the
selected model or reporting its existence, layout, or binding failures.

## Prepared Roots And Ownership

Preparation accepts the source scope, modeler resources, and intended Corpus,
Modeled System, and Repository identities. It returns canonical source and
model roots. Before accessing model contents, each caller must have authority
for the selected roots. Preparation checks accessibility, layout, and declared
identities before writing. Existing content or a conflicting identity cannot
be adopted as an empty destination. A matching retry preserves existing bytes
and creates only missing setup members. A new context records the supplied
identities and has no invented Perspectives, Facets, or Source References.

Each operation keeps its selected roots fixed. Model members must remain
within their declared root. Reads and directory scans open components relative
to retained directory descriptors, refuse link traversal at open, and preserve
safe internal relative-link evidence. The caller keeps source files and
resources stable and declares single-writer operation for model writes. Sharing
a directory across worktrees does not establish concurrent write access.
Reconciliation checks the construction basis. Maintenance checks its own
baseline and target. Shared selection does not create a separate attempt or
baseline for each worktree. During unfinished construction, continue against
the stable construction source; invoking a source-changing continuation from
another worktree has the same terminal consequence as changing that source
in place. Read-only inspection does not mutate the attempt. A branch-name
change at the same commit alone is not a source change.

The model follows the source commits established by its successful lifecycle
operations, with no implicit preference for the main worktree's branch.
Maintenance can advance B only to a descendant T, including B itself. After
advancing to a feature commit, maintenance from a main branch that does not
contain B is refused and preserves the model. Use a second clone to experiment
with another model without advancing this shared baseline.

A private receipt under `state/validation/<clone_id>/` identifies the check
purpose and records the absolute source worktree and model paths that were
checked. These paths remain inspectable after reassociation. Verification
checks the directory identities, purpose, and validated record under the
[lifecycle rules](model-lifecycle.md#lifecycle-and-qualification). Reassociation,
another worktree, or a copied model cannot transfer that evidence. The model's
own `state.yaml` and `validation.yaml` remain portable. For an explicitly
selected source outside Git, CA keeps the receipt directly under
`state/validation/`, keyed to the checked source, model, and purpose.

## Source Eligibility And Provenance

Explicit scope and the selected modeler's source profile determine semantic
eligibility within the selected source directory, subject to hard exclusions.
Every dot-prefixed directory is excluded from source inventories at any depth,
including a selected scope inside a hidden directory.
Regular dotfiles remain candidates. When establishing committed evidence, exclude ignored untracked files.
Inventory records inclusion and exclusion dispositions and distinguishes
enumeration from examination; unreadable scope leaves enumeration incomplete.
Git metadata and prepared managed model output, including aliases resolving into
that model, are also excluded. Model records and caches cannot become evidence
about the modeled source system. Inventory exclusions do not relax whole-repository
cleanliness checks: an unrelated hidden directory still participates in those
checks under the committed-source rules below.

### Committed-Source Boundaries

Construction reads a directory on disk. Use Git, when available, to observe
the branch or detached HEAD, commit when one exists, and a single dirty flag.
Check the whole source worktree. An explicit scope narrows the investigation
within that worktree. Consent to model uncommitted files belongs to the
original source binding. A directory outside
Git, an unborn HEAD, or consented dirty files can support construction and
reconciliation. Only verified clean Git observations can establish a maintenance
baseline. The existing source-fidelity checks apply to that claim; model
storage follows the [storage-observation rules](model-lifecycle.md#model-storage-observations).

When preparation and construction run separately, checkout facts from setup
are provisional until the first group starts. Admit the current files at that
entry. A refused first entry can be retried after the user corrects its cause.
Check source once at each construction-group entry, including resumption. The
group completion receipt retains its entry observation. Reconciliation checks
at entry and finish. A hard stop leaves the existing start open. If a later
boundary establishes a source change during unfinished work, retain the partial
model for inspection and require deletion and fresh construction to continue.
A source change after completion affects currency and maintenance eligibility.
A change reverted between observations, or further edits to already dirty
files, may be undetectable. The caller keeps source stable and assumes exclusive
model access. Working file contents are always read from disk.

### Local Source References

A local Source Reference names a declared Repository and a path relative to the source root. The
[source catalogue](model-lifecycle.md#captured-metadata) carries these anchors. The path must
resolve within the selected scope and outside Git metadata and managed model output. The
repository binding identifies the local checkout.

Omit `lines` to identify the file. When present, its one-based range includes
both endpoints and counts LF-delimited lines. The checker must confirm
`start <= end`, file existence, readable bytes, and the range's bounds. JSON
Schema checks field shapes, positive line numbers, and portable relative-path
syntax; it cannot establish those filesystem and binding conditions. A valid
locator does not prove that the source supports the associated claim.

The existing `id`, `title`, `uri`, `revision` form remains available for evidence
that actually has an immutable revision. A local reference cannot add `uri` or
`revision` to imply that property.

Facet evidence continues to link the Source Reference's identity using
`corpus:<id>`. Authoring and reading adapters must preserve the local-file origin
when carrying that context into graph facts and snapshots. Following a local
locator later may encounter changed files; it does not replay the consumed bytes.

## Maintenance Baseline And Result

The lifecycle state records the last successful whole-model baseline and the source commit it
describes. Maintenance checks the candidate, semantic records, source scope and governing
resources against that baseline before applying an update. Only successful completion through
validation and the final source check can advance the modeled commit. Interrupted work retains
its checkpoint and outstanding obligations. See
[lifecycle and qualification](model-lifecycle.md#lifecycle-and-qualification) for the receipt
and continuation rules.

## Validation, Review, And Publication

The compiler and integrity policies check the selected model in personal or
shared storage. Setup can leave an empty set of Perspectives ready for construction. Qualification
applies to the captured model and its governing resources. Independent review assesses semantic
claims against their declared scope and evidence. Operators decide whether to publish the
accepted model and its records at a Git revision.
