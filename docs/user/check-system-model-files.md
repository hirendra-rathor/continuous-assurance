# Check individual system model files

Use `ca check` for a quick check of the structure and typed references in
committed Markdown. For uncommitted drafts, run [`ca validate-model`](validate-a-system-model.md#validate-current-files).
For policy evaluation and graph integrity at a commit, use
[`ca validate`](validate-a-system-model.md#validate-a-committed-corpus).

## Select committed files

1. **Check the entire checkout.** Activate the [installed environment](install-toolkit.md).
   Use the Git repository containing the model files. Check out the intended
   commit and confirm `git status --short` is empty. Staged, unstaged or
   untracked changes anywhere in the checkout can prevent a check.
2. **Identify the model.** Supply its declared repository ID and the context
   path relative to the checkout root. The default is `corpus-context.yaml`.
   A prepared workspace normally uses `model/corpus-context.yaml`. Its directory
   is the base for `corpus:/` links.
3. **Include the referenced files.** Replace these example paths with the
   selected Markdown file and the files that declare its targets. Repeat
   `--file` as needed. Omit all `--file` options to check every Markdown member
   admitted by the declared layout.

```sh
ca check --corpus-root /path/to/corpus --revision HEAD \
  --repository-id repo:example --context model/corpus-context.yaml \
  --file model/architecture/decision/queue-capacity.md \
  --file model/architecture/subsystem/queue.md
```

## Interpret a partial report

**A successful file check reports `outcome: incomplete` and `coverage: partial`.**
Even when every file is selected, the command omits area policies, compilation
and graph integrity checks. The complete source phase has not run, so
`phases` is empty.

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

## Resolve selection problems

- **No files discovered.** Correct an unreadable or invalid context first.
  Check `layout_version` and use lowercase slugs under
  `<area>/<facet-kind>/<subject>.md`. The current layout requires an empty
  `documents` list. Keep supporting material outside the model root.
- **Missing or duplicate declarations.** Include the referenced Facets.
  Discovery checks a resolved file once. If two explicit paths lead to the
  same file, keep just one.
- **Unavailable area or release.** Check the modeler identity and revision
  and each Perspective’s `version`. Select another matching installation
  with `--modeler-root /path/to/package`. Run different layouts or packages
  separately. The checker uses the package’s declared areas and local resources.
  Keep them stable and start a new command after editing them.
- **`corpus.source-changed`.** The checker reads tracked files from disk and
  rechecks the commit and Git status at completion. A persistent change
  invalidates the report. Changes reversed between checks can escape detection.
  Restore a stable checkout and rerun.
