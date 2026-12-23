# Manage system model workspaces

A Git clone has one active system model. Linked worktrees share that selection,
but each operation reads source from the calling worktree. The first build
normally creates a personal model under `~/.continuous-assurance/models/`.
Removing a worktree leaves the model in place.

**Check access before registering a model.** Any assistant connected to the
Continuous Assurance MCP server can read the models registered in the profile,
including from another project. Keep the source and model in separate
directories. Allow only one writer to a model at a time.

## Personal and shared models

1. **Locate the active model.** Activate the [installed environment](install-toolkit.md)
   and run `ca modeler workspace locate` at the source worktree root. Check the
   reported worktree, model root and clone ID. On a fresh clone,
   `corpus.workspace-unassociated` means no model is selected yet. Continue
   below for a shared model or [request a first build](build-and-maintain-a-design-graph.md)
   for a personal model.
2. **Select an existing team model.** Obtain the shared checkout from the team.
   From the source worktree, substitute the directory that contains `model/`.
   Association changes the active selection for the whole clone.

   ```sh
   ca associate-model /path/to/assurance-models/models/example
   ca modeler workspace locate
   ca browse
   ```

3. **Confirm the selection.** The CLI checks the model and declared repository
   before changing the selection. Compare the location and source revision
   with the intended checkout. If the directory is unavailable, restore it
   or explicitly associate the correct model. The team manages updates and
   publication of the shared checkout.

## Verify a shared system model

Browsing can show the author’s validation result. Association, browsing and
`ca validate-model` leave private verification receipts unchanged. To establish
local evidence, use the recorded source revision in the worktree that will
perform maintenance. Keep the model and checkout stable and exclude other
writers. Review [policy execution limits](validate-a-system-model.md#policy-execution-limits)
before checking supplied packages.

```sh
ca validate-model --format json
ca modeler lifecycle verify-local --source-root "$PWD" --exclusive
```

- **Check the baseline.** Verification reruns checks and writes private receipts
  without changing the model records. `baseline_verified: true` confirms a usable
  baseline here. `--exclusive` declares that other writers are excluded. It
  acquires no lock.
- **Advance in the same worktree.** Receipts identify the checked worktree
  and model paths. After verification, select the clean target commit in
  that worktree. A different worktree or copy needs its own verification.
- **Resolve a missing baseline.** For `false`, check the source revision,
  completion of construction and reconciliation, and required records.
  [Follow the verification diagnostics](../../apps/agent-tools/model-lifecycle-operations.md#verify-an-imported-model-locally)
  before maintenance. Verification cannot establish authorship or semantic accuracy.

## Prepare a workspace directly

The Design Graph skill normally handles preparation. Use the CLI for CI,
a specific storage location or a single prepared operation. Preparation uses
read-only Git queries and runs no modeling agent.

1. **Select the source.** Set `SOURCE_DIR` to an absolute directory. For Git,
   use the worktree root. Select a subdirectory through scope. A nested source
   directory is rejected before registration. Outside Git, supply both
   `--source-directory` and `--model-directory` for each workspace operation.
2. **Choose the destination.** Omit `--model-directory` for the registered or
   default personal model. For a new team model, supply an explicit destination
   whose parent already exists. Changing an active selection requires explicit
   reassociation. Keep source and scope outside the model, exclude Git metadata,
   and keep resolved setup paths inside the model.
3. **Select the modeler.** `ca resources` locates the bundled Compact modeler
   and contracts. Use `--modeler-root` for another trusted installation with
   the recorded identity and revision. This release has no Detailed package.
   Check the [policy execution limits](validate-a-system-model.md#policy-execution-limits)
   before selecting an external package.
4. **Identify the repository.** Replace `repo:example` with the source repository
   ID used for evidence. The repository title names the system unless
   `--system-title` overrides it. Perspective IDs are local to this model.

```sh
ca modeler workspace prepare \
  --source-directory "$SOURCE_DIR" \
  --source-scope . \
  --modeler compact \
  --repository-id repo:example
```

Preparation records the Git branch or detached HEAD, available commit and
working-file state. Pass `--accept-dirty` only after informed consent to the
[reconstruction requirement](build-and-maintain-a-design-graph.md#build-the-first-graph).
A directory outside Git needs no branch.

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

Read the [preparation result](../../contracts/continuous-assurance/schemas/workspace-preparation.schema.yaml)
on standard output. A ready workspace has `model/corpus-context.yaml` for
identities, layout and modeler selection, and `model/source.yaml` for the
repository, scope and accepted working files.

| Field | Meaning |
| --- | --- |
| `outcome: ready` | The setup checks passed and required setup entries exist. |
| `source` | Repository identity, canonical directory in `source.repository_path` and relative scope in `source.root`. |
| `model_root`, `context_path` | Resolved model directory and its context file. |
| `modeler`, `modeler_root`, `area_root` | Selected package identity, revision, and resource paths. |
| `created` | Setup entries added during this invocation, or `[]` when nothing changed. |

New workspaces use the installed default layout. A repeated request preserves
the existing layout, titles, model data and binding across branch changes.
A supplied repository locator, identities and revision must agree with the
recorded selection. Correct conflicts explicitly. Keep source, binding and
resources stable for the operation. Run preparation again after a change.
The returned paths describe this invocation only.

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
