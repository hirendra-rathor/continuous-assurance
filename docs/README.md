# Continuous Assurance Toolkit

The Continuous Assurance Toolkit helps reviewers assess whether software
built with AI coding assistants meets human-defined requirements. It
represents a **system model** as a **Design Graph**. Reviewers can trace
the links between requirements, components and tests to check the
implementation against the intended behavior.

## Get started

- **Explore a shared system model.** [Install the toolkit](user/install-toolkit.md),
  [associate the model with a clone](user/manage-system-model-workspaces.md)
  and [open Design Explorer](../apps/design-explorer/operations.md#run-and-configure).
  This route works without a coding assistant.
- **Build a Design Graph.** To create a model from a source repository,
  install the toolkit and MCP plugin on [macOS or Linux](user/install-toolkit.md)
  or [Windows 11 x64](user/install-toolkit-on-windows.md). Then
  [build the graph and check a claim against the source](user/build-and-maintain-a-design-graph.md).
- **Use the standalone skills.** Design Proposal and Explore Design can work
  directly from repository files. [Install the skills or the standalone plugin](../README.md#install-and-update-the-skills).
  To reproduce an earlier release, [install the plugin by tag](user/install-standalone-plugin-by-tag.md).

## Work with a system model

Before running `ca` in a new terminal, [activate the toolkit environment](user/install-toolkit.md#activate-the-toolkit-environment).

- **Read the graph.** [Explore the vocabulary](../apps/design-explorer/operations.md#explore-model-definitions),
  [read the system perspectives](../modelers/compact/reading-a-model.md)
  or [inspect the evidence for a connection](../apps/design-explorer/operations.md#inspect-a-connection).
- **Use an assistant.** [Check the MCP connection](../apps/corpus-mcp/stdio-operations.md)
  and [investigate a design question](../apps/corpus-mcp/operations.md#runnable-investigation-example).
- **Maintain a system model.** [Resume, update or review a model](user/build-and-maintain-a-design-graph.md)
  or [choose a personal or shared model](user/manage-system-model-workspaces.md).
- **Check model files.** [Validate a system model](user/validate-a-system-model.md),
  [check individual files](user/check-system-model-files.md) or
  [recover from a failed reload](../apps/design-explorer/operations.md#reload-and-recover).
- **Update an installation.** [Upgrade the runtime and refresh assistant profiles](user/install-toolkit.md#update-an-installation).

## Automate an investigation

- **Use Python.** [Read or compile a system model](api/read-and-compile-system-models.md),
  [query its Design Graph](api/query-a-design-graph.md) and
  [run predefined queries](api/predefined-graph-queries.md).
- **Use the command line.** [Prepare a workspace for automation](../apps/agent-tools/workspace-operations.md),
  [inspect source files, changes and modeling records](../apps/agent-tools/operations.md)
  or [validate a committed model in CI](user/validate-a-system-model.md#validate-a-committed-corpus).

For development, testing and releases, see the [maintainer guide](../DEVELOPMENT.md).
