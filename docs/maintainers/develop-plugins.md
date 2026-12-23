# Develop the Continuous Assurance plugins

The public [Continuous Assurance plugin](#public-skills-only-plugin) provides
Design Proposal and Explore Design. The unreleased **Continuous Assurance MCP**
plugin adds Design Graph and Trace Modeling.

## Continuous Assurance MCP

The [four MCP skills](../user/install-toolkit.md#continuous-assurance-mcp-skills) live
under `plugins/continuous-assurance-mcp/skills/`.

1. **Isolate the candidate.** [Build and install a local wheel](test-local-builds.md#test-a-build-from-this-worktree)
   in its own runtime and assistant profile. Use a separate profile for a
   [portable export](../user/install-toolkit.md#portable-plugin).
2. **Check discovery.** Start a fresh session and check the namespaced skills
   and stdio connection. Design Graph coordinates authoring through the CLI.
   Trace Modeling explains the run that created or maintained the graph.
3. **Check the shared skills.** Design Proposal and Explore Design investigate
   code, tests and documentation and consult the registered graph when available.
   Design Proposal shows a six-perspective overview followed by collaboration
   diagrams. Explore Design uses that sequence by default.

## Public skills-only plugin

The skills-only **Continuous Assurance** plugin packages Design Proposal and Explore Design
from `plugins/continuous-assurance/skills/`. Users can [install both skills](../../README.md#install-and-update-the-skills)
through their coding assistant or install the plugin from the [public marketplace](../../.claude-plugin/marketplace.json).
They work without the Python toolkit. Keep the diagram and language guides and each
skill’s line-counter example in sync across both plugins. The example in
`references/diagram-examples.md` embeds the two SVGs in that skill’s `assets/`
folder. When a diagram changes, update both plugins with the same SVG.

Update `proposal-decisions-and-checks.md` in both copies of Design Proposal. Within each plugin,
the two skills share a source evidence guide. The MCP version includes the registered Design Graph procedure.
Use the [plugin testing guide](test-and-release-standalone-plugin.md) to check installation or build the plugin ZIP.

Use the prepared checkout’s interpreter to validate a skill, for example
`.venv/bin/python -m tools.skill_packages validate design-proposal`. The command
checks that the interpreter’s resources belong to the checkout. Pass `--source-root`
to `validate` to check a skill in another directory.

## Validation

Run `make validate-skills` while iterating. Package checks fail at the first unusable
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
