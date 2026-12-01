# Develop the public skills

The [Python package](install-skills.md#public-skills) supplies four skills for personal setup
or export as the **Continuous Assurance MCP** plugin. Their sources under
`plugins/continuous-assurance-mcp/skills/` are
`design-graph`, `design-proposal`, `explore-design`, and `trace-modeling`.
The modeler coordinates graph authoring through the CLI. Proposal and Explore investigate the
repository’s code, tests, and documentation and consult its registered Design Graph when
the Continuous Assurance MCP reader is available. Trace Modeling explains the execution
that produced or maintained a graph.

For runtime-bound installation and native-host trials, use the
[modeling development procedure](modeling-development.md). For isolated development of Proposal,
Explore, or Trace Modeling, run `make skill-install-<skill-name>` from a
[prepared checkout](../DEVELOPMENT.md#prepare-the-environment), with `CODEX_SKILLS_INSTALL_ROOT`
set to an isolated absolute directory ending in `skills`. These direct package targets do not
bind a runtime and refuse to replace runtime-bound installations. Use `ca setup --assistant codex` (or `claude`)
to exercise the complete release bundle; Design Graph must be installed through that route.

The installer checks ownership before replacement, stages every selected package, and restores
previous installations if publication fails. Inspect any reported recovery actions before
retrying. Start a fresh host session to exercise the selected installation.

## Public skills-only plugin

The skills-only **Continuous Assurance** plugin packages Design Proposal and Explore Design
from `plugins/continuous-assurance/skills/`. The [public marketplace](../.claude-plugin/marketplace.json)
lets users [install both skills](../README.md#install-the-continuous-assurance-plugin) directly from GitHub.
They work without the Python toolkit. Keep their shared language and source evidence guides in sync.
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

Installer tests use temporary skill roots to cover ownership, replacement, rename retirement,
and failure recovery. Bundle and wheel tests verify all four public packages, portable and host plugin
manifests, runtime bindings, and exclusion of private skills. These checks do not execute an
assistant or establish the semantic quality of instructions. Review behavioral changes against
realistic requests and the skill's intended use.

The `skills` component owns the standalone consumer and tracing packages and shared installer.
The `modeling-skills` component also checks the complete release bundle and runtime binding;
it depends on `skills`. Follow the [delivery checkpoints](../DEVELOPMENT.md#validation-checkpoints)
before publishing.
