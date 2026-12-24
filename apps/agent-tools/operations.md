# Using Agent Tools

Agent Tools provides commands for inspecting a system model, examining
source changes and managing modeling work. Before running the examples,
activate the toolkit environment on
[macOS or Linux](../../docs/user/install-toolkit-on-macos-and-linux.md#activate-the-toolkit-environment)
or [Windows](../../docs/user/install-toolkit-on-windows.md#activate-the-toolkit-environment).
A modeling worker runs the same commands through its assigned Python
interpreter.

Run `ca modeler --help` to list the available operations. For a modeling
run, [workspace preparation](workspace-operations.md) establishes the
source and model directories. Allow only one writer per model.
The [lifecycle operations](model-lifecycle-operations.md) cover inventory,
checkpoints, validation, completion and resumption.

## Inspect a selected model

1. **Select the model and its roots.**
   `ca modeler workspace inspect --source-directory PATH --model-directory PATH --allowed-root PATH`
   validates and captures an explicitly selected model. Repeat `--allowed-root` for
   every directory the operator authorizes. Paths must be absolute. This command
   uses the same bounded acquisition and shared reader as MCP, without modifying the
   selected model or its validation records.

   Access and source-association failures stop capture. The shared reader owns layout,
   modeler, metadata, recorded-evidence, and compilation checks. Agents invoke the
   operation and interpret its results rather than devise equivalent checks.

2. **Interpret the capture.** The result identifies the model and capture, recorded
   qualification, progress, and compilation diagnostics. `association` distinguishes
   a checked repository identity from an unverified association when comparable
   identity is unavailable. `checkout_verified` is false because this operation does
   not launch Git or establish maintenance authority. Ready means readable content
   exists. Readiness alone does not establish that the model is complete or freshly
   validated. The capture expires when this command exits. Use MCP to retain it for
   queries.

## Read files

1. **Select the files.** The selected root may be reached through a directory link,
   including `/tmp` on macOS. Absolute file paths may use that same alias. Member
   paths below the root must remain inside it without traversing a symlink. The
   reader opens each member through the selected directory and checks the file type
   on its open handle.

   ```sh
   ca modeler files read --root /absolute/repository README.md --max-bytes 128000
   ```

2. **Read budget and harness limits.** `--max-bytes` accepts values from 1,024 through
   128,000 bytes and defaults to 12,000 when omitted. The byte budget includes
   metadata and the cursor. The executing agent chooses a supported value for the
   current read and supplies it explicitly when overriding that default. Configure
   the harness's output and history retention limits to accommodate the response,
   including enclosing calls and wrapper text. Bytes and tokens are different units.
   A supported byte limit may still exceed the harness's capacity. Page size has no
   effect on which governing instructions must be read.

3. **Read and continue each page.** Read returns unchanged text in
   `segments[].text`, with file and line locations. Follow `next_cursor` with the
   same paths and root until `complete` is true. A long line may span pages. Its
   start column locates the continuation. Keep inputs stable across pages. Each call
   seeks to the byte position in the cursor. Columns count Unicode code points, and
   LF advances the line, including the LF in a CRLF pair. The reader reports invalid
   UTF-8 when it reaches that byte. If an older cursor contains only a character
   offset within a file, restart the read without `--cursor`.

Errors are JSON on stderr with stable codes and exit status 2. Success prints one
JSON result and exits 0.

Record writes stage and publish within one open parent directory. Initialization
refuses an existing destination, and replacement publishes one complete file. Keep
competing writers out for operations that depend on several files or pages agreeing.

## Examine Committed Changes

Supply the verified Repository identity, its prepared Git worktree root, and full
commit IDs in `SOURCE_BASELINE` and `SOURCE_TARGET`. B must be an ancestor of T or
equal T. The workflow establishes baseline trust and performs entry/completion
source checks. These operations report committed evidence without testing the
working directory again. Git must support `--no-lazy-fetch` and `--attr-source`. An
unsupported control fails explicitly.

Committed reads isolate global and system Git configuration, including global
`safe.directory` entries. Use a checkout owned by the executing user, or run as its
owner. A binding or object-read failure retains Git's bounded diagnostic. Correct
that reported configuration, ownership or object problem before retrying.

Paths are repository-relative and literal, including names containing spaces or
wildcard characters. `--root` defaults to `.`. Repeat `--exclude` for verified
managed-output paths inside the repository. No blanket `.assurance` exclusion is
inferred.

1. **Start with the endpoint file changes.** The default
   `--view files` compares the B and T trees. It does not traverse intermediate
   changes for a maintenance worklist.

   ```sh
   ca modeler git changes \
     --repository repo:example --repository-path /absolute/source \
     --baseline "$SOURCE_BASELINE" --target "$SOURCE_TARGET" \
     --root src --exclude src/prepared-model --max-bytes 12000
   ```

2. **Interpret changed paths and read target files.** Renames across the selected boundary
   retain both paths and their individual `in_scope` values. Compare old and new
   locators before deciding which modeled identities or claims need attention. A
   similarity score alone cannot decide that.

   Changes wholly outside the selected scope or inside its exclusions are discarded
   before qualifying their names. Every retained before/after name must satisfy the
   portable path contract, including the other side of a boundary-crossing rename.

   Rename similarity uses blob contents independently of attribute files and custom
   diff drivers. When endpoints differ, nonempty Git `info/attributes` overrides are
   unsupported because Git cannot bypass them without changing the repository. The
   operation reports that condition and leaves the file in place.

   Read current target files with `files read`.

3. **Use history for a remaining ambiguity.** If a specific ambiguity remains,
   request bounded history for selected file paths and retain the reason.

   ```sh
   ca modeler git changes \
     --repository repo:example --repository-path /absolute/source \
     --baseline "$SOURCE_BASELINE" --target "$SOURCE_TARGET" \
     --view history --path src/old.py --path src/new.py \
     --reason "Determine whether the moved handler retained the earlier implementation" \
     --max-history 50 --max-bytes 12000
   ```

   History reports matching parent comparisons, including merge parents. It can include
   side-branch commits authored before B when they became reachable by T. It does not
   follow renamed paths automatically. Request additional old names only when the
   investigation needs them. Reverted intermediate edits do not become endpoint work
   merely because history reports them.

4. **Old-version evidence.** For old-version evidence, batch up to 100 explicit B
   paths. Deleted and renamed files remain readable under their baseline names.

   ```sh
   ca modeler git before \
     --repository repo:example --repository-path /absolute/source \
     --baseline "$SOURCE_BASELINE" --target "$SOURCE_TARGET" \
     src/old.py src/deleted.py --max-bytes 12000
   ```

   Concatenate each path's `text` entries in response order. Source positions and
   original line endings are preserved. This command reads local blobs in batches after
   checking their sizes. It does not create a temporary checkout or file. Tree metadata
   lookups do not enumerate a selected directory's contents, including when the same
   batch also selects one of its descendants.

   Absent paths, directories, symlinks, submodules, unavailable objects, oversized
   blobs, NUL-containing binary data, and non-UTF-8 content have explicit `state`
   values without text. `content_complete` is false when any selected path cannot
   supply text or the retained segments are limited.

Both commands use `--limit` (default 25), `--max-bytes`, and `--cursor`. Follow
`next_cursor` until `complete` is true, keeping the source binding, revisions,
selections, and analysis limits unchanged. Each page repeats bounded Git work
against the immutable commits. There is no saved session. Restart without a cursor
after preparing previously unavailable baseline objects.

`analysis_complete` on changes and `content_complete` on old reads remain separate
from page completion. Limited results print JSON on stdout with exit status 2 so the
caller can inspect their qualifications. A complete selected analysis exits 0 even
when more pages remain. Fatal errors print JSON on stderr with status 2.

The shared work limits are positive integers. The table gives their defaults and ceilings.

| Option | Default | Maximum |
| --- | ---: | ---: |
| `--max-records` | 10,000 records or text segments | 100,000 |
| `--max-history` | 200 reachable commits | 2,000 |
| `--rename-candidates` | 1,000 | 2,000 |
| `--max-blob-bytes` | 1,048,576 bytes per baseline blob | 16,777,216 |
| `--git-bytes` | 16,777,216 output bytes across Git processes | 67,108,864 |
| `--seconds` | 30 seconds across Git processes | 120 |

History and rename limits apply to their corresponding change analysis. The blob
limit applies to baseline reads. Git output bounds include stderr. Record limits
preserve explicit qualifications and `total` counts only retained records. Baseline
text uses stable segments of at most 512 characters. Increase the response budget if
a complete segment and its locators cannot fit.

| Diagnostic | Recovery |
| --- | --- |
| `invalid-git-binding`, `invalid-git-revision` | Supply the verified worktree root, Repository identity, and full commit IDs; address any included Git ownership or configuration diagnostic. |
| `git-revision-unavailable`, `git-read-failed`, `git-unavailable` | Prepare local objects or a Git executable with the required controls externally, then retry. |
| `git-not-ancestor`, `unsupported-git-history` | Select a supported progression with complete ordinary local history. |
| `unsupported-git-attributes` | Prepare a source repository without local `info/attributes` overrides before retrying change analysis. |
| `history-purpose-required`, `invalid-git-view` | Select the intended view and provide paths and a specific reason only for history. |
| `unsupported-git-path` | Correct an invalid selection. If a retained committed name is not portable, select a scope that excludes the entire change record or report the source as unsupported; the operation does not rename committed paths. |
| `outside-git-scope`, `invalid-before-selection`, `invalid-history-selection` | Keep every selected file within the scope and outside exclusions. History rejects directories at either endpoint; baseline batches accept 1–100 portable paths. |
| `invalid-git-limit`, `git-work-limit` | Narrow the request or increase a supported work bound. |
| `response-budget-too-small` | Increase `--max-bytes` or reduce request metadata. |
| `invalid-cursor` | Continue the same query or restart without its cursor. |
| `invalid-git-output` | Preserve the failure and investigate the local Git/object state; partial output is not evidence. |

The [exchange requirements](../../contracts/agent-tools/design.md#committed-changes)
define result meaning and the [change-evidence flow](../../contracts/agent-tools/git-change-flow.mmd)
shows when to select endpoint, history, or baseline evidence.

## Select the modeler

[Workspace preparation](workspace-operations.md#interpret-the-result) records
the modeler identity and revision in `model/corpus-context.yaml`. An explicitly
supplied package must match both. A new workspace can be ready before it
has any Perspectives. As each construction group begins, the lifecycle
commands add its Perspective IDs and Semantic Area releases to the context.

This release includes the compact modeler. It constructs four Perspective groups
in order, starting with `state-and-subsystem` and continuing through
`architecture`, `domain` and `verification`. The modeler derives its `bounded-survey` discovery
instructions from these group definitions.

Workers can read guidance before any group records exist. The lifecycle
commands check prerequisites and completion separately and create each
record when the responsible operation first needs it.

## Read construction guidance by stage

Use the [guidance delivery procedure](guidance-operations.md) to resolve phase
requirements before creating group records and request only missing resources.

## Manage the model lifecycle

Use the [model lifecycle operations](model-lifecycle-operations.md) for inventory,
source anchors, checkpoints, validation, completion and recovery. To inspect a current
validation attempt, run `ca modeler lifecycle diagnostics --source-root /path/to/source`.

## Inspect saved validation reports

To inspect a full report saved by corpus validation, run the diagnostics command.

```sh
ca modeler validation diagnostics --report /path/to/report.json --limit 25
```

1. **Report and source-file limits.** The reader accepts a regular report of up to 8
   MiB and returns one page of diagnostics. Lifecycle policy, Markdown and
   source-reference checks that require a whole file use the same per-file input
   limit. Source links without a line range check readability through an open file
   handle. A line-range check exceeding the input limit remains unverified and
   produces a warning with partial coverage.

2. **Diagnostic pages and exit status.** Repeat the diagnostic page with `--cursor`
   set to `next_cursor` until `complete` is true. If a diagnostic spans pages,
   concatenate that diagnostic's `fragments[].text` in offset order. A successfully
   read page exits 0 even when it contains findings. An unusable report or cursor
   exits 2.
