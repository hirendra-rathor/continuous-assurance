# Check individual system model files

## Contents

1. **[Choose which files to check](#1-choose-which-files-to-check)**
2. **[Find the model and its files](#2-find-the-model-and-its-files)**
3. **[Run the file check](#3-run-the-file-check)**
4. **[Read the result](#4-read-the-result)**
5. **[Resolve selection problems](#5-resolve-selection-problems)**

<a name="select-committed-files"></a>

## 1. Choose which files to check

When you change how the toolkit reads system model files, use `ca check`
to isolate a Markdown or reference error in a committed example. Run the
command in the environment for the [local build](https://github.com/hirendra-rathor/continuous-assurance/blob/main/docs/maintainers/test-local-builds.md)
you’re testing.

Suppose you’ve changed how the toolkit resolves `corpus:/` links. In the
Flask system model, `http-response.md` refers to the definition of an HTTP
request in `http-request.md`. Select both files because the checker looks
for definitions only in the files you select.

For a full check of graph integrity, validate the
[committed model](../api/validate-a-committed-system-model.md) or the
[current model on disk](../user/validate-a-system-model.md).

## 2. Find the model and its files

In the [shared workspace example](../user/manage-system-model-workspaces.md#associate-a-shared-model),
you’ve cloned two repositories side by side. The `flask` repository holds
the source code. The `assurance-models` repository holds your team’s
system models for Flask and Click.

If you already know the model directory, start there. Otherwise, from the
Flask source checkout, [locate the active model](../user/manage-system-model-workspaces.md#1-find-the-active-model).
The example uses [jq](https://jqlang.org/download/) to show just the model directory.

```sh
cd /Users/alex/Projects/flask
ca modeler workspace locate | jq -r ".model_root"
```

```text
/Users/alex/Projects/assurance-models/flask
```

Check out the commit you’re reviewing in `assurance-models`. From the
model directory (`model_root`), check the Git status and find the paths
of the files you want to review. Substitute your own Markdown filenames
in the last command.

```sh
cd /Users/alex/Projects/assurance-models/flask
git status --short
git rev-parse --show-toplevel
git ls-files --full-name model/corpus-context.yaml model/source.yaml
git ls-files --full-name "*/http-request.md" "*/http-response.md"
```

```text
/Users/alex/Projects/assurance-models
flask/model/corpus-context.yaml
flask/model/source.yaml
flask/model/domain/domain-concepts/http-request.md
flask/model/domain/domain-concepts/http-response.md
```

`git status --short` should print nothing. If it lists any changes,
commit them or set them aside before running the check.

The files that make up a system model are its **corpus**. Git prints the
root of the repository that stores them, followed by the paths relative
to that root.

| Option | How to choose the value |
| --- | --- |
| `--corpus-root` | Use the path from `git rev-parse --show-toplevel`. In this example, the root of `assurance-models` is one level above `model_root`. |
| `--revision` | Use `HEAD` for the commit checked out in `assurance-models`. |
| `--repository-id` | Open `flask/model/source.yaml` in `assurance-models`. Under `binding`, read the value of `repository`. Here it’s `repo:flask`. |
| `--context` | Use `flask/model/corpus-context.yaml` to select the Flask model. |
| `--file` | Repeat this option for each Markdown file. Copy each path from Git’s output, including the `flask/model/` prefix. |

## 3. Run the file check

Run the following command with the values you found above. In Windows
Command Prompt, replace each trailing `\` with `^`. Keep the forward
slashes in `--context` and `--file`.

```sh
ca check --corpus-root /Users/alex/Projects/assurance-models \
  --revision HEAD --repository-id repo:flask \
  --context flask/model/corpus-context.yaml \
  --file flask/model/domain/domain-concepts/http-response.md \
  --file flask/model/domain/domain-concepts/http-request.md
```

To check every tracked Markdown file in the Flask model, end the command
after `flask/model/corpus-context.yaml` and omit all `--file` options.

<a name="interpret-a-partial-report"></a>

## 4. Read the result

A successful check of the two files produces output like this.

```text
Authoring checks completed without errors.
Coverage: partial; outcome: incomplete.
Semantic Area policies, compilation, and graph checks were not run.
Tooling, schemas and Semantic Areas: current local files (no Git revision selected).
Selected corpus commits (clean checkout required):
  repo:flask 0017f34d7509e4e29d7b873eb1bed1309e1cb2d0
Corpus files selected: 2.
```

Look for **`Authoring checks completed without errors.`** and confirm
that the file count is `2`. In this example, the reference from
`http-response.md` to the request definition resolved. The commit ID is
the one you checked out in `assurance-models`.

`Coverage: partial` and `outcome: incomplete` are expected even if you
select every file. For example, two links can resolve successfully even
when they form a forbidden cycle. Run [full validation](../api/validate-a-committed-system-model.md)
to check the relationships in the graph.

| Exit status | Result and next step |
| --- | --- |
| `0` | No errors in the requested checks. Run full validation before relying on graph conformance. |
| `1` | Input or authoring error. Inspect the diagnostic location, correct the selection or commit the fix and retry. |
| `2` | Check stderr for invalid usage, unavailable Git, unusable schemas or a changed checkout. Correct the cause before retrying. |

Add `--format json` for the [coverage and outcome fields](../../contracts/continuous-assurance/corpus-interfaces.md#coverage-and-outcome).
Inspect `scope.files` for resolved files and `scope.perspectives` for the
Perspectives in the usable context. Diagnostics name unresolved selections
and include the file, line, column and JSON Pointer when available.
[Terminal reports](../api/validate-a-committed-system-model.md#interpret-a-full-validation-result)
escape control characters. JSON preserves original diagnostic values.

<a name="resolve-selection-problems"></a>

## 5. Resolve selection problems

- **`corpus.repository-unavailable`.** Run `git rev-parse --show-toplevel`
  from the directory that holds the model. Use the result as
  `--corpus-root`. If Git can’t find a repository, check that you have a
  Git checkout of the model files.
- **`corpus.reference-unresolved`.** If you select only `http-response.md`,
  the checker can’t find the definition in `http-request.md`. Include
  both files. If the error persists, check the path and heading in the
  reference. A `corpus:/` link starts in the directory containing
  `corpus-context.yaml`, here `flask/model/`.
- **No files discovered.** Correct an unreadable or invalid context first.
  Check `layout_version` and use lowercase slugs under
  `<area>/<facet-kind>/<subject>.md`. If the context includes a
  `documents` list, leave it empty. Keep supporting material outside the
  model root.
- **Duplicate paths.** If two `--file` options lead to the same file, keep
  just one.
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
