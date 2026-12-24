# Develop the Continuous Assurance plugins

The standalone Continuous Assurance plugin and Continuous Assurance MCP
both include **Design Proposal** and **Explore Design**. Changes to the way these
skills interpret repository files apply to both plugins, so their shared
instructions and examples must stay in sync.

Only the MCP plugin can consult a registered system model. It also includes
**Design Graph** and **Trace Modeling**. Changes specific to those skills or to
graph access belong in the MCP plugin.

| Plugin | Source | How to test |
| --- | --- | --- |
| Standalone **Continuous Assurance** | `plugins/continuous-assurance/skills/` | [Build the ZIP and test its marketplace](test-and-release-standalone-plugin.md) |
| **Continuous Assurance MCP** | `plugins/continuous-assurance-mcp/skills/` | [Install a local wheel](test-local-builds.md#test-a-build-from-this-worktree) and check the [four skills](../user/install-toolkit.md#continuous-assurance-mcp-skills) |

## Check shared changes

- **Diagrams and examples.** The skills share the diagram and language
  guides and the line-counter example across distributions. Each skill’s
  `references/diagram-examples.md` embeds two SVGs from its `assets/`
  directory. When a diagram changes, update both copies of the SVG
  and the corresponding guide.
- **Design decisions.** Explore Design follows the sequence in Design
  Proposal’s `proposal-decisions-and-checks.md` by default. A change to
  that sequence affects both skills. Update both copies of the file and
  check the six-perspective overview and collaboration diagrams.
- **Source evidence.** Within each plugin, both skills use the same evidence
  guide. The standalone version must support investigations that use only
  code, tests and documentation. Preserve the procedure for consulting a
  registered Design Graph in the MCP version.

Test the standalone plugin in [disposable profiles](test-and-release-standalone-plugin.md#prepare-disposable-profiles)
to confirm that it works without the toolkit. Check both
[individual skill installation](../../README.md#install-and-update-the-skills)
and the [marketplace catalog](../../.claude-plugin/marketplace.json).

## Check the MCP plugin

The MCP plugin depends on a matching runtime. Verify which installation
the assistant loads before assessing its response.

1. **Isolate the candidate.** Use a dedicated runtime and assistant profile.
   Load a [portable export](../user/install-toolkit.md#portable-plugin) in a
   separate profile so the two installations cannot mask each other.
2. **Verify graph access.** Start a fresh session and check the four
   namespaced skills, runtime path and stdio connection. Compare the
   assistant’s citations with the claims in a registered system model.
3. **Check modeling behavior.** The Design Graph skill coordinates authoring
   through the CLI. Trace Modeling explains the run from the resulting
   records. For live runs, follow [system modeling qualification](qualify-system-modeling.md).

## Validate the package and instructions

Package validation checks skill and UI metadata, permitted files, local
Markdown links and heading anchors. Both Codex and Claude Code read
`SKILL.md`. Each of the four MCP skills also requires `agents/openai.yaml`
for the Codex interface. The validator stops at the first unusable
prerequisite or defect.

| Scope | Command in the prepared checkout |
| --- | --- |
| One MCP skill | `.venv/bin/python -m tools.skill_packages validate design-proposal` |
| The standalone copy | Add `--source-root plugins/continuous-assurance/skills` to the same command. |
| Standalone plugin and shared tooling | `make validate-skills` |
| MCP bundle and native installer | `uv run --locked python -m tools.testing --stage component --component modeling-skills` |

The `skills` component covers the standalone consumer, tracing packages and
shared installer. The `modeling-skills` component depends on those checks and
adds the full bundle and runtime binding.

- **Installation and packaging.** In disposable profiles, check origin
  conflicts, interrupted installation, cache updates, disablement and
  removal. Verify the native and portable manifests, the four MCP skills
  and their runtime bindings. Private skills must be absent from both
  the bundle and the wheel.
- **Instruction quality.** Package checks do not run an assistant. Assess
  the changed instructions against realistic requests for each affected
  skill before completing the [delivery checkpoints](../../DEVELOPMENT.md#validation-checkpoints).
