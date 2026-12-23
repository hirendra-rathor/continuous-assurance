# Continuous Assurance Toolkit

The Continuous Assurance Toolkit helps developers and reviewers trace software
requirements to the components that implement them and the tests intended to
verify them.

The toolkit builds a **system model** from a source repository. The Design
Graph shows how requirements, components, interfaces, state and tests relate
to one another. A reviewer can compare a claim in the graph with the source
code or test it cites.

- **Explore a system model.** Run `ca browse` to open a personal or shared
  model in Design Explorer. The browser works without a coding assistant.
- **Build or update a model.** The Continuous Assurance MCP plugin provides
  the Design Graph skill for Codex and Claude Code. The skill can build a
  model from a repository or update it after a commit.
- **Validate the model.** Run `ca validate-model` to check the model files and
  their relationships. Assessing the accuracy of a claim requires reviewing
  its supporting evidence.

## Get started

Install the toolkit on [macOS or Linux](https://github.com/hirendra-rathor/continuous-assurance/blob/main/docs/user/install-toolkit.md)
or [Windows 11 x64](https://github.com/hirendra-rathor/continuous-assurance/blob/main/docs/user/install-toolkit-on-windows.md).
Then [build a Design Graph](https://github.com/hirendra-rathor/continuous-assurance/blob/main/docs/user/build-and-maintain-a-design-graph.md)
or [connect a shared system model](https://github.com/hirendra-rathor/continuous-assurance/blob/main/docs/user/manage-system-model-workspaces.md).

[Documentation](https://github.com/hirendra-rathor/continuous-assurance/blob/main/docs/README.md) · [Report an issue](https://github.com/hirendra-rathor/continuous-assurance/issues) · [MIT License](https://github.com/hirendra-rathor/continuous-assurance/blob/main/LICENSE)
