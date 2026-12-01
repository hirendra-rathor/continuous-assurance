# Develop And Verify Modeling Skills

Use one Git worktree and one Python environment per concurrent task. The runtime,
modeler resources, skill instructions, and writable model must belong to that
task's selected context. A shared uv download cache is safe; a shared virtual
environment or writable model is not the development boundary.

## Work In Source

Prepare each worktree through the [development guide](../DEVELOPMENT.md).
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

`make runtime-install-local` builds the checkout. With the default settings,
both Make installation targets replace the package in your personal runtime
at `~/.virtualenvs/continuous-assurance` and refresh the complete personal Codex integration, including four skills and MCP registration.
Once the [public source has been published](install-skills.md), the Git update
procedure restores its build, including at the same package version, and refreshes remembered assistant integrations. Before publication, restore a retained wheel with
`make runtime-install WHEEL=/absolute/package.whl` or rebuild the intended local
checkout with `make runtime-install-local`. These local paths do not require the
public Git or installer URLs to exist. The bootstrap rejects wheels with an
unsupported runtime-helper layout before changing the environment or skills;
restore such an artifact using its matching checkout.
To test an unpublished skill independently, select both a dedicated runtime
and a host profile.

```sh
export CA_RUNTIME=/absolute/test-profile/runtime
export CODEX_HOME=/absolute/test-profile/codex
export CODEX_SKILLS_INSTALL_ROOT="$CODEX_HOME/skills"
make runtime-install-local
```

For Claude Code, set `CLAUDE_CONFIG_DIR=/absolute/test-profile/claude`, export it,
and set `CA_ASSISTANT=claude` for the same Make target. `CA_PROFILE_ROOT` can select
a complete alternate profile explicitly; its skills live in that directory’s
`skills` subdirectory. Launch the chosen host from the modeled repository with that profile
variable set. Verify that the loaded skill path belongs to the test profile and
that its `runtime.json` names the test interpreter. After editing a skill or
its runtime resources, reinstall and start a fresh session.

Use `CA_PYTHON_VERSION` to select Python for a new runtime
and `WHEEL_DIR` to select the build output (default `dist/`). To test a specific
build, use `make build-wheel` and `make runtime-install WHEEL=/absolute/package.whl`.
The latter reinstalls the supplied build even when its version matches the
installed release. Keep the selected runtime and skills idle during replacement.
The helper checks wheel compatibility and requires a runtime separate from the
worktree's editable installation.

If an update fails after installation starts, the runtime may already contain
the new build. Correct the reported cause and rerun the target with the same
wheel and settings. If only assistant setup failed, run the updated runtime’s
`ca setup --assistant codex` or `ca setup --assistant claude` with the same profile.
Setup restores the previous skills and registration together when publication
fails; a detected concurrent settings edit is preserved and reported for recovery.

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
They are outside pytest discovery and all Make/CI validation targets. GitHub
jobs must not install or launch either host or require model credentials.
The credential-free package and installer checks remain in CI.

When host discovery or invocation needs verification:

1. Create a fresh temporary directory for each host process or parallel worker,
   with its own standalone Git repository, skill destination, and writable model
   fixture. Do not use a linked worktree for this fixture, because a host may
   inherit configuration from its main checkout.
2. Build the wheel and install it into a temporary virtual environment for a
   release check. Use that interpreter to install the skill or export the plugin
   into the fixture.
3. Give only the child process a temporary home and configuration directories.
   For Codex, isolate `CODEX_HOME`, `CODEX_SQLITE_HOME`, and the home used for
   `.agents/skills` discovery. For Claude, isolate `CLAUDE_CONFIG_DIR` and its
   home; use session-local `--plugin-dir` when checking a plugin. Also isolate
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
