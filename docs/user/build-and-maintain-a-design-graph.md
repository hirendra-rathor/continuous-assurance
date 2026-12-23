# Build and maintain a Design Graph

Start with a question the system model should answer. For example, which
component rejects an invalid request, and which test exercises that decision?
Use the Design Graph skill to build the model, then follow a connection back
to the source to check the answer.

If a team already maintains a model for this clone, [associate that model](manage-system-model-workspaces.md)
and go straight to [inspecting the graph](#inspect-a-connection).

## Build the first graph

1. **Choose a clean source commit.** Open the root of the Git worktree.
   Run `git status --short` and `git rev-parse HEAD`. Keep the checkout stable
   until the run finishes. A clean commit lets the assistant update the model
   later using Git history.
2. **Start a fresh session.** [Install and check Continuous Assurance MCP](install-toolkit.md#continuous-assurance-mcp-skills).
   Enable native subagents in Codex or Claude Code. For a portable plugin,
   supply the absolute Python interpreter from the matching runtime release.
3. **Request the graph.** Select Design Graph under Continuous Assurance MCP.
   Use `$continuous-assurance-mcp:design-graph` in Codex or
   `/continuous-assurance-mcp:design-graph` in Claude Code. For a whole
   repository, use this request.

   > Build a Design Graph for this repository at the current commit. Complete
   > construction and reconcile all four groups. Report the scope, baseline
   > commit, validation result and any remaining work.

4. **Check the scope and destination.** The coordinator describes the selection
   before delegating work. For focused coverage, name the responsibilities,
   source paths and tests to include. By default, a Git clone gets one personal
   model shared by its linked worktrees. Any assistant connected to the
   Continuous Assurance MCP server can read the models registered in the
   profile. Allow only one writer per model.
5. **Decide how to handle working files.** If the coordinator reports
   uncommitted changes, stop and commit the intended changes for an updatable
   model. Proceed with dirty files only after accepting that the model describes
   those files and will need deletion and reconstruction for an update.
   An [explicit directory outside Git](manage-system-model-workspaces.md#prepare-a-workspace-directly)
   also lacks a Git maintenance baseline.

## Check the result

The coordinator reports completed work, record paths and outstanding issues.
From the same source root in the activated environment, run the following
commands on macOS or Linux. For Command Prompt, use the
[Windows commands](https://github.com/hirendra-rathor/continuous-assurance/blob/main/docs/user/install-toolkit-on-windows.md#check-the-result).

```sh
git rev-parse HEAD
ca modeler lifecycle progress --source-root "$PWD"
ca validate-model --format json
ca browse
```

- **Confirm completion.** For a full run at a clean Git commit, expect
  `complete` and a baseline matching the commit printed by Git. If a phase
  remains open, [resume the run](#resume-or-update-a-system-model).
- **Check conformance.** Look for `outcome: pass` and `coverage: complete`.
  [Resolve validation diagnostics](validate-a-system-model.md) before relying
  on a failed or incomplete result. A pass alone establishes neither a
  maintenance baseline nor the accuracy of a claim.

## Inspect a connection

1. **Check currency.** In Design Explorer, compare **Graph details** with the
   source commit and working files. If a reload failed, the previous graph
   may still be visible. Check **Diagnostics** and **How to update**.
2. **Follow a claim.** Select **Open design graph**, then **Topic Connections**.
   Choose a topic related to the question. Under **Selected connections**,
   select an arrow. Read the direction and conditions of the original claims,
   especially when a dashed arrow summarizes several relationships.
3. **Check the evidence.** Open a claim’s citation and compare the indicated
   source lines with the explanation. For an unresolved reference, record
   its ID and diagnostic. [Inspect the connection](https://github.com/hirendra-rathor/continuous-assurance/blob/main/apps/design-explorer/operations.md#inspect-a-connection)
   for other evidence. Press Ctrl+C in the terminal to stop the server.

To continue in an assistant, ask Explore Design to cite the graph claim and
check the current code and tests. Use Design Proposal to plan a change.
A [configured MCP client](https://github.com/hirendra-rathor/continuous-assurance/blob/main/apps/corpus-mcp/stdio-operations.md) starts
`ca mcp serve`. Check whether the answer used the graph or only the source.

## Resume or update a system model

| Situation | Request or action |
| --- | --- |
| Same source, resources and model after an interruption | Check lifecycle progress and ask “Continue the interrupted construction from the last recorded action.” |
| Source changed during unfinished construction | Stop. Retain the partial model and records for inspection. Resolve the change and plan fresh construction before removing any work. |
| Completed, verified baseline and a clean descendant commit | Ask “Maintain the model through the current commit.” Check progress and validation again. With no new changes, expect the same baseline. |
| Imported model or missing local receipts | [Verify the baseline locally](manage-system-model-workspaces.md#verify-a-shared-system-model) before requesting maintenance. |
| Conflicting writer, changed resources or incompatible history | Preserve the candidate. Follow the [lifecycle recovery procedure](../../apps/agent-tools/model-lifecycle-operations.md) before further writes. |

Updating the toolkit preserves the recorded layout and area releases. Reuse
released resources when the governing contracts agree. Locally supplied
resources still require content checks. A saved pass records the software
that ran it. See [workspace versioning](../../product/design/versioning-specification.md#selected-workspace-layout).

## Prepared operations and independent review

- **Request a single operation.** Supply the [ready result](manage-system-model-workspaces.md#interpret-the-result),
  stable source and model binding, and selected scope. For bounded construction,
  name the group to construct.
- **Request an independent review.** Identify the completed candidate,
  acceptance scope, reviewer identity, basis for independence and any prior
  assessment. Ask the coordinator to delegate to a fresh reviewer. For example,
  “Independently review the Verification group against the implementation and
  tests. Report missing or contradictory evidence.” A group review covers only
  the selected deliverable. The operator decides whether to publish.
