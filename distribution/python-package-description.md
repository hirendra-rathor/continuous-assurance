# Continuous Assurance Toolkit

The Continuous Assurance Toolkit helps developers and reviewers assess
whether software built with AI coding assistants meets human-defined
requirements. It provides evidence for deciding which behaviors to trust
and where further checks are needed for safe operation.

The toolkit builds a **system model** from the source code and tests in a
repository. It represents that model as a **Design Graph**. The nodes
describe requirements, components, interfaces, state and tests. Links
between nodes record how components contribute to a requirement and which
behaviors the tests are intended to verify.

Starting with a requirement, a reviewer can trace those links to the cited
code and tests. Comparing that evidence with the original requirement can
reveal discrepancies, such as a failure condition the implementation
overlooks or the tests leave unexamined.

- **Explore a system model.** Run `ca browse` to open a personal or shared
  model in **Design Explorer**. The browser works without a coding assistant.
- **Build or update a model.** The **Design Graph** skill in the Continuous
  Assurance MCP plugin lets Codex or Claude Code build a model from a
  repository and update it after a commit.
- **Validate the model.** Run `ca validate-model` to check the model files
  and their relationships. Assessing the accuracy of a claim requires
  reviewing its supporting evidence.

## Get started

1. **Install the toolkit.** Follow the
   [macOS and Linux guide](https://github.com/hirendra-rathor/continuous-assurance/blob/main/docs/user/install-toolkit-on-macos-and-linux.md)
   or the [Windows 11 x64 guide](https://github.com/hirendra-rathor/continuous-assurance/blob/main/docs/user/install-toolkit-on-windows.md).
2. **Set up a system model.** [Build a Design Graph](https://github.com/hirendra-rathor/continuous-assurance/blob/main/docs/user/build-and-maintain-a-design-graph.md)
   from the repository or [connect a shared system model](https://github.com/hirendra-rathor/continuous-assurance/blob/main/docs/user/manage-system-model-workspaces.md).

[Documentation](https://github.com/hirendra-rathor/continuous-assurance/blob/main/docs/README.md) · [Report an issue](https://github.com/hirendra-rathor/continuous-assurance/issues) · [MIT License](https://github.com/hirendra-rathor/continuous-assurance/blob/main/LICENSE)
