# Check individual system model files

## Contents

1. **[Choose which files to check](#1-choose-which-files-to-check)**
2. **[Run the file check](#2-run-the-file-check)**
3. **[Interpret a partial report](#3-interpret-a-partial-report)**
4. **[Resolve selection problems](#4-resolve-selection-problems)**

<a name="select-committed-files"></a>

## 1. Choose which files to check

The `ca check` command checks the structure and typed references of committed
system model files. It can isolate a broken reference in a small set of
Markdown files without running full validation.

For uncommitted drafts, use [`ca validate-model`](validate-a-system-model.md#validate-current-files).
To evaluate policies and check graph integrity at a commit, use
[`ca validate`](validate-a-system-model.md#validate-a-committed-corpus).

1. **Confirm the revision.** Activate the toolkit environment on
   [macOS or Linux](install-toolkit-on-macos-and-linux.md#activate-the-toolkit-environment)
   or [Windows](install-toolkit-on-windows.md#activate-the-toolkit-environment).
   Check out the intended commit in the repository containing the model
   files. The checker requires a clean checkout even for a single file.
   Confirm that `git status --short` shows no staged, unstaged or untracked
   changes.
2. **Identify the model.** Supply its declared repository ID and the context
   path relative to the checkout root. The default is `corpus-context.yaml`.
   A prepared workspace normally uses `model/corpus-context.yaml`. Its directory
   is the base for `corpus:/` links.

## 2. Run the file check

The checker resolves references within the selected files. Repeat `--file`
for the file under review and each file that declares a target. Replace the
example paths below with those files. To check every Markdown file in the
declared layout, omit all `--file` options.

```sh
ca check --corpus-root /path/to/corpus --revision HEAD \
  --repository-id repo:example --context model/corpus-context.yaml \
  --file model/architecture/decision/queue-capacity.md \
  --file model/architecture/subsystem/queue.md
```

<a name="interpret-a-partial-report"></a>

## 3. Interpret a partial report

**A successful file check reports `outcome: incomplete` and `coverage: partial`.**
Coverage describes the checks performed, even when the selection includes
every file. The command skips area policies, compilation and graph integrity
checks. Because the source phase is incomplete, `phases` is empty.

| Exit status | Result and next step |
| --- | --- |
| `0` | No errors in the requested checks. Run full validation before relying on graph conformance. |
| `1` | Input or authoring error. Inspect the diagnostic location, correct the selection or commit the fix and retry. |
| `2` | Check stderr for invalid usage, unavailable Git, unusable schemas or a changed checkout. Correct the cause before retrying. |

Add `--format json` for the [coverage and outcome fields](../../contracts/continuous-assurance/corpus-interfaces.md#coverage-and-outcome).
Inspect `scope.files` for resolved files and `scope.perspectives` for the
Perspectives in the usable context. Diagnostics name unresolved selections
and include the file, line, column and JSON Pointer when available.
[Terminal reports](validate-a-system-model.md#interpret-a-full-validation-result)
escape control characters. JSON preserves original diagnostic values.

<a name="resolve-selection-problems"></a>

## 4. Resolve selection problems

- **No files discovered.** Correct an unreadable or invalid context first.
  Check `layout_version` and use lowercase slugs under
  `<area>/<facet-kind>/<subject>.md`. The current layout requires an empty
  `documents` list. Keep supporting material outside the model root.
- **Missing or duplicate declarations.** For an unresolved reference, include
  the file that defines the target Facet. Discovery checks each resolved file
  once. If two explicit paths lead to the same file, keep just one.
- **Unavailable area or release.** The checker uses the selected modeler’s
  declared areas and local resources. Compare its identity and revision
  and each Perspective’s `version` with the model context. To select a
  matching installation, use `--modeler-root /path/to/package`. Each layout
  or package needs a separate run. Keep resources stable during a check
  and start a new command after editing them.
- **`corpus.source-changed`.** The checker reads tracked files from disk and
  rechecks the commit and Git status at completion. A persistent change
  invalidates the report. Changes reversed between checks can escape detection.
  Restore a stable checkout and rerun.
