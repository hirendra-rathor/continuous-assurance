# Develop the Continuous Assurance plugins

Choose the distribution that contains the change. Design Proposal and Explore
Design ship in both plugins. Keep their shared instructions and examples in
sync while preserving the additional graph access in the MCP plugin.

| Plugin | Source | How to test |
| --- | --- | --- |
| Standalone **Continuous Assurance** | `plugins/continuous-assurance/skills/` | [Build the ZIP and test its marketplace](test-and-release-standalone-plugin.md) |
| **Continuous Assurance MCP** | `plugins/continuous-assurance-mcp/skills/` | [Install a local wheel](test-local-builds.md#test-a-build-from-this-worktree) and check the [four skills](../user/install-toolkit.md#continuous-assurance-mcp-skills) |

## Check shared changes

- **Skills and assets.** Update the diagram and language guides and the
  line-counter example in both plugins. Each skill’s
  `references/diagram-examples.md` embeds two SVGs from its `assets/` directory.
  Copy the same updated SVG to both distributions.
- **Design decisions.** Update `proposal-decisions-and-checks.md` in both copies
  of Design Proposal. Check its six-perspective overview and collaboration
  diagrams. Explore Design uses this sequence by default.
- **Source evidence.** Both skills share an evidence guide within each plugin.
  The standalone skills must work from code, tests and documentation without
  the toolkit. Keep the registered Design Graph procedure in the MCP version.
- **Standalone installation.** Check the [individual skills](../../README.md#install-and-update-the-skills)
  and [marketplace catalog](../../.claude-plugin/marketplace.json). Use
  [disposable profiles](test-and-release-standalone-plugin.md#prepare-disposable-profiles).

## Check the MCP plugin

1. **Isolate the candidate.** Use a dedicated runtime and assistant profile.
   Load a [portable export](../user/install-toolkit.md#portable-plugin) in
   a separate profile.
2. **Check discovery.** Start a fresh session. Verify each namespaced skill,
   the runtime path and the stdio connection. Check graph-backed answers
   against claims in a registered system model.
3. **Follow a modeling request.** Design Graph coordinates authoring through
   the CLI. Trace Modeling explains a run from its records. For live runs,
   follow [system modeling qualification](qualify-system-modeling.md).

## Validate the package and instructions

To check an individual skill with the prepared checkout’s interpreter, run
`.venv/bin/python -m tools.skill_packages validate design-proposal`. The command
checks resource ownership and defaults to the MCP skills. Add
`--source-root plugins/continuous-assurance/skills` for the standalone copy.

Run `make validate-skills` for the standalone plugin and shared tooling.
For the full MCP bundle and native installer, run
`uv run --locked python -m tools.testing --stage component --component modeling-skills`.
Package checks fail at the first unusable
prerequisite or defect. They validate skill metadata, UI metadata, permitted files, and local
Markdown links and heading anchors. All four skills require `agents/openai.yaml` for Codex UI metadata.
Both Codex and Claude Code use each skill’s `SKILL.md` instructions.

1. **Installation and packaging.** Use disposable profiles to check origin
   conflicts, interrupted installation, cache updates, disablement and removal.
   Verify the four MCP skills, portable and native manifests, runtime bindings
   and exclusion of private skills in the bundle and wheel.
2. **Instruction quality.** Review changed behavior against realistic requests
   and the skill's intended use. Package checks do not run an assistant.
3. **Delivery.** The `skills` component covers the standalone consumer and
   tracing packages and shared installer. The `modeling-skills` component
   depends on it and checks the full bundle and runtime binding. Follow the
   [delivery checkpoints](../../DEVELOPMENT.md#validation-checkpoints) before publishing.
