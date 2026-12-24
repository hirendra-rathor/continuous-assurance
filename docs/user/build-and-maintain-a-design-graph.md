# Build and maintain a Design Graph

The **Design Graph** skill builds a **system model** from a source
repository. The graph connects requirements to the components that
implement them and the tests intended to verify them. **Design Explorer**
displays these connections alongside the supporting evidence.

If the team already maintains a model for the repository,
[associate it with the clone](manage-system-model-workspaces.md) and
[inspect a connection](#inspect-a-connection). Otherwise, build the first
model at a clean Git commit so later updates can use the repository’s history.

## Build the first graph

1. **Check the source revision.** At the root of the Git worktree, confirm
   that `git status --short` is empty. Record the commit from `git rev-parse HEAD`
   and keep the checkout unchanged throughout the run.
2. **Prepare the assistant.** [Install and check the Continuous Assurance MCP plugin](install-toolkit.md#continuous-assurance-mcp-skills).
   The plugin is available in every project opened with the configured
   assistant profile. For a portable plugin, supply the absolute path to
   the Python interpreter from the matching runtime release. Enable native
   subagents and start a fresh Codex or Claude Code session in the source
   worktree.
3. **Request the graph.** Select `$continuous-assurance-mcp:design-graph`
   in Codex or `/continuous-assurance-mcp:design-graph` in Claude Code.

   > Build a Design Graph for this repository.

4. **Check the proposed scope and destination.** The assistant describes
   what it will model and where it will save the result. To limit the
   scope, name the responsibilities, source paths and tests to include.
   Linked worktrees of the same clone share the selected model. Allow
   only one writer to that model at a time.

If the assistant reports uncommitted changes, commit the intended changes
before proceeding to preserve the option of later updates. A model built
from uncommitted files requires deletion and reconstruction to incorporate
later changes. A source directory outside Git also lacks a commit from
which to update the model.

### How the assistant builds the graph

The assistant session that receives the request acts as the **coordinator**.
It manages workspace preparation and reports progress in the original
session. By default, the request covers both construction and reconciliation.

- **Construction.** The coordinator assigns a separate agent to each of
  four groups of related design topics. The first agent models state and
  subsystems. The next three build on the earlier results to describe
  architecture, domain and verification in that order.
- **Reconciliation.** A final agent checks that the four groups describe
  the system consistently and resolves discrepancies between them.

## Check the result

The coordinator’s report identifies the completed groups, the location of
the model records and any unfinished work. To check the report against the
source and model, [activate the toolkit environment](install-toolkit.md#activate-the-toolkit-environment)
and run these commands from the same worktree root on macOS or Linux.
For Command Prompt, use the [Windows commands](https://github.com/hirendra-rathor/continuous-assurance/blob/main/docs/user/install-toolkit-on-windows.md#check-the-result).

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

For further investigation, ask **Explore Design** to compare a graph
claim with the current code and tests. **Design Proposal** can use the
findings to plan a change. The [configured assistant](https://github.com/hirendra-rathor/continuous-assurance/blob/main/apps/corpus-mcp/stdio-operations.md)
starts its own MCP server to query the model. Graph citations in the
response distinguish an investigation of the model from an answer based
on the source alone.

## Resume or update a system model

| Situation | Request or action |
| --- | --- |
| Same source, resources and model after an interruption | Check lifecycle progress and ask “Continue the interrupted construction from the last recorded action.” |
| Source changed during unfinished construction | Stop. Retain the partial model and records for inspection. Resolve the change and plan fresh construction before removing any work. |
| Completed, verified baseline and a clean descendant commit | Ask “Maintain the model through the current commit.” Check progress and validation again. With no new changes, expect the same baseline. |
| Imported model or missing local receipts | [Verify the baseline locally](manage-system-model-workspaces.md#verify-a-shared-system-model) before requesting maintenance. |
| Conflicting writer, changed resources or incompatible history | Preserve the candidate. Follow the [lifecycle recovery procedure](../../apps/agent-tools/model-lifecycle-operations.md) before further writes. |

An upgrade preserves the layout and Semantic Area releases recorded in
the model. The toolkit can reuse a released version while its governing
contracts still match. It checks locally supplied resources by content.
To identify which software performed an earlier check, consult its saved
validation result. See [workspace versioning](../../product/design/versioning-specification.md#selected-workspace-layout).

## Request an independent review

Validation checks the structure of the model. An independent review
examines whether the evidence supports its claims. For example, a model
can pass validation even if it attributes a behavior to a test that
exercises a different part of the system.

A normal build ends after reconciliation. The Design Graph skill runs an
independent review only on a separate request.

- **New model.** Before accepting the model as an accurate description
  of the system, request an [independent review](../../modelers/shared/system-model-completion.md#independent-review)
  covering every group in the proposed scope.
- **Updated model.** Successful maintenance advances the baseline without
  a review. Request a separate review if a decision depends on the updated
  claims.

For a decision limited to the way the model describes the tests, the
request can focus on the Verification group.

> Independently review the Verification group in this system model.

The coordinator assigns a fresh agent that did not build, reconcile or
maintain the model. In this example, the reviewer checks which tests
the model identifies and what they are intended to verify. The findings
apply only to Verification. Judging the adequacy of the tests requires a
separate examination of their assertions.

Keep the source and model unchanged during the review. The reviewer
records findings and one of three recommendations in `review.md` in the
model directory.

- **Accept.** No finding prevents acceptance within the reviewed scope.
  Check any remaining observations before relying on the model.
- **Revise.** A finding prevents acceptance. Compare it with the cited
  evidence and request the correction separately. After validation,
  request another review of the corrected claims and the parts of the
  model that depend on them.
- **Defer.** The reviewer could not reach a conclusion. Resolve the
  reported obstacle, such as missing evidence or an open decision,
  before requesting another review.

The reviewer leaves the model unchanged. The operator decides whether
to accept or publish it.
