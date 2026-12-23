# Install the Continuous Assurance toolkit

Choose an installation based on the task.

- **Browse a system model.** Install the Python toolkit on [macOS or Linux](#install-on-macos-or-linux)
  or [Windows 11 x64](https://github.com/hirendra-rathor/continuous-assurance/blob/main/docs/user/install-toolkit-on-windows.md).
  Design Explorer works without an assistant.
- **Build or update a Design Graph.** Install the toolkit, then
  [connect Codex or Claude Code](#continuous-assurance-mcp-skills).
  The package includes the Continuous Assurance MCP plugin.
- **Use Design Proposal and Explore Design on their own.** [Install the standalone skills or plugin](https://github.com/hirendra-rathor/continuous-assurance#install-and-update-the-skills).
  These work without the toolkit. Keep the standalone plugin and the MCP plugin
  in separate assistant profiles, even if one is disabled.

For a supplied wheel, an exported plugin or a development build, see
[other installation sources](#other-installation-sources).

## Install on macOS or Linux

Use Python 3.11 or later with `venv` and `ensurepip`. Debian and Ubuntu may
require `python3-venv`. Intel and Apple silicon Macs require macOS 15 or later.
Use a dedicated environment outside the project. The wheel includes OPA for validation.

### Install from PyPI

1. **Choose a release.** Check [published versions](https://pypi.org/project/continuous-assurance/#history).
   This example selects the `0.3.0rc3` prerelease. To inspect the installer first,
   replace the pipe and the rest of the command with `-o install.sh`, read the
   file and run `sh install.sh --version 0.3.0rc3`.

   ```sh
   curl -fsSL https://raw.githubusercontent.com/hirendra-rathor/continuous-assurance/main/install.sh | sh -s -- --version 0.3.0rc3
   ```

   Use `| sh` alone when a compatible stable release is available. The default
   installer requires wheels for the toolkit and its dependencies on production
   PyPI. It ignores pip configuration files and `PIP_*` variables, including
   proxy, certificate and index settings. For custom settings, use
   [manual installation](#manual-installation).

2. **Activate the environment.** Run the activation command printed by the
   installer in each terminal that needs `ca`. The default is shown below.
   Set `CA_RUNTIME` or `CA_PYTHON` before installation to choose another
   destination or interpreter.

   ```sh
   . "${CA_RUNTIME:-$HOME/.virtualenvs/continuous-assurance}/bin/activate"
   ca version
   ```

3. **Check the release.** Compare the package version with the chosen release.
   `ca version` also lists the modeler revision, layout, Semantic Area releases
   and recorded installation source. A package installed by name can report
   `Package (source not recorded)` because pip does not record the index.
   Use `ca --version` for just the release number.

### Open an existing system model

From the source worktree, [associate a shared model](https://github.com/hirendra-rathor/continuous-assurance/blob/main/docs/user/manage-system-model-workspaces.md)
if necessary. Run `ca browse` to open Design Explorer and check **Graph details**
for the source revision. Press Ctrl+C in the terminal to stop the server.
See [Design Explorer operations](https://github.com/hirendra-rathor/continuous-assurance/blob/main/apps/design-explorer/operations.md)
for diagrams and reload failures.

## Continuous Assurance MCP skills

Connect an assistant only when it needs access to the toolkit. **Any assistant
connected to the Continuous Assurance MCP server can read the system models
registered in the profile**, including from another project.

| Skill | When to use it |
| --- | --- |
| `design-graph` | Build, reconcile, maintain or independently review a system model. |
| `explore-design` | Investigate behavior and change impact using the graph and source evidence. |
| `design-proposal` | Prepare or revise a proposed change against the design, implementation and tests. |
| `trace-modeling` | Explain a modeling run in an HTML walkthrough using its execution records. |

1. **Choose the profile.** Put the assistant CLI on `PATH`. For a separate
   profile, export `CODEX_HOME` or `CLAUDE_CONFIG_DIR` with a dedicated absolute
   path before setup, Doctor and every assistant session. Setup also accepts
   `--profile-root PATH` or `--default-profile` for the ordinary user profile.
2. **Resolve conflicts.** If **Continuous Assurance** is installed, even disabled,
   use another profile or uninstall that plugin first. Its GitHub marketplace
   can remain registered. Resolve a local marketplace with the same ID and a
   different source. Managed devices may need administrator approval for the
   local marketplace and Python launcher.
3. **Install and check the plugin.** Run the matching pair of commands from the
   activated environment. Both assistants can use the same runtime.

| Assistant | Setup | Check |
| --- | --- | --- |
| Codex | `ca setup --assistant codex` | `ca modeler doctor --assistant codex` |
| Claude Code | `ca setup --assistant claude` | `ca modeler doctor --assistant claude` |

### Verify the installation

- **Check the registration.** Look for **Continuous Assurance MCP**
  (`continuous-assurance-mcp@continuous-assurance-toolkit`) in the plugin manager.
  It controls enablement and removal. The registered launcher uses the runtime’s
  absolute Python path, so assistant sessions need no shell activation.
- **Read Doctor’s results.** Check the wheel, modeler, Git, enabled plugin,
  skill bindings and MCP declaration. Git needs `--no-lazy-fetch` support or a
  backport of the environment guard. Use `--verbose` for paths or `--format json`
   for structured results. Setup also accepts `--format json` to suppress
   progress messages in scripts.
- **Test a live connection.** Start a fresh session in the source worktree.
  With a registered model, ask the assistant to use the Continuous Assurance MCP
  server to identify the registered model, report its source commit when
  available and cite the evidence for a graph claim. Explore Design
  and Design Proposal can also answer from source alone, so a general answer
  cannot confirm a connection. No project instruction file is required.

For a new repository, [build a Design Graph](https://github.com/hirendra-rathor/continuous-assurance/blob/main/docs/user/build-and-maintain-a-design-graph.md).
For connection problems, [inspect the stdio session](https://github.com/hirendra-rathor/continuous-assurance/blob/main/apps/corpus-mcp/stdio-operations.md).

## Update an installation

Run `ca version` to check the installation source. A Git installation can
report a repository and commit. A wheel or archive reports its location.
`pip install .` reports a local directory even inside a Git checkout.
Editable installations are labeled. The command omits URL credentials,
queries and fragments. Unreadable metadata leaves the source unknown.

Finish modeling and close assistant sessions, servers and other commands using
the environment. Activate it and run `ca upgrade --check`. The preview reports
package and dependency changes without changing packages or profiles. Use
pip 23 or later for reports. If pip is missing, run
`python -m ensurepip --default-pip` before previewing.

| Installation or goal | Command |
| --- | --- |
| Follow the installed source, including a recognized Git installation on `main` | `ca upgrade` |
| Select a published version, downgrade or switch from Git to a release | `ca upgrade --version VERSION` |
| Switch to the current GitHub `main` revision | `ca upgrade --dev` |
| Replace a local wheel | Repeat [manual installation](#manual-installation), then run `ca setup --refresh`. |

- **Preview the selected source.** Add `--check` to any upgrade command.
  Upgrades use the interpreter’s [pip configuration](https://pip.pypa.io/en/stable/topics/configuration/),
  including `PIP_INDEX_URL`. Configure private mirrors again if installation
  used a one-time `--index-url`. There is no fallback index. Relative paths
  resolve from the current directory. Keep `python -m pip config debug` output
  private because it may contain credentials.
- **Apply the change.** Run the chosen command without `--check`. Release
  upgrades require a resolvable compatible wheel even at the installed version.
  The default keeps a newer package but may upgrade dependencies. A development
  upgrade builds the verified Git commit outside the checkout and replaces the
  package even at the same version. Use absolute paths for build dependencies.
- **Check each profile.** A successful upgrade checks the CLI and refreshes
  registered profiles, preserving disabled or uninstalled plugins. After
  enabling a previously disabled Codex plugin, run `ca setup --refresh`.
  Removing the local marketplace or transferring it to another runtime ends
  refreshes from the previous environment. Re-export [portable plugins](#portable-plugin)
  separately. Run Doctor and start a fresh session after changes.
- **Check earlier system models.** An upgrade preserves layout and area
  selections. Earlier validation records without private receipts remain
  author-reported. [Verify the model locally](https://github.com/hirendra-rathor/continuous-assurance/blob/main/docs/user/manage-system-model-workspaces.md#verify-a-shared-system-model)
  before relying on a maintenance baseline.

## Other installation sources

### Manual installation

For a supplied wheel, substitute the absolute path below. For a private package
index, replace the path with a requirement such as `"continuous-assurance==0.3.0rc3"`.

```sh
export CA_RUNTIME="$HOME/envs/ca"
python3 -m venv "$CA_RUNTIME"
. "$CA_RUNTIME/bin/activate"
python -I -m pip install --only-binary=:all: /absolute/path/to/package.whl
ca version
```

Use pip to manage wheels installed by path. `ca upgrade` refuses local wheels,
directories, editable installations, unknown origins and system Python.
See the [wheel build guide](https://github.com/hirendra-rathor/continuous-assurance/blob/main/distribution/opa/README.md) for supported platforms.

### Install from GitHub

Use Git and repository access to install the development revision from
`git+https://github.com/hirendra-rathor/continuous-assurance.git@main`.
For unpublished local edits, [test a worktree build](https://github.com/hirendra-rathor/continuous-assurance/blob/main/docs/maintainers/test-local-builds.md#test-a-build-from-this-worktree).

```sh
export CA_RUNTIME="$HOME/envs/ca-dev"
curl -fsSL https://raw.githubusercontent.com/hirendra-rathor/continuous-assurance/main/install.sh | sh -s -- --dev
. "$CA_RUNTIME/bin/activate"
ca version
```

Check the recorded repository and commit. Rerunning the installer selects
the source again. Omit `--dev` to return to PyPI and specify `--version` for
a downgrade. The installer retains compatible dependencies.

### Portable plugin

Export the four skills and MCP launcher to a new directory, or use the supplied
export. The plugin contains no Python runtime or project paths.

```sh
ca skills export-plugin --output /absolute/path/to/continuous-assurance-mcp
ca modeler doctor --plugin-root /absolute/path/to/continuous-assurance-mcp
```

Put the matching release of `ca` on the assistant’s `PATH` and supply its absolute
Python interpreter for modeling. Load the directory through the assistant’s
plugin manager in a separate profile from a managed installation. Start a fresh
session and select `$continuous-assurance-mcp:design-graph` in Codex or
`/continuous-assurance-mcp:design-graph` in Claude Code.

## Recover an installation

- **Installer stopped.** Correct the reported problem and rerun with the same
  destination after a failed `ensurepip` or download. Add `--verbose` for pip
  details. If the installed command cannot start, the installer can reinstall
  the package. Choose another destination for a non-environment or editable
  installation. Restore a missing `bin/activate` or choose a fresh environment.
- **Base Python disappeared.** Restore it, or move the old environment aside
  and recreate it with the same `CA_RUNTIME` and a supported `CA_PYTHON`.
  Reinstall other required packages and set up each profile again.
- **Git or uv unavailable.** Development installation and upgrade exclude Git
  under the current directory. Doctor excludes local uv when checking an
  incomplete environment. Retry from an empty directory outside the tools’
  installation paths, especially after running from home or the filesystem root.
- **Setup or refresh failed.** Match the profile environment in the error,
  correct the cause and repeat the printed command. Setup checks completed
  steps. A failed refresh leaves the updated package in place and other
  profiles can still update. Retry only setup or `ca setup --refresh`.
- **Upgrade stopped during pip installation.** The environment may be partially
  updated. Inspect the reported log. Use `ca upgrade --verbose` for installer
  detail. Upgrade logs and pip output omit URLs. Keep the working directory, pip settings
  and any temporary development repair script. Run the printed commands in
  order (PowerShell on Windows), stopping on failure. They retain the selected
  interpreter and version or commit. Cancellation returns `130`. Other failures
  return a nonzero status.
