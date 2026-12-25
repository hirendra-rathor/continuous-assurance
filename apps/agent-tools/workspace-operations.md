# Prepare a system model workspace

The **Design Graph** skill prepares the workspace as part of a build.
This reference covers the command used by the skill and by automation
that needs a prepared workspace without starting an assistant. For an
existing team model, [associate the model with its clone](../../docs/user/manage-system-model-workspaces.md#personal-and-shared-models).

## Prepare a workspace directly

The command records the selected source, model directory and modeler.
It reads Git metadata without changing Git state. For a modeling agent,
set `CA_PYTHON` to the absolute interpreter path selected by the skill.
For CI, use the Python interpreter from the installed toolkit environment.

1. **Select the source.** Set `SOURCE_DIR` to an absolute directory. For Git,
   use the worktree root and narrow the scope to select a subdirectory.
   The CLI rejects a nested source directory before registration. Outside
   Git, supply both `--source-directory` and `--model-directory` on each call.
2. **Choose the destination.** Without `--model-directory`, preparation uses
   the registered model or the default personal location. For a new team
   model, supply a destination whose parent already exists. Changing the
   active model requires explicit reassociation. Keep the source and scope
   file outside the model. Setup paths must resolve inside the model and
   exclude Git metadata.
3. **Select the modeler.** This release provides the compact modeler
   (`--modeler compact`). A detailed modeler is unavailable. To locate the
   bundled package and contracts, run
   `"$CA_PYTHON" -I -m continuous_assurance resources`. To use another trusted
   installation, check the [policy execution limits](../../docs/api/validate-a-committed-system-model.md#policy-execution-limits)
   and supply `--modeler-root`. The package must match the recorded identity
   and revision.
4. **Identify the repository.** Replace `repo:example` with the source
   repository ID used in evidence. By default, the repository title becomes
   the system title. Supply `--system-title` to override it. Perspective IDs
   are local to this model.

For a Git worktree, preparation records the branch or detached HEAD, the
available commit and the state of working files. Use `--accept-dirty` only
after informed consent to the [reconstruction requirement](../../docs/user/build-and-maintain-a-design-graph.md#build-the-first-graph).
A directory outside Git needs no branch.

The following command selects the entire repository. For a narrower scope,
[select the source coverage](#select-source-coverage) before running it.

```sh
"$CA_PYTHON" -I -m continuous_assurance modeler workspace prepare \
  --source-directory "$SOURCE_DIR" \
  --source-scope . \
  --modeler compact \
  --repository-id repo:example
```

### Select source coverage

Use `--source-scope .` for the entire repository or a relative path such as
`src` for a directory. For named responsibilities, replace `--source-scope`
and its value with `--scope-file /path/to/scope.yaml`. Keep this input outside
both the source and model. List literal repository-relative files or
directories, including tests stored separately.

```yaml
areas:
  - responsibility: Run a container on an assigned node
    paths: [src/runtime, tests/runtime_test.py]
```

- **Reuse recorded scope.** Repeating preparation with the original selection
  or a recorded subset of responsibility and path pairs returns the full
  recorded coverage. It preserves the expanded selection on disk.
- **Extend coverage during maintenance.** Pass the same `--add-scope FILE`
  to `lifecycle maintenance-plan` and `lifecycle begin --operation maintenance`.
  Use the format above. Reuse a responsibility name to add locations.
  A scalar scope becomes a named area called `Full coverage of <path>`.
- **Confirm the addition.** Paths must exist with their committed spelling.
  The proposed inventory policy must include committed source for each added
  responsibility. The baseline grows only after validation and completion.

## Interpret the result

The [preparation result](../../contracts/continuous-assurance/schemas/workspace-preparation.schema.yaml)
on standard output identifies the workspace and the files created during
this invocation.

- **Model context.** Preparation records the layout and selected modeler in
  `model/corpus-context.yaml`. A new workspace can be ready before it has
  any Perspectives. Each construction group adds its Perspective IDs and
  Semantic Area releases when it begins.
- **Source selection.** The file `model/source.yaml` records the repository,
  scope and accepted working files.

| Field | Meaning |
| --- | --- |
| `outcome: ready` | The setup checks passed and required setup entries exist. |
| `source` | Repository identity, canonical directory in `source.repository_path` and relative scope in `source.root`. |
| `model_root`, `context_path` | Resolved model directory and its context file. |
| `modeler`, `modeler_root`, `area_root` | Selected package identity, revision, and resource paths. |
| `created` | Setup entries added during this invocation, or `[]` when nothing changed. |

The returned paths apply to this invocation. A new workspace uses the
installed default layout. Repeating preparation preserves the layout, titles,
model data and source binding across branch changes. Any supplied repository
locator, identities and revision must agree with that selection.

Keep the source, binding and resources stable throughout the operation.
If an input changes, resolve any conflicts and repeat preparation.

| Exit status | Next step |
| --- | --- |
| `0` | Check the returned paths. Readiness alone establishes no conformance or completion. |
| `1` | Correct the reported input, existing context, path or write error and retry. |
| `2` | Check arguments and tooling resources. Look on stderr for usage or runtime errors and in the JSON diagnostics for preparation errors. |

Preflight errors leave setup content unchanged. A write error lists
completed additions. Keep them, correct the reported access problem or
conflict and retry. The retry adds missing metadata without overwriting an
existing context. It tolerates leftover `.#workspace-` files. Inspect cleanup
failures before removing temporary files.

## Start a modeling operation

- **New construction.** For the first worker in a new build, add
  `--begin-construction PRODUCER --exclusive` to the preparation command.
  This checks the source before registration and begins the first group
  in one invocation. Use the returned `started.attempt` for that group.
  The `--exclusive` flag declares that there is only one writer. It does
  not acquire a lock.
- **Prepared workspace.** For a separate start, use
  `"$CA_PYTHON" -I -m continuous_assurance modeler lifecycle begin`.
  Both ways of starting construction invalidate the current qualification
  before edits. Follow the [lifecycle operations](model-lifecycle-operations.md#prepare-and-begin)
  for subsequent work and the [workspace contract](../../contracts/continuous-assurance/model-workspace.md)
  for selection rules.
- **Single operation.** Supply the coordinator with the `ready` result,
  source and model paths, selected interpreter, requested operation and
  scope. For construction limited to one group, name that group. Keep the
  selected source, model and resources stable throughout the operation.
- **Independent review.** Identify the completed candidate, acceptance
  scope, reviewer, basis for independence and any preceding assessment.
  Pass the reconciliation or maintenance evidence to a fresh reviewer as
  specified in the [review workflow](../../modelers/compact/workflows/system-model-review/main.md#required-reading-and-input).
