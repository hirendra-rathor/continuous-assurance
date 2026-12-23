# Develop And Verify Modeling Skills

Use one Git worktree and one Python environment per concurrent task. The runtime,
modeler resources, skill instructions, and writable model must belong to that
task's selected context. A shared uv download cache is safe; a shared virtual
environment or writable model is not the development boundary.

## Work In Source

Prepare each worktree through the [development guide](../../DEVELOPMENT.md).
To make the environment selection explicit:

```sh
CA_WORKTREE=/absolute/task-worktree
UV_PROJECT_ENVIRONMENT="$CA_WORKTREE/.venv" uv sync --project "$CA_WORKTREE" --locked --all-groups
"$CA_WORKTREE/.venv/bin/python" -m continuous_assurance resources
```

The returned directory must be that worktree. The editable installation refers
to its canonical resource files. Changes to Python, workflows, and guidance are
available without rebuilding or installing a wheel. Repeat `uv sync` when
dependencies or packaging metadata change; start a fresh process when imported
Python modules or the host's skill catalog need reloading.

## Test A Build From This Worktree

Both Make installation targets default to replacing the package in
`~/.virtualenvs/continuous-assurance` and installing Continuous Assurance MCP
through Codex. Use a dedicated runtime and profile to test an unreleased build
without disturbing your usual installation.

1. **Choose the test environment.** In a separate shell, substitute absolute
   paths reserved for this test. Keep the runtime separate from the worktree's
   editable environment. For Codex, set the following variables.

   ```sh
   export CA_RUNTIME=/absolute/test-profile/runtime
   export CODEX_HOME=/absolute/test-profile/codex
   export CA_ASSISTANT=codex
   export CA_PROFILE_ROOT="$CODEX_HOME"
   ```

   For Claude Code, keep `CA_RUNTIME` and use these profile settings instead.

   ```sh
   export CLAUDE_CONFIG_DIR=/absolute/test-profile/claude
   export CA_ASSISTANT=claude
   export CA_PROFILE_ROOT="$CLAUDE_CONFIG_DIR"
   ```

2. **Install the candidate.** Keep that runtime and its skills idle during
   replacement. Run `make runtime-install-local` to build and install this
   checkout. To install a specific wheel, use `make build-wheel` if needed
   and `make runtime-install WHEEL=/absolute/package.whl`. This reinstalls the
   supplied build even at the same version. Use `CA_PYTHON_VERSION` to choose
   Python for a new runtime and `WHEEL_DIR` for build output (default `dist/`).
3. **Verify the binding.** Run
   `"$CA_RUNTIME/bin/ca" modeler doctor --assistant "$CA_ASSISTANT" --verbose`.
   In the reported plugin directory, check that `skills/design-graph/runtime.json`
   names the test interpreter. Launch the assistant from the modeled repository
   with the same profile variables. After changing a skill or its runtime
   resources, reinstall and start a fresh session.

Both Make targets install a local wheel. `ca upgrade` refuses that installation
even with `--dev`. Keep the runtime idle and choose the build to restore.

1. **Local build.** Reinstall the wheel or rebuild the intended checkout.
   The bootstrap checks compatibility before changing the runtime or skills.
   Use the matching checkout for an unsupported runtime-helper layout.
2. **GitHub main.** Keep the same `CA_RUNTIME` and profile variables.
   Run the [installer with `--dev`](../user/install-toolkit.md#install-from-github)
   without copying the example runtime path. After it succeeds, run
   `"$CA_RUNTIME/bin/ca" setup --refresh` and repeat the binding check.

If an update fails after installation starts, the runtime may already contain
the new build. Correct the reported cause and rerun the target with the same
wheel and settings. If only assistant setup failed, run the updated runtime’s
`ca setup --assistant codex` or `ca setup --assistant claude` with the same profile.
Setup reads the assistant’s current installation state before retrying an interrupted command.

Keep each task's model storage independent as well. Linking both worktrees to
the same writable corpus model would defeat isolation even with separate Python
environments. A dedicated corpus worktree and selected model directory provide
that separation through ordinary Git and workspace preparation.

Host behavior still matters. Claude documents shared project configuration
between worktrees, and Claude Desktop can read skills from the main checkout.
Use the CLI from the intended worktree, or explicitly load a plugin directory
with the selected runtime. Do not assume a Desktop worktree is an independent
skill profile. See [Claude worktree sharing](https://code.claude.com/docs/en/worktrees#what-worktrees-share-with-the-main-checkout).

## Keep Automated Checks At The Owned Boundary

Run the repository's required validation checkpoints. The packaging suite
builds a wheel, unpacks its install layout away from the checkout, verifies the
compact-only resource supply, and exercises preparation and phase guidance.
Skill distribution tests install into temporary project directories, check
the installed runtime binding, release mismatch behavior, and replacement
recovery, while preserving neighboring files.
Neither suite changes the user's installed skills.

Keep existing component tests responsible for model semantics, preparation
preservation, validation, and record behavior. Do not add tests of native UI
behavior, uv's editable-install mechanism, or source-directory arrangement
solely to confirm development setup. Build and inspect a wheel when changing
its distribution boundary; ordinary Python and workflow development does not
require wheel installation first.

## Perform Host Checks Locally

Codex and Claude integration checks are optional local acceptance procedures.
The manual checks below run outside pytest. Offline installer tests substitute the two plugin-manager commands. The Windows
platform-wheel workflow also checks pinned native assistants in disposable profiles.

When host discovery or invocation needs verification:

1. Create a fresh temporary directory for each host process or parallel worker,
   with its own standalone Git repository, assistant profile, and writable model
   fixture. Do not use a linked worktree for this fixture, because a host may
   inherit configuration from its main checkout.
2. Build the wheel and install it into a temporary virtual environment for a
   release check. Run its `ca setup --assistant codex` or `claude` after selecting the disposable
   profile below. For a separate portable test, load an export in another profile.
3. Give only the child process a temporary home and configuration directories.
   For Codex, isolate `CODEX_HOME`, `CODEX_SQLITE_HOME`, and the home used for
   `.agents/skills` discovery. For Claude, isolate `CLAUDE_CONFIG_DIR` and its
   home. Use session-local `--plugin-dir` only when checking a portable export. Also isolate
   XDG state/cache directories and remove inherited paths that redirect state.
   Do not mutate the parent shell's home, copy a personal profile, or install
   skills into the developer's normal directories.
4. Check discovery and the selected runtime path before any modeling operation.
   Codex's app-server `skills/list` can report the loaded skill paths without a
   model call. Claude's `plugin validate` checks the exported manifest; a native
   inventory command such as
   `claude --bare --plugin-dir /absolute/plugin plugin details continuous-assurance-mcp`
   checks discovery without model credentials. These checks do not establish
   semantic modeling quality.
5. Launch a model-backed invocation only when explicitly performing that local
   check with deliberately provisioned credentials. Bind one small prepared
   fixture and operation, a timeout, and an output budget. Do not rely on
   credentials inherited from a personal session or make this step a CI test.
6. Close the child processes before removing their temporary directories.
   Retain only the bounded evidence needed to diagnose a failure. Assert that
   the discovered skill and runtime paths belong to that fixture or selected
   worktree, rather than accepting success from an unrelated installed copy.

Temporary directories isolate files; explicit child configuration isolates host
state. Neither isolates an external corpus or backend automatically. Give every
live invocation its own writable inputs and limit any backend access to the
deliberately provisioned test resources.
