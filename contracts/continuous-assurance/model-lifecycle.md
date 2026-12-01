# Model lifecycle

The [workspace layout](corpus-layout-release-resources.yaml) separates captured model metadata from the
workflow records for the current attempt. The model context fixes the layout and package
selection. Each Perspective names its governing Semantic Area release.

The model lifecycle protocol uses `execution.basis: compact-model-lifecycle`
as its exchange identity. The Compact modeler selects this protocol; its package
identity and the protocol's exchange identity are separate.

## Captured metadata

`model/corpus-context.yaml` owns Corpus and Modeled System identities, namespace,
layout selection, modeler selection, Semantic Area declarations, and Perspective
releases and dependencies. Dependencies remain explicit; lower-level relationships
do not imply them. Tools may derive titles from supplied identifiers or manifests.
No synopsis is mandatory.

`model/source.yaml` owns Repository declarations and exactly one local source
binding. Each declaration has a stable ID, name, and title, with a canonical URL
when available. A missing URL prevents verification of immutable evidence that
requires it. The binding selects one declared Repository of the selected Modeled
System, repository-relative scope, available construction checkout facts and consent, and a verified target
commit when available. Other declared Repositories may supply immutable evidence
without becoming additional local checkouts. These declarations are distinct
from process-local checkout paths and from a successfully completed model basis.
A scalar scope selects the whole repository (`.`) or one existing directory. A named scope lists areas, each with a responsibility and one or more literal repository-relative directories or files. Paths may overlap across responsibilities. Inventory selects the union and each named responsibility constrains subject discovery within it. An authorized maintenance addition preserves the old scope in `last_success` and records the proposed union on the attempt. Passing completion qualifies the union. Repeating a qualified addition reuses existing coverage.

An unqualified SSH host such as `github-work` may be a local alias. Preparation
does not turn it into a canonical URL; supply the Repository URL explicitly when
immutable evidence needs one. Remote agreement checks compare available canonical
identities and do not invent a mismatch from an unresolved alias.

`model/source-references.yaml` owns the existing `source_reference` collection.
Preserve citation IDs and the local-file and immutable-locator alternatives. An
absent catalogue means no evidence anchors. Keep only cited or currently needed
anchors, including unfinished work; never generate one for every inventory file.
Choosing supporting evidence remains a semantic judgment even when tools assign
IDs and serialize path/range titles. Recording a target commit does not convert a
local-file reference into immutable evidence.

The source file is required and the catalogue is optional. The loader captures
both as explicit YAML members of the selected layout. Compilation validates their
schemas and resolves their declarations with the context as one identity set;
duplicate IDs, including identical duplicates, and unresolved references fail.
Every declaration retains the provenance of the file that supplied it. Member
bytes participate in candidate identity and must be committed when the caller
claims a model storage revision. Aspect and Relationship Claim references use this same set,
including reverse lookup from source evidence to claims.

