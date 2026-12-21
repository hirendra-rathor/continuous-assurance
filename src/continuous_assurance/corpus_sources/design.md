# Corpus Source Capture Requirements

## Direct Model Selection

1. **Load the selected root.** Follow the [workspace contract](../../../contracts/continuous-assurance/model-workspace.md)
   for personal and shared models. Use its context without searching siblings
   or catalogs. Filesystem selection captures current files with local
   provenance even in a Git worktree.
2. **Keep evidence separate.** Preserve local evidence locators without
   acquiring the cited source files.

## Capture Ownership

Apply the [loader requirements](../../../product/design/architecture-specification.md#corpus-source-loader)
and [release supply contract](../../../contracts/continuous-assurance/corpus-interfaces.md#semantic-area-release-supply).

1. **Fix the package before member capture.** Validate and capture its manifest.
   Reject mixed references, mixed supply methods and substitute or additional
   registries. Retain supplied and recorded references separately through
   qualification. Keep unavailable members and their governing releases in
   the declared set. Downstream stages consume only the captured inputs.
2. **Confine reads.** Open each component relative to its parent descriptor
   without following links. Use acquired descriptors for reads and scans.
   Resolve relative links only within the root and retain bindings. A
   replacement link cannot redirect a checked read. Require searchable
   ancestors and a readable capture directory. On macOS without a search-only
   flag, use `O_NOFOLLOW_ANY` to protect every component in one lookup.
3. **Check NTFS entries.** Open each name relative to its parent handle and
   inspect reparse data on that entry. Permit junctions for an explicitly
   selected model root only. Reject internal junctions and unknown reparse
   points. Follow only in-root relative symbolic links.
4. **Respect recorded spelling.** Use directory entries for filesystem
   capture and tracked names, including Unicode spelling, for Git. Inspect
   metadata and committed link targets in the fixed Git tree so missing
   working files cannot erase layout entries. Read bytes through guarded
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
keep area bindings independent of software resources even when colocated.
Callers MUST keep local inputs stable during capture. Reinvoke after edits.
Local candidates can undergo semantic review without establishing immutable
publication provenance. Development schemas and shared libraries must remain
fixed throughout the process because validators may be cached. Restart Design
Explorer or run a new command after edits. Tooling HEAD cannot identify
uncommitted bytes.

The model lifecycle layout captures `source.yaml` and optional `source-references.yaml` beside
the selected context as metadata, regardless of explicit Markdown file selection.
Their bytes and actual source locations pass through Source Facts; sibling
workflow records do not enter this capture.
