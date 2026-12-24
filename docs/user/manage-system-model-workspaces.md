# Manage system model workspaces

## Contents

1. **[Find the active model](#1-find-the-active-model)**
2. **[Choose a personal or shared model](#2-choose-a-personal-or-shared-model)**
   - [2.1. Create a personal model](#21-create-a-personal-model)
   - [2.2. Associate a shared model](#22-associate-a-shared-model)
3. **[Verify a shared system model](#3-verify-a-shared-system-model)**
4. **[Extend the model’s coverage](#4-extend-the-models-coverage)**
5. **[Resolve registration problems](#5-resolve-registration-problems)**
6. **[Convert a system model from layout 0.8.0](#6-convert-a-system-model-from-layout-080)**

## 1. Find the active model

A **workspace** associates a source directory with a **system model**.
The **Design Graph** skill prepares the workspace automatically. Before
requesting a build, check whether the team already maintains a model.

Activate the toolkit environment on
[macOS or Linux](install-toolkit-on-macos-and-linux.md#activate-the-toolkit-environment)
or [Windows](install-toolkit-on-windows.md#activate-the-toolkit-environment).
Run `ca modeler workspace locate` at the source worktree root.
The result identifies the worktree, model directory and clone ID.
On a fresh clone, `corpus.workspace-unassociated` means no model is
selected yet.

All worktrees of a clone share one active model. Each operation reads
source from the calling worktree, and removing a worktree leaves the
model in place. Keep source and model directories separate and allow
only one writer to the model at a time.

The toolkit records the selection in the local user account. A configured
assistant can consult the registered model from another project by
specifying the source worktree.

<a name="personal-and-shared-models"></a>

## 2. Choose a personal or shared model

If the current selection already points to the model you need, run
`ca browse`. If your team maintains a model, [associate the shared
checkout](#associate-a-shared-model) to follow the team’s published updates.
Otherwise, ask the Design Graph skill to create your own model.

<a name="choose-what-the-model-covers"></a>

### 2.1. Create a personal model

The [Design Graph skill](build-and-maintain-a-design-graph.md#build-the-first-graph)
creates the model under `~/.continuous-assurance/models/` by default.
If you want another location, specify it in the first build request.

The skill covers the entire repository unless you narrow the scope.
For a narrower model, describe the responsibilities to include and identify
the relevant source and test paths in the build request. Include tests
that live outside the implementation directory.

<a name="associate-a-shared-model"></a>

### 2.2. Associate a shared model

Obtain the team’s model checkout and check out the corresponding source
revision. From the source worktree, replace the example path with the
directory containing `model/` in the shared checkout. The CLI checks the
model and its declared repository before changing the selection for the
entire clone.

**macOS or Linux**

```sh
ca associate-model /path/to/assurance-models/models/example
ca modeler workspace locate
ca browse
```

**Windows Command Prompt**

```bat
ca associate-model "C:\path\to\model"
ca modeler workspace locate
ca browse
```

Compare the reported location and source revision with the intended
checkout. If the model directory is unavailable, restore it or explicitly
associate the correct model. You can now [inspect a connection](build-and-maintain-a-design-graph.md#inspect-a-connection)
without a coding assistant.

<a name="verify-a-shared-system-model"></a>

## 3. Verify a shared system model

Design Explorer can display the author’s validation result as soon as the
model is associated. Maintenance requires additional evidence that the
recorded baseline is valid in the current worktree. Association, browsing
and `ca validate-model` leave the private receipts for that evidence unchanged.

Stop Design Explorer and check out the recorded source revision in the
worktree intended for maintenance. Exclude other writers and keep
the checkout and model stable. The `--exclusive` flag declares that condition
without acquiring a lock. Review the [policy execution limits](validate-a-system-model.md#policy-execution-limits)
before checking supplied packages.

**macOS or Linux**

```sh
ca validate-model --format json
ca modeler lifecycle verify-local --source-root "$PWD" --exclusive
```

**Windows Command Prompt**

```bat
ca validate-model --source-root "%CD%" --format json
ca modeler lifecycle verify-local --source-root "%CD%" --exclusive
```

The `verify-local` command reruns the checks and writes private receipts
without changing the model records. The receipts identify the worktree
and model paths, so another worktree or copy requires its own verification.
On Windows, the default receipt directory is
`%USERPROFILE%\.continuous-assurance\state\validation\<clone_id>`.

- **`baseline_verified: true`.** The recorded baseline supports maintenance
  here. Select the clean target commit in this same worktree.
- **`baseline_verified: false`.** Check the source revision, required records and
  completion of construction and reconciliation. Resolve the
  [verification diagnostics](../../apps/agent-tools/model-lifecycle-operations.md#verify-an-imported-model-locally)
  before attempting maintenance.

Local verification establishes neither authorship nor the accuracy of the
model’s claims.

## 4. Extend the model’s coverage

To extend an existing model, request the additional coverage during
[maintenance](build-and-maintain-a-design-graph.md#resume-or-update-a-system-model).
The skill retains the original coverage and adds the new paths to the
baseline once the update passes validation and completes.

<a name="resolve-registration-problems"></a>

## 5. Resolve registration problems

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

<a name="convert-a-system-model-from-layout-080"></a>

## 6. Convert a system model from layout 0.8.0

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
