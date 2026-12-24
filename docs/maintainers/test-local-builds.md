# Test a local build

## Contents

1. **[Choose a test environment](#1-choose-a-test-environment)**
2. **[Test edits in the source checkout](#2-test-edits-in-the-source-checkout)**
3. **[Test an installed wheel](#3-test-an-installed-wheel)**
4. **[Check which skills the assistant loads](#4-check-which-skills-the-assistant-loads)**
5. **[Check distribution changes](#5-check-distribution-changes)**
6. **[Restore or repair the test runtime](#6-restore-or-repair-the-test-runtime)**

## 1. Choose a test environment

A source checkout exposes edits immediately. An installed wheel shows
whether the distribution includes the resources and launchers needed
outside that checkout. Testing native skill discovery also requires an
isolated assistant profile.

Each concurrent task needs its own worktree, Python environment and writable
system model. A shared uv download cache is safe. Linked worktrees normally
share the same model, so use independent fixture repositories for concurrent
writes.

| What you need to check | Where to test |
| --- | --- |
| Python code, workflows or guidance | [Editable checkout](#work-in-source) |
| A specific build’s launchers or plugin bindings | [Isolated wheel installation](#test-a-build-from-this-worktree) |
| Native discovery or skill invocation | [Disposable host profiles](#check-native-discovery) |
| Packaged resources and recovery during replacement | [Distribution checks](#check-distribution-changes) |
| End-to-end modeling with a deployment candidate | [System modeling qualification](qualify-system-modeling.md) |
| A published Python release | [Release qualification](../../tools/release_qualification/operations.md) |

<a name="work-in-source"></a>

## 2. Test edits in the source checkout

Follow the [development guide](../../DEVELOPMENT.md) to prepare the
worktree. When several checkouts are active, specifying both the project
and environment prevents uv from selecting another checkout.

```sh
CA_WORKTREE=/absolute/task-worktree
UV_PROJECT_ENVIRONMENT="$CA_WORKTREE/.venv" uv sync --project "$CA_WORKTREE" --locked --all-groups
"$CA_WORKTREE/.venv/bin/python" -m continuous_assurance resources
```

The `resources` command should print the selected worktree. Python modules,
workflows and guidance then come directly from that checkout. A fresh
process reloads imported modules or the host’s skill catalog. Changes to
dependencies or packaging metadata also require another `uv sync`.

<a name="test-a-build-from-this-worktree"></a>

## 3. Test an installed wheel

By default, `make runtime-install-local` and `make runtime-install` replace
the package in `~/.virtualenvs/continuous-assurance` and register Continuous
Assurance MCP with Codex. A dedicated runtime and profile keep an unreleased
build separate from the usual installation.

1. **Choose the test environment.** In a separate shell, substitute absolute
   paths reserved for this test. Keep the runtime separate from the worktree's
   editable environment. For Codex, set the following variables.

   ```sh
   export CA_RUNTIME=/absolute/test-profile/runtime
   export CODEX_HOME=/absolute/test-profile/codex
   export CA_ASSISTANT=codex
   export CA_PROFILE_ROOT="$CODEX_HOME"
   ```

   For Claude Code, set the runtime and profile in the same shell.

   ```sh
   export CA_RUNTIME=/absolute/test-profile/runtime
   export CLAUDE_CONFIG_DIR=/absolute/test-profile/claude
   export CA_ASSISTANT=claude
   export CA_PROFILE_ROOT="$CLAUDE_CONFIG_DIR"
   ```

2. **Install the candidate.** Stop any processes using the test runtime or
   its skills. To build and install the current checkout, run
   `make runtime-install-local`. To test a specific wheel, run
   `make runtime-install WHEEL=/absolute/package.whl`. This reinstalls
   the supplied build even at the same version.

   If a separate build is needed, `make build-wheel` writes to `dist/` by
   default. Set `WHEEL_DIR` for a different output directory or
   `CA_PYTHON_VERSION` to choose Python for a new runtime.
3. **Verify the binding.** Run
   `"$CA_RUNTIME/bin/ca" modeler doctor --assistant "$CA_ASSISTANT" --verbose`.
   In the reported `Skills` directory, the interpreter in
   `design-graph/runtime.json` should match the test runtime. Launch the
   assistant from the modeled repository with the same profile variables.
   After changing a skill or its runtime resources, reinstall and start a
   fresh session.

<a name="check-native-discovery"></a>

## 4. Check which skills the assistant loads

Native discovery checks establish which copy of a skill an assistant loads.
Run these optional checks when discovery or skill invocation changes.
Offline installer tests use simulated assistant commands. The Windows
wheel workflow tests pinned assistant versions in disposable profiles.

[Claude project configuration](https://code.claude.com/docs/en/worktrees#what-worktrees-share-with-the-main-checkout)
can be shared across worktrees. Claude Desktop can also load skills from
the main checkout. Use the CLI from the intended worktree or explicitly
load an export. Restrict external services to test resources because a
temporary home cannot isolate a shared service.

1. **Separate the fixtures.** Give each host process or parallel worker
   a temporary directory with an independent Git repository, assistant
   profile and writable model. A linked worktree can inherit configuration
   from its main checkout.
2. **Isolate the child process.** Give the child its own home, configuration
   directories and XDG state and cache directories. Remove inherited paths
   that redirect state. Preserve the parent shell’s home and keep personal
   profiles and normal skill directories outside the test.

   - **Codex** needs isolated `CODEX_HOME`, `CODEX_SQLITE_HOME` and home
     directories for `.agents/skills` discovery.
   - **Claude Code** needs an isolated `CLAUDE_CONFIG_DIR` and home.
     Reserve the session-local `--plugin-dir` option for a portable export.

3. **Install the candidate.** Install the wheel in a temporary virtual
   environment. From the isolated child, run its `ca setup --assistant codex`
   or `ca setup --assistant claude`. Test portable exports in a separate profile.
4. **Verify discovery before modeling.** Confirm that the skill and runtime
   paths belong to the fixture or selected worktree. Codex’s app-server
   `skills/list` reports loaded paths without a model call. In Claude Code,
   `plugin validate` checks the exported manifest and
   `claude --bare --plugin-dir /absolute/plugin plugin details continuous-assurance-mcp`
   checks discovery without credentials.
5. **Limit live checks.** Discovery alone cannot establish the quality of a
   system model. For an explicitly authorized local check with a language
   model, use credentials provisioned for the test, one small prepared
   fixture, one operation, a timeout and an output budget. Exclude personal
   session credentials and keep live checks outside CI.
6. **Retain the evidence.** Keep only the evidence needed to diagnose a
   failure. Close the child processes before removing their temporary
   directories.

<a name="check-distribution-changes"></a>

## 5. Check distribution changes

The [validation checkpoints](../../DEVELOPMENT.md#validation-checkpoints)
exercise two aspects of distribution.

- **Packaging tests** unpack a wheel outside the checkout, verify the
  resources for the compact modeler and exercise preparation and guidance
  for each stage.
- **Skill distribution tests** check runtime bindings, release mismatches
  and recovery during replacement. They also verify that neighboring
  files remain intact.

Keep checks for model semantics, preparation, validation and records with
the components that implement them. Changes limited to native UI behavior,
uv internals or directory layout do not require new development setup tests.

<a name="restore-or-repair-the-test-runtime"></a>

## 6. Restore or repair the test runtime

Both Make targets install a local wheel. `ca upgrade` refuses that installation
even with `--dev`. Keep the runtime idle and choose the build to restore.

1. **Local build.** Reinstall the wheel or rebuild the intended checkout.
   The bootstrap checks compatibility before changing the runtime or skills.
   Use the matching checkout for an unsupported runtime-helper layout.
2. **GitHub main.** Keep the same `CA_RUNTIME` and profile variables.
   Run the [installer with `--dev`](../user/install-toolkit-on-macos-and-linux.md#install-from-github)
   without copying the example runtime path. After it succeeds, run
   `"$CA_RUNTIME/bin/ca" setup --refresh` and repeat the binding check.

If an update fails after installation starts, the runtime may already contain
the new build. Correct the reported cause and rerun the target with the same
wheel and settings. If only assistant setup failed, run the updated runtime’s
`ca setup --assistant codex` or `ca setup --assistant claude` with the same profile.
