# Using Continuous Assurance

A **system model** describes how a software system works and records the
evidence behind that description. The **Design Graph** connects the model’s
requirements, components, interfaces, state and tests.

## Get started

- **Explore a shared system model.** [Install the toolkit](user/install-toolkit.md),
  [associate the model with a clone](user/manage-system-model-workspaces.md)
  and [open Design Explorer](../apps/design-explorer/operations.md#run-and-configure).
  This route works without a coding assistant.
- **Build a Design Graph.** [Install the toolkit and MCP plugin](user/install-toolkit.md)
  on macOS or Linux, or follow the [Windows 11 x64 guide](user/install-toolkit-on-windows.md).
  Then [build a graph and inspect the first connection](user/build-and-maintain-a-design-graph.md).
- **Use the standalone skills.** For Design Proposal and Explore Design without
  the toolkit, [install the skills or the standalone plugin](../README.md#install-and-update-the-skills).
  To reproduce an earlier release, [install the plugin by tag](user/install-standalone-plugin-by-tag.md).

## Work with a system model

- **Understand the design.** [Explore the vocabulary](../apps/design-explorer/operations.md#explore-model-definitions),
  [read the system perspectives](../modelers/compact/reading-a-model.md)
  or [inspect the evidence for a connection](../apps/design-explorer/operations.md#inspect-a-connection).
- **Ask an assistant.** [Check the MCP connection](../apps/corpus-mcp/stdio-operations.md)
  and [investigate a design question](../apps/corpus-mcp/operations.md#runnable-investigation-example).
- **Keep a graph current.** [Resume, update or review a model](user/build-and-maintain-a-design-graph.md)
  or [manage workspaces and source scope](user/manage-system-model-workspaces.md).
- **Check the results.** [Validate a system model](user/validate-a-system-model.md),
  [check individual files](user/check-system-model-files.md) or
  [recover from a failed reload](../apps/design-explorer/operations.md#reload-and-recover).
- **Update an installation.** [Upgrade the runtime and refresh assistant profiles](user/install-toolkit.md#update-an-installation).

## Automate an investigation

- **Use Python.** [Read or compile a system model](api/read-and-compile-system-models.md),
  [query its Design Graph](api/query-a-design-graph.md) and
  [run predefined queries](api/predefined-graph-queries.md).
- **Use the command line.** [Inspect source files, changes and modeling records](../apps/agent-tools/operations.md)
  or [validate a committed model in CI](user/validate-a-system-model.md#validate-a-committed-corpus).

For development, testing and releases, see the [maintainer guide](../DEVELOPMENT.md).
