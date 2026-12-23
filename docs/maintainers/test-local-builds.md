# Test a local build

Choose the environment that exercises the change. Use a separate worktree,
Python environment and writable system model for each concurrent task. A
shared uv download cache is safe. Two linked source worktrees normally
select the same model, so use standalone fixtures for independent writes.

| What changed | Where to test |
| --- | --- |
| Python code, workflows or guidance | [Editable checkout](#work-in-source) |
| Packaged resources, launchers or plugin bindings | [Isolated wheel installation](#test-a-build-from-this-worktree) |
| Native discovery or skill invocation | [Disposable host profiles](#check-native-discovery) |
| A deployment candidate needs end-to-end modeling evidence | [System modeling qualification](qualify-system-modeling.md) |
| A published Python release needs verification | [Release qualification](../../tools/release_qualification/operations.md) |

## Work in source

Prepare each worktree through the [development guide](../../DEVELOPMENT.md).
Select the worktree explicitly when several checkouts are active.

```sh
CA_WORKTREE=/absolute/task-worktree
UV_PROJECT_ENVIRONMENT="$CA_WORKTREE/.venv" uv sync --project "$CA_WORKTREE" --locked --all-groups
"$CA_WORKTREE/.venv/bin/python" -m continuous_assurance resources
```

Confirm that `resources` prints the selected worktree. Python, workflows and
guidance use the checkout directly. Repeat `uv sync` after dependency or
packaging metadata changes. Start a fresh process to reload imported modules
or a host skill catalog.

## Test a build from this worktree

Both Make installation targets default to replacing the package in
`~/.virtualenvs/continuous-assurance` and installing Continuous Assurance MCP
through Codex. Choose a dedicated runtime and profile to test an unreleased build
without disturbing the usual installation.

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
   Under the reported `Skills` directory, check that `design-graph/runtime.json`
   names the test interpreter. Launch the assistant from the modeled repository
   with the same profile variables. After changing a skill or its runtime
   resources, reinstall and start a fresh session.

### Restore or repair the test runtime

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

## Check native discovery

Claude project configuration can be shared across worktrees. Claude Desktop
can also load skills from the main checkout. Use the CLI from the intended
worktree or explicitly load an export. See
[Claude worktree sharing](https://code.claude.com/docs/en/worktrees#what-worktrees-share-with-the-main-checkout).

Native checks are optional local acceptance procedures. Offline installer
tests substitute plugin-manager commands. The Windows platform-wheel workflow
checks pinned native assistants in disposable profiles.

1. **Separate the fixtures.** Create a fresh temporary directory for each host process or parallel worker,
   with its own standalone Git repository, assistant profile, and writable model
   fixture. Do not use a linked worktree for this fixture, because a host may
   inherit configuration from its main checkout.
2. **Isolate the child process.** Give only the child process a temporary home and configuration directories.
   For Codex, isolate `CODEX_HOME`, `CODEX_SQLITE_HOME`, and the home used for
   `.agents/skills` discovery. For Claude, isolate `CLAUDE_CONFIG_DIR` and its
   home. Use session-local `--plugin-dir` only when checking a portable export. Also isolate
   XDG state/cache directories and remove inherited paths that redirect state.
   Do not mutate the parent shell's home, copy a personal profile, or install
   skills into the developer's normal directories.
3. **Install the candidate.** Build the wheel and install it into a temporary
   virtual environment. From the isolated child, run its `ca setup --assistant codex`
   or `ca setup --assistant claude`. Test portable exports in another profile.
4. **Verify discovery.** Check discovery and the selected runtime path before any modeling operation.
   Codex's app-server `skills/list` can report the loaded skill paths without a
   model call. Claude’s `plugin validate` checks the exported manifest. A native
   inventory command such as
   `claude --bare --plugin-dir /absolute/plugin plugin details continuous-assurance-mcp`
   checks discovery without model credentials. These checks do not establish
   semantic modeling quality.
5. **Bound live work.** Invoke a language model only when explicitly performing that local
   check with deliberately provisioned credentials. Bind one small prepared
   fixture and operation, a timeout, and an output budget. Do not rely on
   credentials inherited from a personal session or make this step a CI test.
6. **Retain the evidence.** Close the child processes before removing their temporary directories.
   Retain only the bounded evidence needed to diagnose a failure. Assert that
   the discovered skill and runtime paths belong to that fixture or selected
   worktree.

Limit external backend access to the test resources. A temporary home cannot
isolate a shared backend.

## Check distribution changes

Run the required [validation checkpoints](../../DEVELOPMENT.md#validation-checkpoints).
Packaging tests unpack a wheel outside the checkout, check Compact resources,
and exercise preparation and phase guidance. Skill distribution tests cover
runtime binding, release mismatches and replacement recovery while preserving
neighboring files. Keep model semantics, preparation, validation and record
checks in the owning components. Native UI behavior, uv internals and directory
layout alone do not require new development setup tests.
