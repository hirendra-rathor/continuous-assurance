# Build and maintain a Design Graph

## Contents

1. **[Build a Design Graph](#1-build-a-design-graph)**
   - [1.1. Check for uncommitted changes and untracked files](#11-check-for-uncommitted-changes-and-untracked-files)
   - [1.2. Check line endings on Windows](#12-check-line-endings-on-windows)
   - [1.3. Ask the assistant to build the graph](#13-ask-the-assistant-to-build-the-graph)
   - [1.4. Follow construction and reconciliation](#14-follow-construction-and-reconciliation)
2. **[Check the result](#2-check-the-result)**
3. **[Inspect the evidence](#3-inspect-the-evidence)**
   - [3.1. Inspect a connection in Design Explorer](#31-inspect-a-connection-in-design-explorer)
   - [3.2. Verify assistant access to the model](#32-verify-assistant-access-to-the-model)
4. **[Request an independent review](#4-request-an-independent-review)**
5. **[Resume or update a system model](#5-resume-or-update-a-system-model)**

<a name="build-the-first-graph"></a>

## 1. Build a Design Graph

The **Design Graph** skill builds a **system model** from a source
repository. The graph connects requirements to the components that
implement them and the tests intended to verify them. **Design Explorer**
displays these connections alongside the supporting evidence.

**Prerequisites.** Use Codex or Claude Code with native subagents enabled.
Install and check the **Continuous Assurance MCP** plugin for
[macOS or Linux](install-toolkit-on-macos-and-linux.md#continuous-assurance-mcp-skills)
or [Windows](install-toolkit-on-windows.md#connect-an-assistant).

### 1.1. Check for uncommitted changes and untracked files

Run `git status --short --untracked-files=all` at the root of the Git
worktree you want to model. The command should print nothing. If it lists
changes or untracked files (marked `??`), commit what you want to include,
set aside the rest and check again.

The **Design Graph** skill checks the entire worktree and builds the graph
from the files on disk. The current commit doesn’t include local edits or
untracked files, so it can’t serve as the **baseline** for a graph built
with those changes. Without a baseline, you’ll have to rebuild the graph
when the code changes.

<a name="prepare-a-windows-repository"></a>

<a name="use-an-existing-repository"></a>

### 1.2. Check line endings on Windows

The toolkit accepts both LF and CRLF. To establish a baseline, it checks
that the line endings in each text file match what Git stores for that
file. On Windows, Git can convert LF to CRLF during checkout even when
`git status` shows no changes.

1. **Check the line endings.** In Command Prompt, run `git ls-files --eol`
   at the project root. With a clean worktree, `i/` shows the line endings
   stored in Git and `w/` shows those in your working copy.

   | First two columns | What to do |
   | --- | --- |
   | `i/lf w/lf` or `i/crlf w/crlf` | Keep the file as it is. |
   | `i/lf w/crlf` | Use LF in the working copy. |
   | `i/crlf w/lf` | Use CRLF in the working copy. |

   If all files match, [ask the assistant to build the graph](#13-ask-the-assistant-to-build-the-graph).

2. **Correct a mismatch.** Leave your existing checkout intact. Clone the
   repository into a new directory with automatic conversion disabled.
   Replace the example URL with your repository’s URL.

   ```bat
   git clone --config core.autocrlf=false --config core.eol=lf https://example.org/team/project.git "%USERPROFILE%\Projects\ca-model"
   cd /d "%USERPROFILE%\Projects\ca-model"
   git ls-files --eol
   ```

   If you switch branches, rerun `git ls-files --eol`. Once the line
   endings match, use the new clone for the build.

   If they still differ, look for a rule such as `eol=crlf` in the `attr/`
   column. Ask the repository maintainer how to preserve the stored line
   endings when `.gitattributes` overrides the clone settings.

### 1.3. Ask the assistant to build the graph

Start a new Codex or Claude Code session in the worktree you checked.

> Build a Design Graph for this repository.

The prompt should activate the **Design Graph** skill. If it doesn’t,
select `$continuous-assurance-mcp:design-graph` in Codex or
`/continuous-assurance-mcp:design-graph` in Claude Code and repeat the prompt.

Check what the assistant plans to model and where it will save the result.
Keep the working files unchanged until the build finishes.

Linked worktrees of the same clone share the graph. Wait for a build or
update to finish before requesting another one in any chat or worktree.

<a name="how-the-assistant-builds-the-graph"></a>

### 1.4. Follow construction and reconciliation

The assistant session that receives the request acts as the **coordinator**.
It manages workspace preparation and reports progress in the original
session. By default, the request covers both construction and reconciliation.

- **Construction.** The coordinator assigns a separate agent to each of
  four groups of related design topics. The first agent models state and
  subsystems. The next three build on the earlier results to describe
  architecture, domain and verification in that order.
- **Reconciliation.** A final agent checks that the four groups describe
  the system consistently and resolves discrepancies between them.

<a name="check-the-result"></a>

## 2. Check the result

The coordinator’s report identifies the completed groups, the location
of the model records and any unfinished work.

Run these checks at the root of the worktree where the assistant built or
updated the graph. If Codex used a linked worktree, run them there. Each
worktree can be on a different commit.

Activate the toolkit environment on
[macOS or Linux](install-toolkit-on-macos-and-linux.md#activate-the-toolkit-environment)
or [Windows](install-toolkit-on-windows.md#activate-the-toolkit-environment).
[Install jq](https://jqlang.org/download/) if you don’t already have it.
The commands below work in a macOS or Linux shell and in Windows Command Prompt.

1. **Confirm the baseline.** `git rev-parse HEAD` prints the current commit.
   `ca modeler lifecycle progress` reports the build status and the commit
   recorded as the baseline.

   ```sh
   git rev-parse HEAD
   ca modeler lifecycle progress --source-root . | jq -c "{state, baseline}"
   ```

   Check that `state` is `complete` and `baseline` matches the commit on
   the first line, as in this example.

   ```text
   f09f4197455ba9fb3e1f94af26539b0e19e5b284
   {"state":"complete","baseline":"f09f4197455ba9fb3e1f94af26539b0e19e5b284"}
   ```

   If the run is incomplete, the baseline is `null` or the commits differ,
   [check how to resume or update the model](#resume-or-update-a-system-model).

2. **Check conformance.** `ca validate-model` checks the structure of
   the model and the relationships between its parts.

   ```sh
   ca validate-model --format json | jq -c "{outcome, coverage}"
   ```

   Check that `outcome` is `pass` and `coverage` is `complete`.

   ```json
   {"outcome":"pass","coverage":"complete"}
   ```

   If the result differs or no summary appears, run `ca validate-model`
   on its own and [review the diagnostics](validate-a-system-model.md#interpret-a-full-validation-result).

3. **Open Design Explorer.** Run `ca browse` to [inspect the evidence](#3-inspect-the-evidence)
   in your default browser. If you need diagrams, [install the Mermaid CLI](https://github.com/hirendra-rathor/continuous-assurance/blob/main/apps/design-explorer/operations.md#render-diagrams).
   When you finish using Design Explorer, press Ctrl+C in the terminal to
   stop the server.

## 3. Inspect the evidence

Use Design Explorer to follow a connection to its source, or ask a
configured assistant to explain what the system does.

<a name="inspect-a-connection"></a>

### 3.1. Inspect a connection in Design Explorer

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
   for other evidence.

<a name="verify-assistant-access-to-the-model"></a>

### 3.2. Verify assistant access to the model

Start a fresh Codex or Claude Code session in the same worktree and ask
the assistant to find the system’s purpose in the graph.

> Use the Continuous Assurance MCP server to find **Purpose and Scope**
> under **Domain** in this repository’s Design Graph. Show me the title
> of the entry and summarize what the system does and who it serves.

Then ask **Explore Design** to walk you through an everyday example.

> Show me how someone uses this system to complete one common task.
> What do they do first, and what result do they see?

<a name="request-an-independent-review"></a>

## 4. Request an independent review

An independent review is optional when you build, explore or update a graph.
During reconciliation, a separate agent checks that the parts of the model
agree. If you want a second opinion on whether the model accurately describes
the software, ask the **Design Graph** skill for an independent review.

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

<a name="resume-or-update-a-system-model"></a>

## 5. Resume or update a system model

If a run stopped, check the last recorded action before asking the
assistant to continue. For a completed model, compare its baseline
with the current source commit.

| Situation | Request or action |
| --- | --- |
| Same source, resources and model after an interruption | Check lifecycle progress and ask “Continue the interrupted construction from the last recorded action.” |
| Source changed during unfinished construction | Stop. Retain the partial model and records for inspection. Resolve the change and plan fresh construction before removing any work. |
| Completed, verified baseline and a clean descendant commit | Ask “Maintain the model through the current commit.” Check progress and validation again. With no new changes, expect the same baseline. |
| Imported model or missing local receipts | [Verify the baseline locally](manage-system-model-workspaces.md#verify-a-shared-system-model) before requesting maintenance. |
| Another session is changing the graph, resources changed or the Git history is incompatible | Keep the model as it is. Follow the [lifecycle recovery procedure](../../apps/agent-tools/model-lifecycle-operations.md) before updating it. |

An upgrade preserves the layout and Semantic Area releases recorded in
the model. The toolkit can reuse a released version while its governing
contracts still match. It checks locally supplied resources by content.
To identify which software performed an earlier check, consult its saved
validation result. See [workspace versioning](../../product/design/versioning-specification.md#selected-workspace-layout).
