# Manage system model workspaces

## Contents

1. **[Find the active model](#1-find-the-active-model)**
2. **[Choose a personal or shared model](#2-choose-a-personal-or-shared-model)**
   - [2.1. Create a personal model](#21-create-a-personal-model)
   - [2.2. Associate a shared model](#22-associate-a-shared-model)
3. **[Verify a shared model before updating it](#3-verify-a-shared-model-before-updating-it)**
   - [3.1. Check the source worktree](#31-check-the-source-worktree)
   - [3.2. Verify the baseline](#32-verify-the-baseline)
4. **[Extend the model’s coverage](#4-extend-the-models-coverage)**
5. **[Resolve registration problems](#5-resolve-registration-problems)**

## 1. Find the active model

A **workspace** connects a source checkout to its **system model**.
Activate the toolkit environment on
[macOS or Linux](install-toolkit-on-macos-and-linux.md#activate-the-toolkit-environment)
or [Windows](install-toolkit-on-windows.md#activate-the-toolkit-environment).
[Install jq](https://jqlang.org/download/) if you need it to format the output.

Run the following command at the root of the source repository. The
examples work in a macOS or Linux shell and in Windows Command Prompt.

```sh
ca modeler workspace locate | jq .
```

For example, a local clone of Flask might have this workspace.

```json
{
  "clone_id": "flask-4318c22ad0",
  "model_root": "/Users/alex/Projects/assurance-models/flask",
  "operation": "workspace.locate",
  "outcome": "ready",
  "source_root": "/Users/alex/Projects/flask"
}
```

Here, `source_root` is the Flask checkout and `model_root` is the
directory that holds its model in the team’s `assurance-models` repository.
The `ready` outcome means you can run `ca browse` to open that model.

The `clone_id` identifies the local clone. The toolkit remembers your
selection for all linked worktrees of that clone. Wait for a build or
update to finish before starting another one on the same model.

If you see `corpus.workspace-unassociated`, this clone has no active
model yet. Choose a personal or shared model below.

<a name="personal-and-shared-models"></a>

## 2. Choose a personal or shared model

If your team already maintains a model, [associate it with your clone](#associate-a-shared-model).
Otherwise, you can build a personal model.

<a name="choose-what-the-model-covers"></a>

### 2.1. Create a personal model

When you [ask the Design Graph skill to build a model](build-and-maintain-a-design-graph.md#build-the-first-graph),
it sets up the workspace and saves the model under
`~/.continuous-assurance/models/` by default. To use another location,
specify a directory outside the source checkout in the first build request.

The skill covers the entire repository unless you narrow the scope.
For a narrower model, describe the responsibilities to include and identify
the relevant source and test paths in the build request. Include tests
that live outside the implementation directory.

<a name="associate-a-shared-model"></a>

### 2.2. Associate a shared model

Suppose your team stores the system models for Flask and Click in the
`assurance-models` repository. You’ve cloned the `flask` and
`assurance-models` repositories side by side in `Projects`.

```text
Projects/
├── flask/
└── assurance-models/
    ├── flask/
    │   └── model/
    └── click/
        └── model/
```

Starting in `Projects`, go to the root of the Flask source checkout.
Run `ca associate-model` with the full path to the directory that contains
Flask’s `model/` folder on your computer.

```sh
cd flask
ca associate-model /Users/alex/Projects/assurance-models/flask
```

When the command reports `ready`, run `ca browse` to
[explore the graph](build-and-maintain-a-design-graph.md#inspect-a-connection).

<a name="verify-a-shared-system-model"></a>

## 3. Verify a shared model before updating it

You can browse a shared model as soon as you associate it with your clone.
Before you ask **Design Graph** to update the model, verify its **baseline**
in your worktree. The baseline is the source commit the model describes.
The toolkit compares later commits with that baseline to decide which
parts of the model need updating.

### 3.1. Check the source worktree

Run these commands from the root of the source worktree you’ll use for
the update.

```sh
git status --short --untracked-files=all
git rev-parse HEAD
ca modeler lifecycle progress --source-root . | jq -c "{state, baseline}"
```

In this example, the commit matches the baseline, but an untracked file
would prevent verification.

```text
?? notes.md
f09f4197455ba9fb3e1f94af26539b0e19e5b284
{"state":"complete","baseline":"f09f4197455ba9fb3e1f94af26539b0e19e5b284"}
```

- **Working files.** `git status` should print nothing. Here, `??` means
  Git doesn’t track `notes.md`. Move the file outside the worktree and
  set aside other local changes, or use a clean worktree.
- **Source commit.** The commit from `git rev-parse HEAD` must match the
  `baseline` from `ca modeler lifecycle progress`. If they differ, check
  out the baseline commit in this worktree. If `state` is `incomplete` or
  `baseline` is `null`, ask the team for the completed model and its records.

### 3.2. Verify the baseline

Stop Design Explorer and keep the source and model unchanged during
verification. With `--exclusive`, you confirm that no one else is editing
the files. The command does not lock them. If you use a custom modeler
or policies, review the [policy execution limits](../api/validate-a-committed-system-model.md#policy-execution-limits).

```sh
ca modeler lifecycle verify-local --source-root . --exclusive | jq -c "{outcome, baseline_verified}"
```

When verification finishes, `baseline_verified` tells you whether you can
update the model here. If the command stops with an error, it reports an
error code instead.

| Result from `verify-local` | What to do |
| --- | --- |
| `{"outcome":"pass","baseline_verified":true}` | The baseline is verified. In the same worktree, check out the commit you want to model and [request an update](build-and-maintain-a-design-graph.md#resume-or-update-a-system-model). |
| `{"outcome":"pass","baseline_verified":false}` | The checks passed for the available records, but the toolkit couldn’t verify a baseline. Ask the team for the complete, reconciled model and its records. |
| `corpus.source-dirty` | [Check the working files](#31-check-the-source-worktree). Even one untracked file can stop verification. Set the changes aside and retry. |
| `corpus.source-revision-invalid` | If the error says the commits differ, check out the recorded baseline and retry. |

[`ca validate-model`](validate-a-system-model.md#validate-current-files)
checks the model’s structure and relationships. With the untracked
`notes.md` file in the example above, it can report `pass` and `complete`
while `verify-local` reports `corpus.source-dirty`.

Verification saves the result locally and leaves the shared model unchanged.
Repeat it if you move the model or switch worktrees. For other errors, see
[verification diagnostics](../../apps/agent-tools/model-lifecycle-operations.md#verify-an-imported-model-locally).

## 4. Extend the model’s coverage

Suppose you built a Design Graph for only a few features in your source
repository. You can extend the system model’s **coverage** to include
additional features or the rest of the system. Tell the **Design Graph**
skill what you want to add.

> Extend this model to show how `flask routes` lists the routes registered
> by an application.

The skill can [update the model](build-and-maintain-a-design-graph.md#resume-or-update-a-system-model)
even if the source commit hasn’t changed. Once the skill validates and
completes the update, future updates cover both the original and the new
features.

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
