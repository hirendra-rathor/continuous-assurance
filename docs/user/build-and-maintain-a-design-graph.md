# Build and maintain a Design Graph

## Contents

1. **[Build the first graph](#1-build-the-first-graph)**
   - [1.1. Choose the source revision](#11-choose-the-source-revision)
   - [1.2. Check line endings on Windows](#12-check-line-endings-on-windows)
   - [1.3. Ask the assistant to build the graph](#13-ask-the-assistant-to-build-the-graph)
   - [1.4. Follow construction and reconciliation](#14-follow-construction-and-reconciliation)
2. **[Check the result](#2-check-the-result)**
3. **[Inspect the evidence](#3-inspect-the-evidence)**
   - [3.1. Inspect a connection in Design Explorer](#31-inspect-a-connection-in-design-explorer)
   - [3.2. Verify assistant access to the model](#32-verify-assistant-access-to-the-model)
4. **[Request an independent review](#4-request-an-independent-review)**
5. **[Resume or update a system model](#5-resume-or-update-a-system-model)**
6. **[Practice a build and update on Windows](#6-practice-a-build-and-update-on-windows)**
   - [6.1. Try a disposable repository](#61-try-a-disposable-repository)
   - [6.2. Update the disposable example](#62-update-the-disposable-example)

<a name="build-the-first-graph"></a>

## 1. Build the first graph

The **Design Graph** skill builds a **system model** from a source
repository. The graph connects requirements to the components that
implement them and the tests intended to verify them. **Design Explorer**
displays these connections alongside the supporting evidence.

If the team already maintains a model for the repository,
[associate it with the clone](manage-system-model-workspaces.md) and
[inspect a connection](#inspect-a-connection). Otherwise, build the first
model at a clean Git commit so later updates can use the repository’s history.

### 1.1. Choose the source revision

Start at the root of the source worktree. If you want to practice on
Windows without using your project, [try a disposable repository](#try-a-disposable-repository).
Otherwise, confirm that `git status --short` is empty. Record the commit from
`git rev-parse HEAD` and keep the checkout unchanged throughout the run.

If the worktree has uncommitted changes, commit the intended changes
before proceeding to preserve the option of later updates. A model built
from uncommitted files requires deletion and reconstruction to incorporate
later changes. A source directory outside Git also lacks a commit from
which to update the model.

The skill covers the repository by default. For a narrower model,
[choose what to include](manage-system-model-workspaces.md#choose-what-the-model-covers)
before making the request.

<a name="prepare-a-windows-repository"></a>

<a name="use-an-existing-repository"></a>

### 1.2. Check line endings on Windows

A maintenance baseline requires a clean checkout whose files preserve
the committed bytes. Git can convert line endings even when `git status`
reports a clean worktree. Run `git ls-files --eol` in the project directory.
An entry such as `i/lf w/crlf` identifies a conversion that prevents the
modeler from establishing the baseline.

If Git converted the files, preserve the existing checkout and clone into a
new directory with conversion disabled before the first checkout. Replace
the example URL with the repository URL.

```bat
git clone --config core.autocrlf=false https://example.org/team/project.git "%USERPROFILE%\Projects\ca-model"
cd /d "%USERPROFILE%\Projects\ca-model"
git ls-files --eol
```

Check the index and working-tree endings again because the repository's
`.gitattributes` can also request conversion. Changing `core.autocrlf` in an
existing checkout leaves files already on disk as they are.

### 1.3. Ask the assistant to build the graph

1. **Prepare the assistant.** Install and check the Continuous Assurance MCP plugin
   on [macOS or Linux](install-toolkit-on-macos-and-linux.md#continuous-assurance-mcp-skills)
   or [Windows](install-toolkit-on-windows.md#connect-an-assistant).
   The plugin is available in every project opened with the configured
   assistant profile. Enable native subagents and start a fresh Codex or
   Claude Code session in the source worktree.
2. **Request the graph.** Select `$continuous-assurance-mcp:design-graph`
   in Codex or `/continuous-assurance-mcp:design-graph` in Claude Code.

   > Build a Design Graph for this repository.

3. **Check the proposed scope and destination.** The assistant describes
   what it will model and where it will save the result. Linked worktrees
   of the same clone share the selected model. Allow only one writer at a time.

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
of the model records and any unfinished work. In the original worktree,
check the baseline and validate the model before inspecting its claims.

**macOS or Linux.** [Activate the toolkit environment](install-toolkit-on-macos-and-linux.md#activate-the-toolkit-environment)
and run the following commands in your shell.

```sh
git rev-parse HEAD
ca modeler lifecycle progress --source-root "$PWD"
ca validate-model --format json
ca browse
```

**Windows.** [Activate the toolkit environment](install-toolkit-on-windows.md#activate-the-toolkit-environment)
and run these commands in Command Prompt.

```bat
git rev-parse HEAD
ca modeler lifecycle progress --source-root "%CD%"
ca validate-model --source-root "%CD%" --format json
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

The last command opens Design Explorer in your default browser. If you
need diagrams, [install the Mermaid CLI](https://github.com/hirendra-rathor/continuous-assurance/blob/main/apps/design-explorer/operations.md#render-diagrams).

## 3. Inspect the evidence

Use Design Explorer to follow a connection to its source, or ask a
configured assistant to investigate a claim in the model.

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
   for other evidence. Press Ctrl+C in the terminal to stop the server.

<a name="verify-assistant-access-to-the-model"></a>

### 3.2. Verify assistant access to the model

Start a fresh Codex or Claude Code session in the source worktree.
The assistant starts its own MCP server. No project instruction file
is required. Ask the assistant to identify the model and cite a claim.

> Use the Continuous Assurance MCP server to identify the registered
> system model. Report its source commit if available and cite the
> evidence for a claim in the graph.

Check that the response cites the graph. **Explore Design** and **Design
Proposal** can also answer from source files alone. If the assistant
cannot reach the model, [check the MCP connection](https://github.com/hirendra-rathor/continuous-assurance/blob/main/apps/corpus-mcp/stdio-operations.md).

Once you confirm access, ask **Explore Design** to compare the claim with
the current code and tests. **Design Proposal** can use the findings to
plan a change.

<a name="request-an-independent-review"></a>

## 4. Request an independent review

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
| Conflicting writer, changed resources or incompatible history | Preserve the candidate. Follow the [lifecycle recovery procedure](../../apps/agent-tools/model-lifecycle-operations.md) before further writes. |

An upgrade preserves the layout and Semantic Area releases recorded in
the model. The toolkit can reuse a released version while its governing
contracts still match. It checks locally supplied resources by content.
To identify which software performed an earlier check, consult its saved
validation result. See [workspace versioning](../../product/design/versioning-specification.md#selected-workspace-layout).

## 6. Practice a build and update on Windows

Use Command Prompt and a separate project to see how a second commit
changes the maintenance baseline.

<a name="try-a-disposable-repository"></a>

### 6.1. Try a disposable repository

Git requires an author name and email for the commit. Use a new directory
so the example files stay separate from your other work.

```bat
mkdir "%USERPROFILE%\Projects\ca-demo"
cd /d "%USERPROFILE%\Projects\ca-demo"
git init -b main
git config core.autocrlf false
echo print("Hello")>hello.py
git add -- hello.py
git commit -m "Greet the user"
```

In the new repository, [ask the assistant to build the graph](#13-ask-the-assistant-to-build-the-graph) and
[check the result](#check-the-result) with the Windows commands. Keep
this repository for the following update.

<a name="update-the-disposable-example"></a>

### 6.2. Update the disposable example

**Use only the demo repository for these commands.** First ask the assistant
to explain the greeting using the Continuous Assurance MCP server. Then
change the greeting and commit it.

```bat
echo print("Welcome")>hello.py
git add -- hello.py
git commit -m "Change the greeting"
git rev-parse HEAD
```

Ask the Design Graph skill to **maintain the model through the current commit**.
Repeat the [progress check](#check-the-result). The new baseline should match
the commit that changed the greeting. A second maintenance request with no further
source changes should preserve that baseline. The assistant should explain
why the existing model still applies.
