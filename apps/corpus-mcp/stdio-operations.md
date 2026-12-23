# Connect an Assistant to Assurance Models

Follow the [MCP setup and verification steps](../../docs/user/install-toolkit.md#continuous-assurance-mcp-skills)
for Continuous Assurance MCP. Use the same assistant profile for setup, Doctor
and the new session. The assistant starts the stdio server without a project
path. Closing the connection releases all its captures. No background service
is required.

## Select and inspect a model

Creating or associating a model makes it readable to any assistant connected to
your CA server, including a chat working in another project.

1. **Select the worktree.** Call `open_workspace(source_root)` with the absolute
   root of the main or linked Git worktree. The server verifies the worktree
   and captures its registered model. Retain `workspace_id` and `status`.
2. **Check readability.** If `status.snapshot_id` is missing, inspect
   `corpus_status(workspace_id)` and resolve the diagnostics before reopening.
   Otherwise pass that ID to `corpus_snapshot(snapshot_id)` and use it for
   [queries and authored reading](operations.md) through `graph_query`,
   `read_facet` and `read_aspect`.
3. **Report limitations.** The server checks model metadata, source association
   where local identities are available, recorded evidence and compilation.
   It runs neither Git nor producer policies. Disclose the diagnostics and
   explain that historical qualification leaves current checkout freshness
   unverified.
4. **Capture edits.** Open the workspace again on the same connection.
   Existing captures retain their original content. The server rechecks the
   registration before each read. If the model is reassociated, a worktree
   disappears or a bound directory is replaced, open the current worktree
   again and restart the investigation with the new snapshot.
5. **Release unused captures.** Call `close_workspace(workspace_id)` when
   finished. Each connection allows 16 captures, including opens in progress.
   Handles and cursors belong to that connection and expire with their capture.

## Recover from selection failures

For `corpus.workspace-unassociated`, use the root of a registered Git worktree.
Create a personal model or run `ca associate-model MODEL` from the clone to
register an existing model. For `corpus.workspace-layout-unsupported`, open a
linked worktree or set `core.worktree` in the registered clone’s local Git config
to the canonical main-worktree path. A separate Git directory requires that
backlink for a main-worktree open. For `corpus.workspace-ambiguous`, correct
duplicate entries in the private registry. An invalid registry or mismatched source binding
returns a diagnostic. Repair the reported condition before reopening.

For a direct operator check, Agent Tools exposes the same validator:

```sh
ca modeler workspace inspect \
  --source-directory /absolute/project \
  --model-directory /absolute/model \
  --allowed-root /absolute/project \
  --allowed-root /absolute/model
```

Each `--allowed-root` is an explicit operator grant for that invocation. The
command returns capture identity, selection context, recorded qualification,
progress, and diagnostics. It does not persist the snapshot or modify files.
Agents must use this operation instead of devising model-validation checks.

Use `ca mcp serve --help` for trusted launch options. The installed CLI supplies
its resource root; the standalone `corpus-mcp --tooling-root PATH` requires it.
Unusable schemas or resources fail startup with a diagnostic on stderr. Model selection and capture happen during tool calls.
