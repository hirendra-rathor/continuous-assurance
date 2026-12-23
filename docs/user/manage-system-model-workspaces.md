# Prepare A Model Workspace

Use `ca modeler workspace prepare` before constructing or
reconciling a model with the Compact modeler. The command selects the clone’s model, creates missing setup content, and returns JSON with the
canonical paths for that invocation. Repeating a matching request preserves
existing files and creates only missing metadata.

New workspaces record the installed default layout and the selected Compact modeler revision.
Repeating preparation preserves the declared layout. To start construction in the same
invocation, add
`--begin-construction PRODUCER --exclusive`. Agent Tools checks the source before registering a new model and returns the attempt in `started.attempt`. For a separately prepared
workspace, use `ca modeler lifecycle begin`. Both paths invalidate current qualification before
edits. See the [lifecycle operations](../../apps/agent-tools/model-lifecycle-operations.md) for
construction, reconciliation, review, and maintenance.

## Prepare The Inputs

Activate the [installed CLI environment](install-toolkit.md). Select the source directory, a
relative source scope, and the modeler. For Git, the source directory must be the
worktree root; select a subdirectory through the source scope. Preparation
rejects a nested source directory before creating or associating a model.
`ca resources` prints the root containing the selected
installation's modelers and contracts.

Source and wheel installations supply the Compact modeler. Use `--modeler-root`
to select another prepared package with the requested identity. Existing contexts also require the package's recorded
revision.

