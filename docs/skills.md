# Develop the public skills

The [Python package](install-skills.md#public-skills) supplies four skills in the **Continuous Assurance MCP** plugin. Their sources under
`plugins/continuous-assurance-mcp/skills/` are
`design-graph`, `design-proposal`, `explore-design`, and `trace-modeling`.
The modeler coordinates graph authoring through the CLI. Proposal and Explore investigate the
repository’s code, tests, and documentation and consult its registered Design Graph when
the Continuous Assurance MCP reader is available. Design Proposal shows a six-perspective
overview followed by one or more collaboration diagrams. Explore Design uses the same
sequence by default. Trace Modeling explains the execution
that produced or maintained a graph.

Build a candidate wheel and use `ca setup --assistant codex` or `claude`
in a dedicated profile to exercise the complete plugin. Start a new assistant
session to check the namespaced skills and the stdio connection.
The [modeling development procedure](modeling-development.md) covers local
wheel builds and the separate portable export.

## Public skills-only plugin

The skills-only **Continuous Assurance** plugin packages Design Proposal and Explore Design
from `plugins/continuous-assurance/skills/`. The [public marketplace](../.claude-plugin/marketplace.json)
lets users [install both skills](../README.md#install-the-continuous-assurance-plugin) directly from GitHub.
They work without the Python toolkit. Keep the diagram and language guides and the wording of
each line-counter example in sync across both plugins. Edit the example diagrams as SVGs in
the MCP plugin. From the repository root, run `python3 scripts/render_plugin_diagrams.py`
to refresh the public plugin’s four PNGs. Only this rendering step needs `rsvg-convert`
from librsvg and the Arial font used in the drawings.

Update `proposal-decisions-and-checks.md` in both copies of Design Proposal. Within each plugin,
the two skills share a source evidence guide. The MCP version includes the registered Design Graph procedure.
Use the [plugin testing guide](testing-plugin.md) to check installation or build the plugin ZIP.

Use the prepared checkout’s interpreter to validate a skill, for example
`.venv/bin/python -m tools.skill_packages validate design-proposal`. The command
checks that the interpreter’s resources belong to the checkout. Pass `--source-root`
to `validate` to check a skill in another directory.

## Validation

Run `make validate-skills` while iterating. Package checks fail at the first unusable
prerequisite or defect. They validate skill metadata, UI metadata, permitted files, and local
Markdown links and heading anchors. All four skills require `agents/openai.yaml` for Codex UI metadata.
Both Codex and Claude Code use each skill’s `SKILL.md` instructions.

Installer tests use disposable profiles to check origin conflicts, interrupted native installation, cache updates, disablement and removal. Bundle and wheel tests verify all four public packages, portable and host plugin
manifests, runtime bindings, and exclusion of private skills. These checks do not execute an
assistant or establish the semantic quality of instructions. Review behavioral changes against
realistic requests and the skill's intended use.

The `skills` component owns the standalone consumer and tracing packages and shared installer.
The `modeling-skills` component also checks the complete release bundle and runtime binding;
it depends on `skills`. Follow the [delivery checkpoints](../DEVELOPMENT.md#validation-checkpoints)
before publishing.
