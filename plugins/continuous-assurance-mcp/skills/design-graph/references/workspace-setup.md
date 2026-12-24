# Workspace Setup

The installed Design Graph skill selects the runtime that prepares the
system model workspace. Use the following instructions from that runtime’s
resource root.

- **Coordinator.** Use `apps/agent-tools/workspace-operations.md` to
  select the preparation arguments, set the source scope and interpret
  the returned paths. “Start a modeling operation” distinguishes fresh
  construction from an operation on a prepared workspace.
- **Source checks.** Read `modelers/shared/prepared-model-inputs.md` to
  identify the checks the worker must apply to the prepared workspace.

## Inspect The Selection

1. **Source directory and scope.** Use the selected source directory. For a
   checkout, the selection can name responsibilities and their
   repository-relative locations. A directory outside Git, including an
   extracted archive, uses the directory itself as its root. If the CLI
   identifies an enclosing Git worktree, use its named root and keep the
   original selection as the relative scope. Give modeling a directory
   containing the source files. Leave archive extraction to the user.

2. **Source observation and consent.** Python owns source observation. For new
   construction, use the combined preparation and first-group entry below. Relay
   a dirty-source decision request verbatim. The explanation must cover what
   will be modeled, why Git history cannot update it later, and the need to
   delete and reconstruct it for an update. If the user declines, stop. Pass
   `--accept-dirty` only after consent.

3. **Locating, creating, or associating a model.** Use
   `modeler workspace locate --source-directory SOURCE` to obtain the registered
   model and the calling worktree. On a fresh clone, a request to construct a
   model authorizes personal creation with the combined first-group entry below.
   For a request to associate an existing shared model, invoke
   `ca associate-model MODEL` from the source clone. Once a model is
   registered, a configured assistant can use its own MCP connection to
   consult that model by source worktree, including from another project.
   Relay an unusable selection to the user. For a source outside Git, carry the
   explicitly supplied model directory into each operation.

4. **Recorded selection and progress.** Read `model/corpus-context.yaml` and
   `model/source.yaml` under the returned model root. Use
   `lifecycle progress --source-root SOURCE` to recover the phase, completed
   groups and next action. Reuse their identities, modeler/package revision,
   scope and branch. Inspect only the current operation's fixed semantic record
   and completion summaries needed to recover progress. Do not load Facets,
   whole inventories, source files, or detailed construction accounts into the
   coordinator.

5. **Existing model directories.** An empty existing model directory can be
   initialized under the fresh-workspace defaults. A populated directory with
   missing, incompatible, or contradictory metadata requires a correction or
   rebuild decision. Preserve its contents. Preparation does not migrate an old
   layout. Do not change existing identities, scope, branch, modeler revision,
   or links to make preparation succeed.

6. **Modeler package selection.** Resolve the selected modeler package before
   reading its group sequence or briefing the user. Use an explicitly supplied
   package root when present. Otherwise use `modelers/<modeler>` under the
   selected runtime resource root, with `compact` as the fresh-workspace
   default. Check its `modeler.yaml` identity and revision against the requested
   or retained selection. Preserve its canonical path for preparation. An
   unavailable or mismatched package blocks the run.

## Fresh-Workspace Defaults

1. For a new local model, use the following defaults unless the user supplies
   alternatives.

   - **Modeler.** Use the compact modeler (`compact`) bundled with the runtime.
   - **Source repository.** Use the repository ID in the existing source binding. For a new
     model, derive `repo:<slug>` from the source directory name unless the user supplies an ID.
     Each model has its own perspective and evidence addresses. Moving or renaming a checkout
     leaves those addresses unchanged.
   - **Source profile.** Use the compact modeler’s source eligibility matrix in
     `modelers/compact/methodology/main.md#source-eligibility-and-coverage-evidence`
     under the selected runtime resource root. Delegate explicit file-role
     classification and each group's effective selection to the worker under
     that method. Descriptive design prose cannot support source-derived claims.
   - **Construction scope.** Use all groups unless the user narrowed the scope.
     Let each worker derive its subjects and questions under the selected
     workflow and supplied system boundary, preserving the user's explicit
     requirements and limits.

2. **Recording source coverage.** Record whole-repository coverage with
   `--source-scope .`. For focused work, pass `--scope-file` with the agreed
   responsibilities and literal directory or file paths, including tests where
   they live elsewhere. Follow “Select source coverage” in
   `apps/agent-tools/workspace-operations.md` and keep the scope file outside
   the source and model. An established `.` or directory binding keeps its
   original meaning and inventory policy. Existing models grow through
   maintenance.

3. **Briefing and model destination.** Brief the user on the modeling choices
   above. For a Git clone, ordinary creation uses the CLI default. Pass
   `--model-directory MODEL` on creation when the user or CI supplies a
   destination. The operator acquires and publishes shared checkouts.

4. **Single-writer assumption and stable inputs.** Use the coordinator’s stated
   single-writer assumption for every worker’s `--exclusive` argument. Source,
   resources and the model binding must stay stable during execution. Apply the
   workflow's source and resource checks on resumption.

   Evidence of a conflicting writer or a change to the invocation's fixed
   source, governing resources, or model binding invalidates that assurance.
   Preserve the candidate and records, stop writes and dependent operations, and
   report the conflict to the Human. Follow the selected workflow's drift and
   recovery rules before any further modeling. Renewed assurance alone does not
   make the retained attempt resumable. Changed source during unfinished
   construction requires fresh construction, with the partial model retained for
   inspection. Authorized writes by this sequence's workers are not conflicting
   activity.

## Prepare And Bind

For a Git clone, `workspace prepare` uses `~/.continuous-assurance/` for
`config.json`, its `config.lock` staging file, and
`state/clone-registry.guard`. Even when reusing a registered model, preparation
takes the guard and can remove an interrupted staging file. If this CA home is
outside the sandbox's writable roots, request write access to the CA home for
that preparation command on its first call. Access to `state/` alone is
insufficient. Also include the selected model directory when preparation will
write there, and its parent when the directory must be created. A source outside
Git needs access to its explicit model destination without a clone registry.

1. **For a fresh construction,** assign the first worker its
   preparation inputs and executor identity. Have it run the installed
   `modeler workspace prepare` with the selected directory, source scope, modeler and source repository ID, plus `--begin-construction PRODUCER --exclusive`. This
   checks admission before preparing and registering the selected model. The
   result contains both the ready paths and `started.attempt`. Use that attempt
   for the first group. Relay any `source_note` so the user knows whether later
   maintenance is possible. A dirty-source refusal creates no model. Relay
   consent if given and retry the same command. An interrupted existing attempt
   uses normal resume.

2. **For an unfinished attempt,** use its authorized model
   directory and `lifecycle progress`. Reuse the initialized context and
   recorded source scope. Send its attempt ID and outstanding work to the owner.
   An interrupted expansion resumes directly through lifecycle begin. The
   transient scope file is unnecessary.

3. **For a prepared workspace,** use the existing selection and ordinary
   preparation arguments for its source worktree. Outside Git, include the
   explicitly supplied model directory. Keep the recorded identities and
   modeler.

Give each worker the paths from the ready result, the selected model, the
source profile and the requested scope. Include the assurance that the
source, resources and model binding will remain stable.

The Python lifecycle observes Git at the operation's boundaries. Maintenance
uses the selected clean target (default HEAD) and its verified Git baseline. An
incompatible model remains available for inspection wherever its recorded layout
and modeler can be read.