Validation can execute policies from that package. On macOS these policies have
no enforced hard memory bound; select packages whose policies you trust, or use
Linux when validation requires that bound. Read the
[policy execution limits](validate-a-system-model.md#policy-execution-limits) before
selecting an externally supplied package.

Choose the source Repository ID, for example `repo:example`. Preparation records it in
`model/source.yaml` so evidence can refer to the source checkout. The model uses the
repository title for the system unless you supply `--system-title`. Perspective IDs such as
`perspective:architecture` are local to the selected model. Preparation records the observed Git branch or detached HEAD, commit when
available, and whether working files have changes. A directory outside Git
requires no branch. Dirty files require the user's informed consent.

### Models created with an earlier layout

Workspace preparation preserves existing files and rejects unsupported layouts. To convert
a single-repository model from layout 0.8.0 to 0.9.0, keep the complete original model
directory or a commit that contains it.

1. Copy only `model/` into an empty model directory. Leave `state.yaml`, `validation.yaml`,
   `source-inventory.yaml`, and the workflow records with the original. They describe the
   old model and its checks.
2. In `model/corpus-context.yaml`, set `layout_version` to `0.9.0` and select a
   compatible modeler revision.
   Copy the `title` of the `modeled_system` entry whose ID matches `system` to the
   top-level `title`. Omit it only if you want to display the repository title from
   `model/source.yaml`. Remove `corpus`, `namespace`, `system`, `modeled_system`, and
   each Perspective’s `system` field. Keep the source repository binding in `model/source.yaml`.
3. Update system references to `model:system`, Perspective IDs and dependency targets to
   `perspective:<area-name>`, and all affected links and evidence IDs together.
   [Validate the copy](validate-a-system-model.md#validate-current-files) with
   `ca validate-model --corpus-root /path/to/copy --repository-id repo:example`,
   substituting the repository ID from `model/source.yaml`. A pass checks the converted content.
4. To establish a new maintenance baseline for a committed Git source, run
   `ca associate-model /path/to/copy` from the source worktree. Complete
   [construction and reconciliation](../../apps/agent-tools/model-lifecycle-operations.md)
   for all four construction groups in the converted directory.

### Personal and shared models

Set `SOURCE_DIR` to the source worktree. For a main worktree created with
`--separate-git-dir`, set `core.worktree` in the local Git configuration to the
absolute path of the intended worktree, or select a linked worktree recorded by
the clone. CA checks this binding before creating, opening, or reassociating a model.
On first creation CA allocates a personal directory under
`~/.continuous-assurance/models/`. CA records the association in the `clones`
section of your `~/.continuous-assurance/config.json` file. Use
`ca associate-model` to change which model a clone uses. CA preserves your
other settings when it updates this section.
All linked worktrees of that clone use the same model. Each operation reads source files from the
worktree where it was invoked. The model survives removal of that worktree.
Creating or associating a model lets any assistant connected to your CA server read it,
including a chat opened in another project.

If you create `config.json` yourself, save it as a regular file in your CA home.
CA rejects symbolic links and Windows reparse points because the file controls
which models connected assistants can read. On macOS and Linux, keep it private
with `chmod 600 ~/.continuous-assurance/config.json`.
Save manual edits between registration commands. CA rereads the file after
preparing the model, but editors can still write during final publication.

You can model separate repositories at the same time when each has its own model
directory. In your CA home, `config.lock` appears while CA publishes a
changed registry entry. If a writer stops before publication, leave the file
in place. The next registration cleans it up. If registration reports
`corpus.workspace-registry-busy`, check the current selection and retry once
other registrations and edits finish.
Keep `state/clone-registry.guard` in place during contention so every writer
uses the same lock.

Run the following command from any worktree of the source clone to use an existing shared model.

```sh
ca associate-model /path/to/assurance-models/models/example
```

CA checks the model and its declared Repository before updating your private selection.
If the model came from another installation or directory, browsing can show the
author's recorded result. To establish local evidence, follow
[Verify an imported model locally](../../apps/agent-tools/model-lifecycle-operations.md#verify-an-imported-model-locally).
Neither association nor `ca validate-model` creates the private verification receipts.

Your team manages the shared checkout and publishes edits. To create a model there, supply
`--model-directory /path/to/assurance-models/models/example` during preparation. The parent
directory must already exist. A different active selection requires explicit reassociation.

`ca modeler workspace locate --source-directory "$SOURCE_DIR"` returns the calling worktree,
model root, and clone ID. An unavailable selection produces a diagnostic. Outside Git, supply
both `--source-directory` and `--model-directory` for each operation.

## Run Preparation

Run the command from any working directory using the absolute source path.

```sh
ca modeler workspace prepare \
  --source-directory "$SOURCE_DIR" \
  --source-scope . \
  --modeler compact \
  --repository-id repo:example
```

`detailed` remains a recognized modeler identity, but this release supplies no
Detailed modeler package. Selecting it reports an unavailable package and does
not substitute the Compact modeler.
Use `--source-scope .` for the whole repository or a relative directory such as `src` for an existing directory-scoped model. To bind focused coverage, replace that argument with `--scope-file /path/to/scope.yaml`. For example, an application with separate runtime code and tests could use this file.

```yaml
areas:
  - responsibility: Run a container on an assigned node
    paths: [src/runtime, tests/runtime_test.py]
```

Paths name individual files or directories relative to the source repository. Existing
directory and whole-repository models retain their recorded coverage. To add an area,
pass a file of additions with `--add-scope` to `lifecycle maintenance-plan` and
`lifecycle begin --operation maintenance`. Reuse the recorded responsibility name
to extend its locations. The successful baseline grows after validation and completion.
An addition converts a scalar scope to named areas, retaining the original path
under `Full coverage of <path>`. Preparation accepts the original selection or
any previously recorded subset of responsibility/path pairs and returns the full
recorded scope. It preserves the expanded binding on disk. New named paths in a
clean Git checkout must exist with exactly their committed spelling. Maintenance
also requires the proposed inventory policy to include committed source for each
added responsibility before recording the expansion.
The source directory and scope must remain outside the selected model. A
relative source scope cannot select Git metadata. Setup paths must stay inside
the model after resolving symlinks.

The same command can be run again. On reuse, existing titles are preserved; a
supplied Repository locator must match the source declaration. Conflicting
identities or revisions require an explicit correction to the selection or
context. Preparation preserves existing model data.

### Prepared Workspace

Successful initialization creates:

```text
<model_root>/
  model/corpus-context.yaml
  model/source.yaml
```

The context records graph identities, the layout, and the modeler selection. Source metadata
records the selected repository, source scope, and accepted working files. Workflows add their
own records as needed. Repeating preparation preserves the binding when the source checkout
changes branches.

## Interpret The Result

Standard output contains one JSON object conforming to the
[preparation result schema](../../contracts/continuous-assurance/schemas/workspace-preparation.schema.yaml).
Successful output includes:

| Field | Meaning |
| --- | --- |
| `outcome: ready` | The setup checks passed and required setup entries exist. |
| `source` | Source Repository identity, canonical directory, and relative scope. |
| `model_root`, `context_path` | Resolved model directory and its context file. |
| `modeler`, `modeler_root`, `area_root` | Selected package identity, revision, and resource paths. |
| `created` | Setup entries added during this invocation; `[]` when nothing changed. |

These paths belong to the current invocation. Keep source files, the binding,
and selected resources stable while downstream tools use them. Run preparation
again after a known binding or resource change. The result is not a durable
binding record or an immutable capture of the source.

| Exit status | Meaning and next step |
| --- | --- |
| `0` | Setup is ready; inspect the returned paths before authoring. |
| `1` | Setup rejected an input, existing context, path, or write. Read the diagnostic, correct the reported cause, and rerun. |
| `2` | Arguments are invalid, or tooling resources cannot support preparation. Argument and unavailable-runtime errors appear on standard error; errors from preparation use the JSON diagnostic envelope. |

Preflight failures leave setup content unchanged. A write failure can leave
completed additions; its diagnostic names them and the path needing correction.
Retain those additions and retry after fixing access or conflicts. Preparation
installs a complete new context without replacing a destination that already
exists. Temporary context files use names beginning with `.#workspace-`, which
the layout excludes. If an interrupted write leaves one behind, a retry preserves
it and can complete initialization. Inspect a reported cleanup failure before
removing its temporary file.

Preparation performs read-only Git queries and invokes no modeling agent. Subsequent
model construction, deterministic validation, semantic review, and any operator
publication are separate operations under the
[selected model workspace contract](../../contracts/continuous-assurance/model-workspace.md).
