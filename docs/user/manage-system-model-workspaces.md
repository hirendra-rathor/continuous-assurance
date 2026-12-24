# Manage system model workspaces

A **workspace** associates a source directory with a **system model**.
The **Design Graph** skill prepares the workspace automatically. Before
requesting a build, check whether the team already maintains a model.

- **Personal model.** [Request the graph](build-and-maintain-a-design-graph.md#build-the-first-graph)
  from the source worktree. The skill creates a model under
  `~/.continuous-assurance/models/` by default. To store it elsewhere,
  specify the destination before the first build.
- **Shared model.** If the team already maintains a model, obtain its
  checkout and [associate it with the source clone](#personal-and-shared-models).
  The team controls when to publish updates to the shared checkout.

All worktrees of a clone share one active model. Each operation reads
source from the calling worktree, and removing a worktree leaves the
model in place. Keep source and model directories separate and allow
only one writer to the model at a time.

The toolkit records the selection in the local user account. A configured
assistant can consult the registered model from another project by
specifying the source worktree.

## Personal and shared models

1. **Locate the active model.** [Activate the toolkit environment](install-toolkit.md#activate-the-toolkit-environment)
   and run `ca modeler workspace locate` at the source worktree root.
   The result identifies the worktree, model directory and clone ID.
   On a fresh clone, `corpus.workspace-unassociated` means no model is
   selected yet. To create a personal model, [request a first build](build-and-maintain-a-design-graph.md).
   For a team model, continue with association.
2. **Associate the team model.** From the source worktree, replace the
   example path with the directory containing `model/` in the shared
   checkout. The CLI checks the model and declared repository before
   changing the active selection for the entire clone.

   ```sh
   ca associate-model /path/to/assurance-models/models/example
   ca modeler workspace locate
   ca browse
   ```

3. **Confirm the selection.** Compare the reported location and source
   revision with the intended checkout. If the model directory is unavailable,
   restore it or explicitly associate the correct model.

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

## Choose what the model covers

The Design Graph skill models the entire repository by default. For a
narrower model, describe the responsibilities to include and identify
the relevant source and test paths in the build request. Include tests
that live outside the implementation directory.

To extend an existing model, request the additional coverage during
[maintenance](build-and-maintain-a-design-graph.md#resume-or-update-a-system-model).
The skill retains the original coverage and adds the new paths to the
baseline once the update passes validation and completes.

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
