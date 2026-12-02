# Connect an Assistant to Assurance Models

Run `ca setup --assistant codex` or `ca setup --assistant claude` from the
installed wheel environment. Setup installs Continuous Assurance MCP from the wheel’s local marketplace.
The plugin declares one stdio server and supplies four skills. The
launcher uses that runtime's absolute Python with `-I -m continuous_assurance`
and starts without a project path. `ca modeler doctor --assistant codex` (or `claude`)
checks the integration. See the [installation guide](../../docs/install-skills.md#public-skills)
for alternate profiles, upgrades, and portable plugins. The assistant owns the stdio connection;
closing it releases its captures. No background service is required.

## Select and inspect a model

Call `open_workspace` with the absolute Git worktree root as `source_root`.
The server verifies the main or linked worktree and reads its registered model.
Creating or associating a model makes it readable to any assistant connected to
your CA server, including a chat working in another project.

The result supplies `workspace_id` and `status`. Use the workspace ID with
`corpus_status` and `close_workspace`. If status includes `snapshot_id`, use it
with `corpus_snapshot`, `graph_query`, `read_facet`, and `read_aspect`. The server
validates model metadata, source association where local identities are available,
recorded evidence, and compilation. It does not run Git or producer policies.
Disclose the status diagnostics and unverified current checkout freshness when
using the graph. Historical qualification does not certify today's source files.

Captures remain unchanged when model files change. Open the workspace again to
capture edits and close obsolete handles. The connection limit of 16 includes
captures in progress. Closing a retained handle makes room for another capture.
Handles and cursors cannot be transferred to another connection. The server
rechecks the registration before each read. If the model is reassociated, the
worktree is removed, or a bound directory is replaced, reopen to get a current handle.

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
