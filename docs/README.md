# Using Design Graph

Use the Python toolkit to browse a model in Design Explorer. Add
**Continuous Assurance MCP** to build and query models with an assistant.
The separate [Continuous Assurance plugin](https://github.com/hirendra-rathor/continuous-assurance#install-and-update-the-skills)
provides Design Proposal and Explore Design without the toolkit.

| What you want to do | Where to start |
| --- | --- |
| Install a published release on macOS or Linux | [Install from PyPI](https://github.com/hirendra-rathor/continuous-assurance/blob/main/docs/install-skills.md#install-from-pypi) |
| Test the CLI and four MCP skills from a checkout | [Use a separate runtime and assistant profile](modeling-development.md#test-a-build-from-this-worktree) |
| Use a supplied wheel or portable plugin | [Install the toolkit](install-skills.md#manual-installation) or [load the export](install-skills.md#portable-plugin) |
| Install and use Design Graph from Windows Command Prompt | [Install a Windows x64 wheel, build a model, and maintain it](windows.md) |
| Upgrade an installed runtime | [Update the package and its native plugins](install-skills.md#update-an-installation) |
| Build, resume, maintain, or review a model | [Model a source directory](modeling-skills.md) |
| Use a shared model | [Associate it with the clone](model-workspace.md#personal-and-shared-models) and [verify an imported model locally](../apps/agent-tools/model-lifecycle-operations.md#verify-an-imported-model-locally) |
| Browse an existing model | [Open Design Explorer](../apps/design-explorer/operations.md#run-and-configure) and [read the system perspectives](../modelers/compact/reading-a-model.md) |
| Find the claims behind a connection | [Inspect a relationship in the graph](../apps/design-explorer/operations.md#inspect-a-connection) |
| Explore the definitions before building a model | [Open Design vocabulary without a model](../apps/design-explorer/operations.md#explore-model-definitions) |
| Validate the selected model | [Check current files and interpret the result](corpus-integrity.md#validate-current-files) |
| Connect an assistant to the model | [Configure stdio MCP](../apps/corpus-mcp/stdio-operations.md) and [query the model](../apps/corpus-mcp/operations.md) |
| Recover from a failed Design Explorer reload | [Inspect the failure and recorded diagnostics](../apps/design-explorer/operations.md#reload-and-recover) |

## Direct operations

- [Prepare a workspace](model-workspace.md) for a direct modeling operation or external model storage.
- [Check individual committed Markdown files](authoring-checks.md) or [validate a committed corpus in CI](corpus-integrity.md#validate-a-committed-corpus).
- [Use Agent Tools](../apps/agent-tools/operations.md) to read source files, inspect committed changes, and work with modeling records.

## Python APIs and evaluation

- [Compile selected model files](corpus-compilation.md) or [inspect validation through Python](corpus-integrity.md#python-interfaces).
- [Query a captured graph](graph-access.md), follow [corpus lenses](corpus-lenses.md), or run a [stdio investigation example](../apps/corpus-mcp/operations.md#runnable-investigation-example).
- [Measure preparation stages](corpus-timing.md) or [evaluate modeling runs](../evaluations/README.md).

## Development and release

- For checkout setup, package development, and host qualification, use the [development guide](../DEVELOPMENT.md).
- [Test a specific release of the skills-only plugin](install-skills-plugin-release.md) in Claude Code or Codex.
- [Review and publish the skills-only plugin](testing-plugin.md#review-and-publish-a-github-release) from GitHub Actions.
- [Build and release the Python package](../distribution/python-release.md) from GitHub Actions.
- [Qualify a published distribution and archive its evidence](../tools/release_qualification/operations.md) with an explicitly invoked release check.
