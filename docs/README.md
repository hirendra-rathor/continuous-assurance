# Continuous Assurance Toolkit

## Contents

1. **[Users](#1-users)**
   - [1.1. Set up the toolkit](#11-set-up-the-toolkit)
   - [1.2. Build a Design Graph or open a shared model](#12-build-a-design-graph-or-open-a-shared-model)
   - [1.3. Explore the graph](#13-explore-the-graph)
   - [1.4. Check and maintain the model](#14-check-and-maintain-the-model)
   - [1.5. Use the standalone skills](#15-use-the-standalone-skills)
2. **[Maintainers](#2-maintainers)**
   - [2.1. Develop and test a change](#21-develop-and-test-a-change)
   - [2.2. Prepare a release](#22-prepare-a-release)
3. **[API consumers](#3-api-consumers)**
   - [3.1. Query a Design Graph with Python](#31-query-a-design-graph-with-python)
   - [3.2. Investigate a design question over MCP](#32-investigate-a-design-question-over-mcp)
   - [3.3. Automate checks from the command line](#33-automate-checks-from-the-command-line)

## Overview

The Continuous Assurance Toolkit helps reviewers assess whether software
built with AI coding assistants meets human-defined requirements. It
represents a **system model** as a **Design Graph** that links requirements
to components and tests.

## 1. Users

### 1.1. Set up the toolkit

Choose the guide for your platform. After installation, activate the
environment in each new terminal before running `ca`.

| Task | macOS and Linux | Windows 11 x64 |
| --- | --- | --- |
| Install the toolkit | [PyPI or GitHub](user/install-toolkit-on-macos-and-linux.md) | [PyPI or GitHub](user/install-toolkit-on-windows.md) |
| Activate the environment | [Shell](user/install-toolkit-on-macos-and-linux.md#activate-the-toolkit-environment) | [Command Prompt](user/install-toolkit-on-windows.md#activate-the-toolkit-environment) |
| Connect a coding assistant | [Codex or Claude Code](user/install-toolkit-on-macos-and-linux.md#continuous-assurance-mcp-skills) | [Codex or Claude Code](user/install-toolkit-on-windows.md#connect-an-assistant) |
| Update the toolkit | [Choose an update command](user/install-toolkit-on-macos-and-linux.md#update-an-installation) | [Choose an update command](user/install-toolkit-on-windows.md#upgrade-and-recover) |

### 1.2. Build a Design Graph or open a shared model

- **Create a personal model.** Use the **Design Graph** skill in Codex or Claude Code to
  [build a Design Graph from your repository](user/build-and-maintain-a-design-graph.md).
- **Use your team’s model.** [Associate it with your local clone](user/manage-system-model-workspaces.md#associate-a-shared-model).
  You can explore it without a coding assistant.

### 1.3. Explore the graph

1. [Open Design Explorer](../apps/design-explorer/operations.md#run-and-configure)
   and [choose a perspective](../modelers/compact/reading-a-model.md) that fits
   your question. [Look up unfamiliar terms](../apps/design-explorer/operations.md#explore-model-definitions)
   as you go.
2. [Inspect the evidence for a connection](../apps/design-explorer/operations.md#inspect-a-connection)
   and compare the claim with the source.

To explore with a coding assistant, [verify its access to the model](user/build-and-maintain-a-design-graph.md#verify-assistant-access-to-the-model)
and ask **Explore Design** to walk you through a common user task.

### 1.4. Check and maintain the model

- [Validate the current model](user/validate-a-system-model.md) after a
  build or update.
- [Request an independent review](user/build-and-maintain-a-design-graph.md#request-an-independent-review)
  to assess whether the evidence supports the model’s claims.
- [Resume an interrupted build or update a completed model](user/build-and-maintain-a-design-graph.md#resume-or-update-a-system-model).
- [Reload the graph in Design Explorer](../apps/design-explorer/operations.md#reload-and-recover)
  or diagnose a failed reload.

### 1.5. Use the standalone skills

**Design Proposal** and **Explore Design** work directly from repository
files without the toolkit. [Install the skills or the standalone plugin](../README.md#install-and-update-the-skills),
then [try the skills in your project](../README.md#using-the-skills).
For a specific release, [install the plugin by tag](user/install-standalone-plugin-by-tag.md).

## 2. Maintainers

### 2.1. Develop and test a change

1. [Prepare the development environment](../DEVELOPMENT.md). For skill changes,
   [check which plugins need updating](maintainers/develop-plugins.md).
2. [Test a local build](maintainers/test-local-builds.md). To diagnose a
   slowdown, [profile system model operations](maintainers/profile-system-model-operations.md).
   To investigate a Markdown or reference error,
   [check individual system model files](maintainers/check-system-model-files.md).
3. [Run the checks for your change](../DEVELOPMENT.md#validation-checkpoints)
   before opening or updating a pull request.

### 2.2. Prepare a release

- **Toolkit.** For a live test of a release candidate,
  [check how Codex or Claude Code builds and updates a model](maintainers/qualify-system-modeling.md).
  When the candidate is ready, [release the Python package](../distribution/python-release.md).
- **Standalone plugin.** [Test and publish the plugin](maintainers/test-and-release-standalone-plugin.md)
  as a GitHub release.

## 3. API consumers

### 3.1. Query a Design Graph with Python

1. [Open a registered model](api/read-and-compile-system-models.md#read-a-registered-system-model)
   or [build a snapshot from committed files](api/read-and-compile-system-models.md#select-a-committed-model).
   To try the examples, use the [queue model](api/read-and-compile-system-models.md#use-the-queue-example).
2. [Search the graph](api/query-a-design-graph.md) for a design decision
   and inspect its supporting evidence.
3. [Run a predefined query](api/predefined-graph-queries.md) to find
   dependencies or tests that target the selected subject.

### 3.2. Investigate a design question over MCP

[Check the MCP connection to a registered model](../apps/corpus-mcp/stdio-operations.md).
Then [run the investigation example](../apps/corpus-mcp/operations.md#runnable-investigation-example)
to trace a search result to its evidence.

### 3.3. Automate checks from the command line

[Prepare a workspace](../apps/agent-tools/workspace-operations.md), then
[inspect source files, changes and modeling records](../apps/agent-tools/operations.md).
For continuous integration, [validate a committed system model](api/validate-a-committed-system-model.md)
and save the report for the revision under review.
