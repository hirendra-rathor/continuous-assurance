# Build and maintain a Design Graph

The Design Graph skill builds a **system model** from a source repository.
It records how the system works and cites the code and tests that support
its claims. Design Explorer displays these relationships as a graph.

If the team already maintains a model for the repository,
[associate it with the clone](manage-system-model-workspaces.md) and
[inspect a connection](#inspect-a-connection). Otherwise, build the first
model at a clean Git commit so later updates can use the repository’s history.

## Build the first graph

1. **Identify the source revision.** At the root of the Git worktree, confirm
   that `git status --short` is empty. Record the commit from `git rev-parse HEAD`
   and keep the checkout unchanged throughout the run.
2. **Prepare the assistant.** [Install and check the Continuous Assurance MCP plugin](install-toolkit.md#continuous-assurance-mcp-skills).
   For a portable plugin, supply the absolute path to the Python interpreter
   from the matching runtime release. Enable native subagents and start a
   fresh Codex or Claude Code session in the source worktree.
3. **Request construction and reconciliation.** Select the Design Graph skill
   with `$continuous-assurance-mcp:design-graph` in Codex or
   `/continuous-assurance-mcp:design-graph` in Claude Code. The following
   request covers the entire repository.

   > Build a Design Graph for this repository at the current commit. Complete
   > construction and reconcile all four groups. Report the scope, baseline
   > commit, validation result and any remaining work.

4. **Confirm the scope and destination.** Before assigning work, the
   coordinator describes the source selection and model location. For a
   narrower scope, specify the responsibilities, source paths and tests to
   include. By default, linked worktrees of the same Git clone share one
   personal model. Allow only one writer to that model.

   **Access extends across projects.** Any assistant connected to the
   Continuous Assurance MCP server can read the system models registered
   in the profile.

5. **Resolve uncommitted changes.** If the coordinator reports a dirty
   worktree, stop and commit the intended changes to retain the option of
   updating the model later. Proceed with uncommitted files only after
   accepting that a later update will require deleting and rebuilding the
   model. An [explicit source directory outside Git](manage-system-model-workspaces.md#prepare-a-workspace-directly)
   also lacks a Git maintenance baseline.

## Check the result

The coordinator reports which groups finished, where it saved the records
and what remains open. To compare that report with the source and model,
run the following commands from the same worktree root in the activated
environment on macOS or Linux. For Command Prompt, use the
[Windows commands](https://github.com/hirendra-rathor/continuous-assurance/blob/main/docs/user/install-toolkit-on-windows.md#check-the-result).

```sh
git rev-parse HEAD
ca modeler lifecycle progress --source-root "$PWD"
ca validate-model --format json
ca browse
```

- **Confirm the baseline.** A complete run at a clean Git commit should
  report `complete` and a baseline matching the commit printed by Git. If a
  phase remains open, [resume the run](#resume-or-update-a-system-model).
- **Check conformance.** Look for `outcome: pass` and `coverage: complete`.
  [Resolve any diagnostics](validate-a-system-model.md) before relying on a
  failed or incomplete result. Validation checks the model’s structure and
  relationships. It cannot establish a maintenance baseline or determine
  whether a claim accurately describes the software.

## Inspect a connection

Design Explorer links each displayed connection to the underlying claims.
To assess a design decision, compare the claim with the cited implementation
and the conditions under which it applies.

1. **Identify the revision.** Compare **Graph details** with the source
   commit and working files. If a reload failed, the previous graph may
   still be visible. Check **Diagnostics** and **How to update**.
2. **Select a claim.** Select **Open design graph**, then **Topic Connections**.
   Choose a topic and select an arrow under **Selected connections**.
   A dashed arrow can summarize several relationships. Inspect the direction
   and conditions of each underlying claim.
3. **Compare the evidence.** Open the citation and compare the referenced
   lines with the explanation. If the citation does not resolve, record its
   ID and diagnostic, then [inspect the connection](https://github.com/hirendra-rathor/continuous-assurance/blob/main/apps/design-explorer/operations.md#inspect-a-connection)
   for other evidence. Press Ctrl+C in the terminal to stop the server.

For further investigation, ask Explore Design to cite the graph claim and
compare it with the current code and tests. Design Proposal can use those
findings to plan a change. A [configured MCP client](https://github.com/hirendra-rathor/continuous-assurance/blob/main/apps/corpus-mcp/stdio-operations.md)
starts `ca mcp serve`. Check the citations to determine whether the assistant
consulted the graph or relied solely on the source.

## Resume or update a system model

| Situation | Request or action |
| --- | --- |
| Same source, resources and model after an interruption | Check lifecycle progress and ask “Continue the interrupted construction from the last recorded action.” |
| Source changed during unfinished construction | Stop. Retain the partial model and records for inspection. Resolve the change and plan fresh construction before removing any work. |
| Completed, verified baseline and a clean descendant commit | Ask “Maintain the model through the current commit.” Check progress and validation again. With no new changes, expect the same baseline. |
| Imported model or missing local receipts | [Verify the baseline locally](manage-system-model-workspaces.md#verify-a-shared-system-model) before requesting maintenance. |
| Conflicting writer, changed resources or incompatible history | Preserve the candidate. Follow the [lifecycle recovery procedure](../../apps/agent-tools/model-lifecycle-operations.md) before further writes. |

Toolkit upgrades preserve the recorded layout and Semantic Area releases.
Released resources remain usable while their governing contracts agree.
The toolkit checks locally supplied resources by content. A saved validation
result identifies the software that performed the check. See
[workspace versioning](../../product/design/versioning-specification.md#selected-workspace-layout).

## Prepared operations and independent review

A prepared workspace also supports individual operations. The requested
scope determines what the coordinator can delegate and which conclusions
the operator can draw from the result.

- **For a single operation**, supply the [ready result](manage-system-model-workspaces.md#interpret-the-result),
  the source and model paths, and the selected scope. Keep the binding stable.
  For construction limited to one group, name that group.
- **For an independent review**, identify the completed candidate, acceptance
  scope, reviewer, basis for independence and any earlier assessment. Request
  a fresh reviewer through the coordinator. A review of the Verification
  group, for example, can identify missing or contradictory evidence in the
  implementation and tests. Its conclusions cover only that group.

The operator decides whether to publish the model.
