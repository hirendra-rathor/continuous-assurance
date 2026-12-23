# Continuous Assurance

Which part of a service decides whether to retry a failed request? Which tests
exercise that decision? Continuous Assurance helps developers and reviewers
trace questions like these from requirements to code and tests.

The toolkit builds a **system model** from a software repository. A Design Graph
connects the requirements, components, interfaces, state and tests described in
the model. Follow a connection to inspect the evidence behind it.

- **Explore an existing graph.** Open a personal or shared model in Design Explorer
  with `ca browse`. The browser works without a coding assistant.
- **Build and update a graph.** Connect Codex or Claude Code through the
  Continuous Assurance MCP plugin. Ask the Design Graph skill to model a
  repository or update the model after a commit.
- **Check a model.** Run `ca validate-model` to find problems in the model files
  and their relationships. Review the cited evidence to judge accuracy.

## Get started

Install the toolkit on [macOS or Linux](https://github.com/hirendra-rathor/continuous-assurance/blob/main/docs/user/install-toolkit.md)
or [Windows 11 x64](https://github.com/hirendra-rathor/continuous-assurance/blob/main/docs/user/install-toolkit-on-windows.md).
Then [build a Design Graph](https://github.com/hirendra-rathor/continuous-assurance/blob/main/docs/user/build-and-maintain-a-design-graph.md)
or [connect a shared system model](https://github.com/hirendra-rathor/continuous-assurance/blob/main/docs/user/manage-system-model-workspaces.md).

[Documentation](https://github.com/hirendra-rathor/continuous-assurance/blob/main/docs/README.md) · [Report an issue](https://github.com/hirendra-rathor/continuous-assurance/issues) · [MIT License](https://github.com/hirendra-rathor/continuous-assurance/blob/main/LICENSE)
