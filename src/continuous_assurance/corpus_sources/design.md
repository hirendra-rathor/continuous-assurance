# Corpus Source Capture Requirements

These detailed-design requirements specialize the
[Corpus Source Loader architecture](../../../product/design/architecture-specification.md#corpus-source-loader).
They govern capture of committed corpus inputs, current corpus files, and reusable
Semantic Area resources for compilation, validation, and snapshot construction.

## Direct Model Selection

The [selected model workspace contract](../../../contracts/continuous-assurance/model-workspace.md)
requires direct loading from the prepared model root for personal and shared
models. Filesystem selection uses current files, requires no catalog or
Git state, and preserves local-file provenance. A Git checkout beneath the model
root does not implicitly select committed capture. The reader preserves the local evidence
locators declared by the selected layout. Capture of
model files does not acquire the source files cited by those locators.

The selected root and its context identify one modeler. The loader preserves the containment
of all captured members. Direct selection neither searches sibling modelers nor
infers enterprise catalog paths.

## Capture Ownership

For a context that selects a modeler, `repository_sources.modelers` checks the
package manifest before area or corpus member capture. The resolved package
supplies the complete area set; the loader must not consult a separately supplied area directory
as a replacement. A combined load rejects differing package references, contexts with different
area-supply methods, and additional area registries outside that set.
The package manifest joins the captured inputs, and its identity and revision
identify the supplied resources through snapshot qualification. Each captured context
retains its recorded package reference and complete declared member set, including
unavailable members and their governing area releases. By default these references agree;
Explorer can relax revision equality under the
[release supply contract](../../../contracts/continuous-assurance/corpus-interfaces.md#semantic-area-release-supply).
Modeler identity, area releases, and layout checks still govern interpretation.

The source loaders own acquisition and capture of the corpus and area members,
including model, profile, templates, and policies. `source_layouts` interprets
structure from the captured metadata and normalized Markdown; Semantic Area
interpretation and Corpus Markdown decoding retain their meaning and identity
responsibilities. Compilation and validation consume those captured inputs,
without rereading live files through the layout reader. Member paths must remain
inside their declared source boundaries after symlink resolution. Ordinary and
bounded readers share descriptor-relative acquisition: every opened component
refuses symlink traversal, and file reads and directory scans use the acquired
descriptor. Ancestors need traversal permission, while the captured directory
must be readable. On macOS builds without a search-only descriptor flag, one
descriptor-relative lookup uses `O_NOFOLLOW_ANY` to refuse links in every
component without requiring readable ancestors. Relative links may resolve
within the root and retain their bindings as captured evidence. On local NTFS,
the reader opens one name relative to its parent handle and inspects reparse
data on the opened entry. It follows only relative symbolic links within the
selection. Junctions can identify an explicitly selected model root, but
junctions and other unrecognized reparse points within a capture are rejected. Replacing a checked member with a link cannot redirect the
read outside that root. Filesystem captures require directory-entry spelling;
Git captures use tracked names, including their recorded Unicode spelling.
Metadata inspection uses the fixed Git tree and committed symlink targets, so
an absent working file does not erase its committed layout entry. Reading bytes
still uses safe working-tree descriptors and the checkout guards below.

All local readers enforce an 8 MiB file limit before allocating file content,
using the opened descriptor's size and a bounded read that also detects growth.
One source capture shares a 128 MiB byte budget and a 20,000-member budget across
corpus, supporting, modeler, area, policy, and tooling inputs. The member budget
bounds both captured file/link records and directory inventory entries, including
ignored entries encountered during discovery. These are work limits, so repeated
reads or inventories in one operation consume the same budget. Independent
operations start new budgets. Oversized inputs produce
`corpus.input-limit-exceeded`; usable independent captures remain available, but
the result cannot claim completeness. Lifecycle receipts use the same limits,
include non-Markdown files, and fail without returning a digest of partial input.
Mutable-resource receipts share their budget across every selected resource root.
Direct YAML and standalone layout reads enforce the same file bound.
Explicit repository and member selections are checked against the member limit
before sorting or acquiring readers. Guidance resolution shares one capture
budget across its configuration and Semantic Area manifests.

Directory spelling checks reuse an inventory within one reader. Its directory
identity and modification/change timestamps invalidate the cache after changes.
Inventory construction stops at the member limit before materializing an
unbounded list. Returning entries for traversal also consumes that budget, even
when a cached inventory or another symlink spelling supplies the same names.
The cache supplies spelling evidence only: every operation still
acquires authorized descriptors and performs no-follow traversal and file-type
checks. Git inventories use tracked spellings and the same member bound. Git
process output is drained concurrently with caps of 32 MiB on stdout and 1 MiB
on stderr, retaining the existing execution deadline and failure semantics.
These bounds apply before parsing output or retaining all discovered members.
On Windows the runner selects `git.exe` from an absolute directory on
`PATH` and passes the repository path as a separate argument. A Job Object
contains Git and its descendants through command completion or failure.
Git inspection enforces its time and pipe budgets without a job memory limit.

Committed corpus inputs record the checked-out repository commit ID and selected
tracked paths; the loader reads their bytes through filesystem APIs without
per-file digests. Each operation requires a clean checkout at acquisition.
The checkout must expose committed bytes without filters, identifier expansion,
encoding conversion, or line-ending conversion. Index flags that hide changes
(`assume-unchanged` and `skip-worktree`) are unsupported. The loader uses shared `repository_git` status and checkout-fidelity mechanics;
its guard owns corpus selection, diagnostics, and failure policy. It checks these
preconditions at acquisition and completion across the selected repository.
Before any working-tree status or diff, the shared Git execution boundary
checks tracked filter attributes in the selected checkout and every initialized
nested submodule. It rejects executable content transformations before Git can
refresh stale index metadata. This also protects source observation and revision
guards that do not require full byte fidelity. Submodules remain supported;
unchecked child configuration never receives recursive status execution.
This preflight permits up to 1,024 checkouts in one traversal. Tracked source
paths are bounded by the Git output byte caps, not the corpus-capture member
limit; source-status inspection does not capture every tracked file as corpus input.
The attack requires locally supplied Git metadata, such as a copied or archived
checkout; ordinary clones do not copy remote filter configuration. Index and
attribute inspection uses no content filters, and the existing stable-input
assumption covers the interval between preflight and status. Git inspection
disables hooks, filesystem monitors, external diff programs and text conversion,
while preserving environment isolation, replacement-object suppression, and no
lazy fetches. Before inspecting a checkout, CA checks the installed Git in a
private directory. It accepts the no-lazy-fetch option or a security backport
that demonstrably suppresses retrieval of a missing object. CA disables all Git
transports for inspection and reports an unsupported installation through both
the inspecting command and `ca modeler doctor`.
Operator-selected external model storage is checked when its own
Git status is required.
After compilation, validation, and snapshot qualification, it checks the commit
and Git status once before returning an accepted result, reading the commit
after status so a completed concurrent commit cannot make changed files appear
clean against a newer revision. A changed commit,
staged or unstaged modification, deletion, conflict, or non-ignored untracked
addition anywhere in a selected corpus repository fails the operation. No
intermediate build checkpoints are required. Ignored, untracked files cannot enter tracked-file discovery or reads.
These boundary checks do not detect changes that are subsequently undone and
do not provide an atomic filesystem snapshot. The operating assumption permits
that limitation. Immutable corpus publication capture requires committed inputs.
Local modeling, validation, review, and inspection may instead capture current
corpus files without Git metadata.
Semantic Area inputs always record local-file origins and relative paths,
including when the files are distributed with the engine. They do not record
the surrounding checkout's commit or deployment details. The caller MUST keep
local files unchanged during capture. Every downstream stage uses the captured
set; a later edit requires another invocation. This interface neither rechecks
concurrent edits nor promises an atomic filesystem snapshot. Local corpus
results cannot establish immutable corpus publication provenance. Independent
semantic review can accept a stable local candidate without publishing it.

Software-owned schemas and shared policy libraries remain resources of the
running software release. Development resources are local files; the process
assumes they remain unchanged, and prepared schema validators may be cached.
Restart Design Explorer or invoke a new command after changing those resources.
Recording the tooling checkout's `HEAD` does not make uncommitted resource bytes
reproducible.
Area bindings retain their own source identities instead of being recorded as
software resources merely because their files are colocated with the code.
The [exchange contract](../../../contracts/continuous-assurance/corpus-interfaces.md)
owns the serialized bindings and input records.

The model lifecycle layout captures `source.yaml` and optional `source-references.yaml` beside
the selected context as metadata, regardless of explicit Markdown file selection.
Their bytes and actual source locations pass through Source Facts; sibling
workflow records do not enter this capture.
