# Develop the Continuous Assurance plugins

## Contents

1. **[Identify the affected plugins](#1-identify-the-affected-plugins)**
2. **[Update shared instructions and examples](#2-update-shared-instructions-and-examples)**
3. **[Validate the packages](#3-validate-the-packages)**
4. **[Test each affected installation](#4-test-each-affected-installation)**
   - [4.1. Test the standalone plugin](#41-test-the-standalone-plugin)
   - [4.2. Test the toolkit plugin](#42-test-the-toolkit-plugin)
   - [4.3. Export and test a portable plugin](#43-export-and-test-a-portable-plugin)
5. **[Check how the assistant follows the instructions](#5-check-how-the-assistant-follows-the-instructions)**

## 1. Identify the affected plugins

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
| **Continuous Assurance MCP** | `plugins/continuous-assurance-mcp/skills/` | [Install a local wheel](test-local-builds.md#test-a-build-from-this-worktree) and [check all four skills](#check-the-mcp-plugin) |

<a name="check-shared-changes"></a>

## 2. Update shared instructions and examples

If you changed **Design Proposal** or **Explore Design**, check both
copies of the skill. For changes limited to **Design Graph** or **Trace
Modeling**, go directly to [package validation](#validate-the-package-and-instructions).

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

<a name="validate-the-package-and-instructions"></a>

## 3. Validate the packages

Package validation checks skill and UI metadata, permitted files, local
Markdown links and heading anchors. Both Codex and Claude Code read
`SKILL.md`. Each of the four MCP skills also requires `agents/openai.yaml`
for the Codex interface. The validator stops at the first unusable
prerequisite or defect.

| Scope | Command in the prepared checkout |
| --- | --- |
| One MCP skill | `.venv/bin/python -m tools.skill_packages validate design-proposal` |
| The standalone copy | `.venv/bin/python -m tools.skill_packages validate design-proposal --source-root plugins/continuous-assurance/skills` |
| Standalone plugin and shared tooling | `make validate-skills` |
| MCP bundle and native installer | `uv run --locked python -m tools.testing --stage component --component modeling-skills` |

The `skills` component covers the standalone consumer, tracing packages and
shared installer. The `modeling-skills` component depends on those checks and
adds the full bundle and runtime binding.

## 4. Test each affected installation

Use fresh profiles for each installation. Check origin conflicts,
interrupted installation, cache updates, disablement and removal. Verify
the expected manifests and runtime bindings. Keep private skills out of
both the bundle and the wheel.

### 4.1. Test the standalone plugin

Test the standalone plugin in [disposable profiles](test-and-release-standalone-plugin.md#prepare-disposable-profiles)
to confirm that it works without the toolkit. Check both
[individual skill installation](../../README.md#install-and-update-the-skills)
and the [marketplace catalog](../../.claude-plugin/marketplace.json).

<a name="check-the-mcp-plugin"></a>

### 4.2. Test the toolkit plugin

The MCP plugin depends on a matching runtime. Verify which installation
the assistant loads before assessing its response.

1. **Isolate the candidate.** Use a dedicated runtime and assistant profile.
   If you also test a [portable export](#export-and-test-a-portable-plugin),
   use a separate profile for it.
2. **Verify graph access.** Start a fresh session and check the four
   namespaced skills, runtime path and stdio connection. Compare the
   assistant’s citations with the claims in a registered system model.
3. **Check modeling behavior.** The Design Graph skill coordinates authoring
   through the CLI. Trace Modeling explains the run from the resulting
   records. For live runs, follow [system modeling qualification](qualify-system-modeling.md).

<a name="export-and-test-a-portable-plugin"></a>

### 4.3. Export and test a portable plugin

Use a portable export to test the four skills and MCP launcher without
registering the plugin through `ca setup`. The export contains no Python
runtime or project paths. Put the matching release of `ca` on the
assistant’s `PATH`. After upgrading the toolkit, create a new export
because profile refreshes leave exported directories unchanged.

1. **Create the export.** In the activated toolkit environment, specify a
   new directory by its absolute path. If you received an export, skip
   this command and use the supplied directory in the next step.

   ```sh
   ca skills export-plugin --output /absolute/path/to/continuous-assurance-mcp
   ```

2. **Check the export.** Run Doctor against that directory. Look for
   `Configuration checks passed` before testing discovery.

   ```sh
   ca modeler doctor --plugin-root /absolute/path/to/continuous-assurance-mcp
   ```

3. **Check discovery.** Load the export in an [isolated assistant profile](test-local-builds.md#check-native-discovery)
   without a managed installation or the standalone plugin. In a fresh
   session, look for `$continuous-assurance-mcp:design-graph` in Codex or
   `/continuous-assurance-mcp:design-graph` in Claude Code. For a modeling
   run, supply the absolute path to the matching Python interpreter.

## 5. Check how the assistant follows the instructions

Package checks verify files and metadata. To assess the instructions,
try realistic requests for each affected skill and check what the assistant
actually does. For live modeling runs, follow the [qualification procedure](qualify-system-modeling.md).
Finish with the [delivery checkpoints](../../DEVELOPMENT.md#validation-checkpoints).
