# Corpus Source Capture Requirements

## Direct Model Selection

1. **Selected root.** The [workspace contract](../../../contracts/continuous-assurance/model-workspace.md)
   governs personal and shared models. The loader MUST use the selected context
   without searching siblings or catalogs. Filesystem selection captures current
   files with local provenance even in a Git worktree.
2. **Evidence locators.** The loader MUST preserve local evidence locators
   without acquiring the cited source files.

## Capture Ownership

The [loader requirements](../../../product/design/architecture-specification.md#corpus-source-loader)
and [release supply contract](../../../contracts/continuous-assurance/corpus-interfaces.md#semantic-area-release-supply)
govern capture.

1. **Package identity.** The loader MUST validate and capture the package
   manifest before member capture. It MUST reject mixed references, mixed supply
   methods and substitute or additional registries. Supplied and recorded
   references remain distinct through qualification. Unavailable members and
   their governing releases remain in the declared set. Downstream stages
   consume only captured inputs.
2. **Read boundaries.** The loader MUST open each component relative to its
   parent descriptor without following links and use acquired descriptors for
   reads and scans. Relative links may resolve only within the root. The loader
   retains bindings so a replacement link cannot redirect a checked read.
   Capture requires searchable ancestors and a readable directory. On macOS
   without a search-only flag, the loader MUST use `O_NOFOLLOW_ANY` to protect
   every component in one lookup.
3. **NTFS entries.** The loader MUST open each name relative to its parent
   handle and inspect reparse data on that entry. Only an explicitly selected
   model root can be a junction. The loader MUST reject internal junctions and
   unknown reparse points and follow only in-root relative symbolic links.
4. **Recorded spelling.** Filesystem capture uses directory entries. Git capture
   uses tracked names, including Unicode spelling. The loader MUST inspect
   metadata and committed link targets in the fixed Git tree so missing working
   files cannot erase layout entries. Byte reads MUST use guarded
   working-tree descriptors.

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
For [area and tooling provenance](../../../contracts/continuous-assurance/corpus-interfaces.md#semantic-area-release-supply),
area bindings MUST remain independent of software resources even when colocated.
Callers MUST keep local inputs stable during capture. Edits require a new capture.
Local candidates can undergo semantic review without establishing immutable
publication provenance. Development schemas and shared libraries must remain
fixed throughout the process because validators may be cached. Edits require a
Design Explorer restart or a new command. Tooling HEAD cannot identify
uncommitted bytes.

The model lifecycle layout captures `source.yaml` and optional `source-references.yaml` beside
the selected context as metadata, regardless of explicit Markdown file selection.
Their bytes and actual source locations pass through Source Facts; sibling
workflow records do not enter this capture.
