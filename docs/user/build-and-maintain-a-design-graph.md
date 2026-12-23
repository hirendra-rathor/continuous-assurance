# Build and maintain a system model

This procedure uses the **Continuous Assurance MCP** plugin.

1. **Prepare the assistant.** [Install the MCP skills and check their runtime](install-toolkit.md#continuous-assurance-mcp-skills).
   Start a fresh Codex or Claude Code session in the source directory with native
   delegation enabled.
2. **Request a model.** Ask `design-graph` to build the model. The coordinator
   explains the scope and storage selection, prepares the workspace, and
   delegates construction and reconciliation.

Use `explore-design` to explain the design and `design-proposal` to plan a change.
Both consult the Design Graph when available and check the relevant code,
tests, and documentation in the worktree.

## Select model storage

A modeling request in a Git clone creates a personal model in your CA home. Start a new chat
in any linked worktree to use it. To use a team model, run `ca associate-model MODEL` from a
worktree, or ask your assistant to associate that directory for this clone. Any chat connected to your CA server can then read its model. The
[workspace procedure](manage-system-model-workspaces.md) covers creation in CI and explicit non-Git sources.

Construction accepts a Git checkout or a directory on disk. When working files have uncommitted
changes, the coordinator explains their effect and asks whether to proceed. Only complete
construction and reconciliation at a verified clean commit establish the baseline for
incremental Git maintenance. The coordinator states its single-writer assumption. Let it finish before starting another run on the same model.

## Invoke and inspect

In Codex, select `$design-graph`. In Claude Code, select `/design-graph`. Describe the
outcome in ordinary language.

- “Build a model of this repository.”
- “Continue the interrupted construction.”
- “Maintain the model through the current commit.”
- “Independently review this model for the scope we agreed.”

The coordinator reports progress, the outcome, record paths and remaining work. An interrupted
phase can resume against the same source. A detected source change during unfinished
construction requires fresh construction. For maintenance, provide a clean target commit
reachable from the completed baseline. See the
[lifecycle operations](../../apps/agent-tools/model-lifecycle-operations.md) for checkpoints and
diagnostics.

Updating the installed software preserves the model’s layout and area releases. Released
resources can be reused when the governing contracts agree. Locally supplied resources still
require their content checks. A saved pass identifies the software that ran validation. See the
[workspace versioning rules](../../product/design/versioning-specification.md#selected-workspace-layout).

Use `ca browse` to read a completed model, `ca validate-model` to check current files, and
`ca mcp serve` through a configured client to inspect readable model content. Check the reported
scope and source currency when interpreting an answer. A passing validation result establishes
conformance. Independent review assesses meaning and evidence, and the operator decides
publication.

## Prepared operations and independent review

For one operation on a prepared workspace, supply its ready result, stable source and model
binding and selected scope. Name the group for bounded construction. For
independent review, give the candidate, acceptance scope, reviewer identity and any preceding
assessment the review requires. The coordinator delegates to a fresh reviewer.

When using a portable modeling plugin, supply the absolute interpreter from the matching virtual
environment. Use the [package update procedure](install-toolkit.md#update-an-installation) to match
an exported plugin to its Git commit and check its runtime.
