# Manage system model workspaces

A workspace associates a source directory with a **system model**. The first
build in a Git clone normally creates a personal model under
`~/.continuous-assurance/models/`. Teams that maintain a shared model can
associate the clone with an existing model directory instead.

- **Worktrees share a selection.** A clone can have one active model.
  Each operation reads source from the calling worktree. Removing a
  worktree leaves the model in place.
- **Registration grants access across projects.** Any assistant connected
  to the Continuous Assurance MCP server can read the models registered in
  the profile. Confirm that this access is appropriate before registration.
- **Writers share the same files.** Keep the source and model in separate
  directories and allow only one writer per model at a time.

## Personal and shared models

1. **Locate the active model.** Activate the [installed environment](install-toolkit.md)
   and run `ca modeler workspace locate` at the source worktree root.
   The result identifies the worktree, model directory and clone ID.
   On a fresh clone, `corpus.workspace-unassociated` means no model is
   selected yet. To create a personal model, [request a first build](build-and-maintain-a-design-graph.md).
   For a team model, continue with association.
2. **Associate the team model.** Obtain the shared checkout from the team.
   From the source worktree, replace the example path with the directory
   containing `model/`. The CLI checks the model and declared repository
   before changing the active selection for the entire clone.

   ```sh
   ca associate-model /path/to/assurance-models/models/example
   ca modeler workspace locate
   ca browse
   ```

3. **Confirm the selection.** Compare the reported location and source
   revision with the intended checkout. If the model directory is unavailable,
   restore it or explicitly associate the correct model. The team remains
   responsible for updating and publishing the shared checkout.

## Verify a shared system model

Design Explorer can display the author’s validation result as soon as the
model is associated. Maintenance requires additional evidence that the
recorded baseline is valid in the current worktree. Association, browsing
and `ca validate-model` leave the private receipts for that evidence unchanged.

Check out the recorded source revision in the worktree intended for
maintenance. Before verifying the baseline, exclude other writers and keep
the checkout and model stable. The `--exclusive` flag declares that condition
without acquiring a lock. Review the [policy execution limits](validate-a-system-model.md#policy-execution-limits)
before checking supplied packages.

```sh
ca validate-model --format json
ca modeler lifecycle verify-local --source-root "$PWD" --exclusive
```

The `verify-local` command reruns the checks and writes private receipts
without changing the model records. The receipts identify the worktree
and model paths, so another worktree or copy requires its own verification.

- **`baseline_verified: true`.** The recorded baseline supports maintenance
  here. Select the clean target commit in this same worktree.
- **`baseline_verified: false`.** Check the source revision, required records and
  completion of construction and reconciliation. Resolve the
  [verification diagnostics](../../apps/agent-tools/model-lifecycle-operations.md#verify-an-imported-model-locally)
  before attempting maintenance.

Local verification establishes neither authorship nor the accuracy of the
model’s claims.

## Prepare a workspace directly

The Design Graph skill normally prepares the workspace. Direct preparation
is useful in CI, for a specific storage location or for a single modeling
operation. The command reads Git metadata without changing Git state and
does not launch an agent.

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
   (`--modeler compact`). A detailed modeler is unavailable. Run `ca resources`
   to locate the bundled package and contracts. To use another trusted
   installation, check the [policy execution limits](validate-a-system-model.md#policy-execution-limits)
   and supply `--modeler-root`. The package must match the recorded identity
   and revision.
4. **Identify the repository.** Replace `repo:example` with the source
   repository ID used in evidence. By default, the repository title becomes
   the system title. Supply `--system-title` to override it. Perspective IDs
   are local to this model.

For a Git worktree, preparation records the branch or detached HEAD, the
available commit and the state of working files. Use `--accept-dirty` only
after informed consent to the [reconstruction requirement](build-and-maintain-a-design-graph.md#build-the-first-graph).
A directory outside Git needs no branch.

The following command selects the entire repository. For a narrower scope,
[select the source coverage](#select-source-coverage) before running it.

```sh
ca modeler workspace prepare \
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

- **Recover a failed write.** Preflight errors leave setup content unchanged.
  A write error lists completed additions. Keep them, correct the reported
  access or conflict and retry. The retry adds missing metadata without
  overwriting an existing context. It tolerates leftover `.#workspace-` files.
  Inspect cleanup failures before removing temporary files.
- **Begin construction.** To check source before registration and start in one
  invocation, add `--begin-construction PRODUCER --exclusive`. Read
  `started.attempt`. For an already prepared workspace use `ca modeler lifecycle begin`.
  Both invalidate current qualification before edits. Follow the
  [lifecycle operations](../../apps/agent-tools/model-lifecycle-operations.md)
  for subsequent work and the [workspace contract](../../contracts/continuous-assurance/model-workspace.md)
  for selection rules.

## Resolve registration problems

- **Separate Git directory.** For a main worktree created with
  `--separate-git-dir`, set local `core.worktree` to its absolute path or use
  a linked worktree recorded by the clone. The CLI verifies this binding.
- **Private configuration.** Registration updates `clones` in
  `~/.continuous-assurance/config.json` and preserves other settings. Use a
  regular file, excluding symlinks and Windows reparse points. On macOS and
  Linux run `chmod 600 ~/.continuous-assurance/config.json`. Make manual
  edits between registrations to avoid overwriting a concurrent update.
- **Concurrent registration.** Separate repositories can use distinct model
  directories concurrently. For `corpus.workspace-registry-busy`, check the
  current selection and retry after other edits finish. Leave `config.lock`
  and `state/clone-registry.guard` in place. The next registration cleans up
  an interrupted publication.

## Convert a system model from layout 0.8.0

Workspace preparation preserves existing files and rejects unsupported layouts. To convert
a single-repository model from layout 0.8.0 to 0.9.0, keep the complete original model
directory or a commit that contains it.

1. **Isolate the copy.** Copy only `model/` into an empty model directory. Leave `state.yaml`, `validation.yaml`,
   `source-inventory.yaml`, and the workflow records with the original. They describe the
   old model and its checks.
2. **Update the context.** In `model/corpus-context.yaml`, set `layout_version` to `0.9.0` and select a
   compatible modeler revision.
   Copy the `title` of the `modeled_system` entry whose ID matches `system` to the
   top-level `title`. Omit it only to display the repository title from
   `model/source.yaml`. Remove `corpus`, `namespace`, `system`, `modeled_system`, and
   each Perspective’s `system` field. Keep the source repository binding in `model/source.yaml`.
3. **Check references.** Update system references to `model:system`, Perspective IDs and dependency targets to
   `perspective:<area-name>`, and all affected links and evidence IDs together.
   [Validate the copy](validate-a-system-model.md#validate-current-files) with
   `ca validate-model --corpus-root /path/to/copy --repository-id repo:example`,
   substituting the repository ID from `model/source.yaml`. A pass checks the converted content.
4. **Rebuild the baseline.** To establish a new maintenance baseline for a committed Git source, run
   `ca associate-model /path/to/copy` from the source worktree. Complete
   [construction and reconciliation](../../apps/agent-tools/model-lifecycle-operations.md)
   for all four construction groups in the converted directory.