Readers must exclude lifecycle records outside `model/`, including
`reconciliation.md`, `review.md`, and `maintenance.md`, from model content
and supplemental reading material. Capturing those files establishes only
which model files were read. Before presenting a model as currently qualified,
a reader must verify its completed attempt and validation result against the
current source, model, records, and governing resources. Independent review
and publication each require their own evidence. Design Explorer may display a
historical result under the [preserved-model browsing rules](corpus-interfaces.md#lifecycle-qualification).

## Model storage observations

The producer records storage through the existing `modelStorage` exchange.
During a committed-source lifecycle observation, a model outside Git records
`kind: local`. A model inside a Git worktree records `kind: external-git`, the
containing checkout's observed HEAD as `base_commit`, and the model's `path`
within that checkout (`.` for the repository root). Unavailable or unusable Git inspection
cannot silently become a local observation. These are observed provenance
facts, independent of the registry's personal or shared deployment choice.

`base_commit` records storage HEAD before the attempt writes its result; it
cannot name the later commit publishing those records. Authoring and
maintenance may work on uncommitted model files and keep storage HEAD stable
during their checks. A verified source baseline does not require publishing
the model to Git.

When a reader establishes current qualification for a model in Git, it also
claims committed storage: it verifies a clean containing checkout and checks
that the captured model members and required lifecycle records are committed
there. It reports that checkout's current storage commit separately from the
modeled source commit and the producer's `base_commit`. A failed storage check
cannot be relabelled as a currently qualified local model. The existing
inspection and preserved-model modes may expose readable files with their
limitations and no verified storage revision. This rule also applies when a
personal model happens to lie in a Git worktree; its directory name does not
exempt a storage claim from verification.

## Shared source inventory

`source-inventory.yaml` owns one selection policy and the latest checked
enumeration. It retains the existing `file_groups`, `boundaries`, `kind`,
`category`, `classification_basis`, `selection`, `selection_reason`, and
exact-file `regions` vocabulary. All selectors, boundaries, and returned paths
are repository-relative, including when the selected source scope is narrower.
Examination and its supporting findings belong to each group's Markdown handoff;
there is no common `examined` bit.

`paths` selects exact files. `directories` selects descendants recursively.
`globs` accepts POSIX components: `*` and `?` stay within a component and `**`
matches zero or more components. Reject absolute paths, traversal, unsupported
shell pattern forms, and traversal through symlinks. Literal selectors must lie
within scope; broad patterns are evaluated only inside that scope.

Exact-file exceptions outrank broad selectors. Among broad selectors the highest
integer `priority` wins, with zero as the default. Equivalent outcomes coalesce;
conflicting exact exceptions or equal-priority outcomes remain unresolved. Neither
file order nor inferred glob specificity changes precedence. Mixed-source regions
require exact file decisions. An unmatched reachable file remains unresolved.

`prune` contains explicit directory or glob exclusions with reasons. Apply these
before descending and retain one boundary per resolved root, without descendant
paths or an invented file count. Every directory with a dot-prefixed name is
automatically excluded at any depth, including when the selected scope lies
inside it. Retain the excluded directory boundary without enumerating its
descendants. This rule applies to live and committed inventories; it does not
exclude regular dotfiles such as `.editorconfig`. Git metadata, managed assurance
content, and the bound model root also remain hard boundaries. Apply exclusions
before probing descendant repository metadata, even if a directory is unreadable.
Nested repositories remain boundaries; links and special entries cannot become
source evidence. Ignore status alone
neither excludes source nor makes untracked content committed evidence. No
inclusion selector can bypass a hidden-directory boundary. For explicit pruning
policy, change the boundary rule before including its descendants.

Optional `group_selection` entries name groups and selectors and override only
selection and its reason. Use them only when declared profiles differ. The same
precedence rules apply, and an override cannot admit unsupported file kinds or
uncertain classification. The selected modeler's source policy determines which
groups differ. Citation checking evaluates the owning group's
effective selection, including every group that uses shared evidence.

The tool derives `enumeration_basis` from observed source, the actual policy,
selected resources, and the observed reachable tree. Committed observations use
Git's tracked paths, modes and object identities, with directory boundaries only
where tracked content exists. Submodule entries in the index establish repository
boundaries whether their directories are initialized or empty. Ignored files and
directories remain visible in live queries, but neither they nor timestamps or
inode numbers change the saved verification basis or boundaries. Exact selectors
must name a committed file or
fall beneath a committed exclusion boundary; an ignored local entry cannot
satisfy this check. Local-file observations retain metadata checks for the
caller-stable working files. Persist selectors and resolved
boundaries, not a second expanded membership ledger. Re-expand the common policy
and every group override before accepting `enumeration_complete`; the shared
claim is complete only when every profile is complete. Group queries report their
own completeness and verify against the same shared receipt. Changes in source,
policy, resources, or filesystem agreement make the saved claim unverified. An unreadable relevant subtree or
unaccounted entry prevents completeness. A fully excluded scope can have complete
enumeration with no eligible files: its boundary is accounted for, but no source
has been examined. Exact inclusions beneath that boundary remain policy errors;
a glob that matches no reachable file is not an inclusion claim. Local-file
observations apply to the caller-stable construction and never establish
an immutable baseline.

File, group, boundary, and summary queries are bounded. Their cursors bind the
current source and policy observation, and changes invalidate continuation.
Reported totals cover reached entries only. Maintenance re-expands membership at
its qualified B and T and accounts for scope/policy changes explicitly. An added
file or new content is never automatically examined, even under an unchanged
included directory.
Maintenance records each added responsibility/path pair in a `### Scope additions`
table with `Attempt`, `Responsibility`, `Path`, and `Status` columns. Rows identify
the owning attempt and use `pending` until the author completes the examination,
then `examined`. Completion requires an `examined` row for each addition on the
current attempt, so earlier examinations and pending prose cannot discharge new
obligations. The surrounding account retains the questions, evidence, affected
consumers, and conclusions that support the author's semantic self-review. Write
literal cell values and escape a pipe as `\|` when it occurs in a name or path.
Both B and T membership come from committed trees. Ignored local files remain
visible to filesystem inventory queries but do not become committed changes.

## Lifecycle and qualification

Use one `state.yaml` with fixed `phases`, `attempt`, `last_invocation`, and
`last_success` slots. A phase owns its author decision, stable method identity and producer,
semantic record, scope, resource selection, and completion receipt. Preserve each
completed phase's source observations and model/record check result when later
checks replace current validation. A phase label or directory is not proof.
Attempts and completed phases also retain distinct contributor IDs across
continuations. The successful baseline accumulates these IDs through maintenance
so a later review cannot mistake an earlier contributor for an independent
reviewer. Repeated contributions add no duplicate IDs; rebuilding starts a new
contributor set. This is conservative provenance, not a history of executions.

The attempt owns one mutating operation and its target, entry observation, current
checkpoint, outcome, and recovery action. Another operation cannot replace
unfinished work. Record a refused request only in `last_invocation`, preserving
the attempt, checkpoint, phase receipts, and successful baseline. Checks are
suboperations of their owning attempt. Explicit abandonment preserves obligations
in their semantic owner and requires rebuilding; it never qualifies partial files.

Require the caller to declare single-writer operation before shared record writes.
The coordinator supplies this declaration under its stated assumption. The CLI
neither checks for other sessions nor locks the workspace. If the declaration
or durable initial invalidation is missing, refuse edits. Atomically record
an in-progress attempt before changing candidate content. Qualification requires the
latest completed attempt and its matching validation receipt, so a crash between
writes leaves the candidate unqualified. Declare single-writer operation and verify
the owning phase before resuming. Re-examine retained edits since its saved progress.
A detected source change is terminal for unfinished modeling.

Receipts bind the captured candidate and semantic records to their bytes and
identify the governing resources used by the operation. Retain the paths of semantic
records covered by a receipt, without an agent-authored file-hash ledger. Do not
hash `state.yaml` or `validation.yaml` recursively into their own authority.
Exclude host paths from receipts carried in the model. Source metadata and every layout member
participate; ignored editor files and process-local state do not.

A resource receipt for a released installation records the Corpus Layout, modeler identity and revision,
and the Semantic Area and Area Layout versions selected from that modeler.
A released wheel supplies immutable code and bundled resources. A rendering
fix or code relocation can change the producing or consuming software release
without changing this selection. Keep the release that actually ran validation
with its result. A maintenance baseline retains that release because later
attempts can replace `validation.yaml`. When a release corrects a validation error, revalidate the
affected models before attributing a pass to the corrected check.

An explicitly supplied local modeler binds its manifest, definitions and methods
by content. Locally supplied tooling binds its schemas, policies, shared methods
and selected layout definitions. An editable development runtime also binds its
Python source. These additional digests identify mutable inputs without recording
host paths. Inventory and review records use a compact key derived from the
resource selection. When the declared layout stores an aggregate resource digest, verify that
digest against the governing resources and validator sources it covers. Each saved receipt uses
the rules of the layout that produced it.

`validation.yaml` retains the current source, model, and record check categories,
coverage, skipped checks, limitations, actionable diagnostics, and checked basis.
It has no per-attempt report directory or mutable report-reference chain. The
current qualification binds this result to a completed attempt, candidate,
resources, source revision, and storage observation. Publish completed state last.

Public digests establish association, not evidence that checks ran. Trusted
qualification additionally requires a private receipt in the operator's
[local validation directory](model-workspace.md#prepared-roots-and-ownership).
Bind that receipt to the check purpose, selected directory identities, complete
state apart from diagnostic-only invocation status, validation bytes, and their
candidate/resource basis. Reusable model checks and maintenance baselines need
their own local receipts; a later operation cannot authenticate an inherited
baseline merely by preserving it.

Publish each local receipt only after its real passing checks and stable inputs.
Qualification additionally requires durable completion. A copied or imported
model has author-reported validation until the operator explicitly runs `lifecycle verify-local`. That
operation checks current source/storage applicability, governing resources, model
policies, semantic records, and input stability before writing private provenance.
It does not rewrite model records or authenticate the author's identity or
semantic judgments. A failed or unavailable required check cannot establish
qualification. Readers compare existing provenance without creating files or running policies.
Inspection may expose the author's claim separately, with no trusted qualification.

Neither a candidate target T nor a previous successful baseline B substitutes for
current qualification. Local observations may support bounded authoring but
cannot establish a committed maintenance baseline. Graph inspection can expose readable scopes and their limits.

Reconciliation establishes the first baseline only after all four construction
receipts, stable committed source, whole-candidate conformance, record checks, and
semantic completion agree. A successful whole-scope maintenance operation advances
it; independent review remains separate. Maintenance verifies B is an ancestor of
T, with equality allowed, and checks the present candidate against B before a new
attempt. Continuation checks its partial checkpoint instead. Failure retains B's
receipt and unfinished work; this is evidence of earlier completion, not a backup
of the earlier model bytes.

The current review retains originating reviewers, independence, original
candidate/scope/resources, and the new reviewer's reuse or change judgment for
carried conclusions. A new aggregate review explicitly supersedes its predecessor.
State binds its identity and current Markdown receipt. Changed candidate or
resources make applicability stale until re-review; producer identity or an LLM
change alone does not imply a schema change.

## Fixed owners and formats

The managed set has at most thirteen files. Create each file when its first
consumer needs it and replace that same path on later executions. Model Facet
Markdown and explicitly requested diagnostic exports are outside this bound.

| Owner | File and retained information |
| --- | --- |
| Preparation and selected modeler | `model/corpus-context.yaml`: graph identities, schema/layout, modeler and Perspective releases, explicit dependencies. |
| Source binding | `model/source.yaml`: Repository declarations, selected scope, original checkout facts and dirty-source consent, and verified candidate target T when available. |
| Evidence selection | `model/source-references.yaml`: chosen citation identities and locators. |
| Common eligibility | `source-inventory.yaml`: selectors, exclusions, qualifications and current enumeration basis. |
| Lifecycle tool | `state.yaml`: phase receipts, one attempt/checkpoint, last refusal and last successful whole-scope B. |
| Four construction groups | `construction/<group>/handoff.md`: original declared subjects, examination dispositions, relationship coverage, self-review, shared depth limits, and concrete deferred obligations. |
| Reconciliation | `reconciliation.md`: current cross-group identity, support, dependency decisions and finding dispositions. |
| Independent reviewer | `review.md`: current assessment, explicit supersession, conclusion origins and reuse judgments. |
| Maintenance | `maintenance.md`: cumulative still-relevant amendments, affected scope, discovery, pending work and recovery consequences. |
| Deterministic checks | `validation.yaml`: current source/model/record checks and qualification; no redundant pass history. |

Use YAML for normalized facts and authority that tools validate and maintain.
Use Markdown for examination, semantic decisions and recovery reasoning that
downstream authors and reviewers must understand. Tools serialize selected
evidence and author decisions; they do not generate a mandatory synopsis or infer
semantic completion from file counts. Do not duplicate a fact already owned by
another record unless it is evidence binding an earlier phase or baseline.

The executable schemas are [shared inventory](../agent-tools/schemas/source-inventory.schema.yaml),
[state](schemas/model-lifecycle-state.schema.yaml),
[validation](schemas/model-lifecycle-validation.schema.yaml), and their
[typed evidence definitions](schemas/model-lifecycle-common.schema.yaml). Typed source
observations bind a phase to the working files it examined.
An observation records the available checkout facts. A verified committed
basis also records binding agreement. Evidence read from disk retains its
local-file origin.

Construction owns its original handoff. Subsequent operations verify that record's
digest and preserve it, retaining their current amendments separately. An explicit
reconstruction of that group can replace its handoff through a new owning attempt.
Reconciliation and review bind their selected groups in addition to repository
scope. All four groups must be reconciled to establish B for the declared source coverage. Review
conclusion origins retain their original scope even when a later aggregate review
uses a different scope.

In semantic records, the `.assurance/` prefix identifies a model-relative link.
The record reader resolves `.assurance/model/source.yaml` as `model/source.yaml`
inside the selected model directory without looking in the source checkout. Other
relative links name source entry points. A source directory named `model` or
`construction` does not change that meaning. Inline code is explanatory text,
so naming a future `reconciliation.md` does not require its existence. Links to
records must resolve, except the current `validation.yaml` that the operation
is about to create. Retired report targets cannot supply evidence.

Atomic replacement uses a unique `.#model-lifecycle-` staging name for each write
in the destination directory. Normal completion removes that file. Interrupted
staging files remain excluded by the layout's editor-file rule; another write
preserves them because it cannot establish whether their writer is still active.
After establishing exclusive access, an operator may remove those unpublished
remnants. They are neither managed records nor authority sources. Unique names
preserve atomic publication if writers overlap, but do not prevent lost updates
or replace the exclusive-access precondition.
The writer synchronizes file content before replacement and the destination
directory afterward. Failure to synchronize initial invalidation refuses candidate
edits, even if the new state file is already visible in the live filesystem.

## Rebuild and version selection

Each Perspective records its governing Semantic Area release and dependencies. Before editing a
candidate, compare the selected package, Semantic Areas, workflow, and layout with the recorded
resources. A different executor can continue when those contracts agree. If the resources have
changed, the workflow reports the mismatch and preserves the candidate.

For an independent fresh build, preserve the original candidate and use a
second source clone with its own model association. Run preparation and
construction there with the selected resources.
