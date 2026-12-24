# Install the Continuous Assurance Toolkit

The Continuous Assurance Toolkit includes the `ca` command, **Design Explorer**
and the **Continuous Assurance MCP** plugin. The plugin provides four
skills for Codex and Claude Code.

- **Browse a system model.** Install the toolkit on [macOS or Linux](#install-on-macos-or-linux)
  or [Windows 11 x64](https://github.com/hirendra-rathor/continuous-assurance/blob/main/docs/user/install-toolkit-on-windows.md).
  Design Explorer opens an existing model without an assistant.
- **Build or update a Design Graph.** After installing the toolkit,
  [connect Codex or Claude Code](#continuous-assurance-mcp-skills) to use
  the modeling skills in the MCP plugin.
- **Use Design Proposal and Explore Design independently.** These skills
  can work directly from a repository. [Install the standalone skills or plugin](https://github.com/hirendra-rathor/continuous-assurance#install-and-update-the-skills)
  without the toolkit. The standalone plugin and the MCP plugin require
  separate assistant profiles, even when one plugin is disabled.

For a supplied wheel, an exported plugin or a development build, see
[other installation sources](#other-installation-sources).

## Install on macOS or Linux

The installer creates a dedicated Python environment for use across
projects. It requires Python 3.11 or later with `venv` and `ensurepip`.
Debian and Ubuntu may require `python3-venv`. Both Intel and Apple silicon
Macs require macOS 15 or later. The wheel includes Open Policy Agent (OPA)
for validation.

### Install from PyPI

1. **Select the release and environment.** Check the [published versions](https://pypi.org/project/continuous-assurance/#history).
   The command below installs the `0.3.0rc3` prerelease from production PyPI.
   Keep the environment outside the project.

   By default, the installer uses `python3` to create the environment in
   `~/.virtualenvs/continuous-assurance`. It runs in a separate shell, so
   export any custom settings in the current terminal before installation.

   - **Installation directory.** To install in `~/envs/ca`, run
     `export CA_RUNTIME="$HOME/envs/ca"`.
   - **Python interpreter.** To select the interpreter for a new environment,
     run `export CA_PYTHON=/path/to/python3` with the actual executable path.

   The installer requires wheels for the toolkit and its dependencies.
   It ignores pip configuration files and `PIP_*` variables. If installation
   depends on a custom proxy, certificate or index, use
   [manual installation](#manual-installation).

2. **Run the installer.** To inspect the script before running it, replace
   the pipe and everything after it with `-o install.sh`. After reviewing
   the file, run `sh install.sh --version 0.3.0rc3`.

   ```sh
   curl -fsSL https://raw.githubusercontent.com/hirendra-rathor/continuous-assurance/main/install.sh | sh -s -- --version 0.3.0rc3
   ```

   When a compatible stable release is available, `| sh` alone selects it.

## Activate the toolkit environment

Activate the environment after installation and in each new terminal
that needs the `ca` command. A plugin installed with `ca setup` records the
interpreter path, so the assistant can start its MCP server without shell
activation. A [portable plugin](#portable-plugin) needs `ca` on the
assistant’s `PATH`.

- **macOS or Linux.** Use the command printed by the installer. The command
  below uses the default installation directory. For a custom location,
  set `CA_RUNTIME` to the original environment path first.

  ```sh
  . "${CA_RUNTIME:-$HOME/.virtualenvs/continuous-assurance}/bin/activate"
  ```

- **Windows Command Prompt.** For the environment created by the
  [Windows installation guide](https://github.com/hirendra-rathor/continuous-assurance/blob/main/docs/user/install-toolkit-on-windows.md),
  run the following command.

  ```bat
  call "%USERPROFILE%\venvs\ca\Scripts\activate.bat"
  ```

Run `ca version` to confirm the selected release. The output also lists the
modeler revision, layout, Semantic Area releases and recorded installation
source. A package installed by name can report `Package (source not recorded)`
because pip does not record the index. Use `ca --version` for the release
number alone.

## Open an existing system model

Design Explorer opens the model selected for the source clone. If the
team supplied a model, [associate it with the clone](https://github.com/hirendra-rathor/continuous-assurance/blob/main/docs/user/manage-system-model-workspaces.md)
before running `ca browse` from the source worktree.

In **Graph details**, compare the source revision with the intended commit.
[Design Explorer operations](https://github.com/hirendra-rathor/continuous-assurance/blob/main/apps/design-explorer/operations.md) covers
diagram rendering and recovery after a failed reload. Press Ctrl+C in the
terminal to stop the server.

## Continuous Assurance MCP skills

Configuring the plugin once in an assistant profile makes all four skills
available in every project opened with that profile.

| Skill | When to use it |
| --- | --- |
| **Design Graph** (`design-graph`) | Build, reconcile, maintain or independently review a system model. |
| **Design Proposal** (`design-proposal`) | Prepare or revise a proposed change against the design, implementation and tests. |
| **Explore Design** (`explore-design`) | Investigate behavior and change impact using the graph and source evidence. |
| **Trace Modeling** (`trace-modeling`) | Explain a modeling run in an HTML walkthrough using its execution records. |

Codex and Claude Code can use the same toolkit installation. Configure each
assistant separately. Each starts its own MCP server and can consult the
model registered for a source worktree, even from a session in another
project.

1. **Choose the profile.** Put the assistant CLI on `PATH`. For a dedicated
   profile, set `CODEX_HOME` or `CLAUDE_CONFIG_DIR` to an absolute path and
   export it before setup, Doctor and every assistant session. Setup also
   accepts `--profile-root PATH` or `--default-profile` for the ordinary profile.
2. **Resolve conflicts.** If the standalone **Continuous Assurance** plugin
   is installed, use another profile or uninstall it first. Disabling it
   leaves the conflict in place. Its GitHub marketplace can remain registered.
   If a local marketplace already uses the same ID for a different source,
   correct that registration before setup. Managed devices may require administrator approval
   for the local marketplace and Python launcher.
3. **Install and check the plugin.** In the activated environment, run the
   setup command for the selected assistant, then run Doctor in that same
   profile. For scripted setup, `--format json` suppresses progress messages.

| Assistant | Setup | Check |
| --- | --- | --- |
| Codex | `ca setup --assistant codex` | `ca modeler doctor --assistant codex` |
| Claude Code | `ca setup --assistant claude` | `ca modeler doctor --assistant claude` |

### Verify the installation

Setup registers the plugin, and Doctor checks the local configuration.
A request that uses a registered system model confirms that the assistant
can also reach the server.

1. **Confirm registration.** In the plugin manager, look for
   **Continuous Assurance MCP** (`continuous-assurance-mcp@continuous-assurance-toolkit`).
   The manager controls enablement and removal. The registered launcher
   uses the absolute Python path recorded at setup.
2. **Inspect Doctor’s results.** Check the wheel, modeler, Git, enabled
   plugin, skill bindings and MCP declaration. Git needs `--no-lazy-fetch`
   support or a backport of the environment guard. Use `--verbose` to see
   paths or `--format json` to process the results in a script.
3. **Verify access to a model.** Start a fresh session in the source
   worktree. Ask the assistant to use the Continuous Assurance MCP server
   to identify the registered model, report its source commit when available
   and cite evidence for a graph claim. Explore Design and Design Proposal
   can answer from source alone, so check that the response cites the graph.
   No project instruction file is required.

If the repository has no registered model, [build a Design Graph](https://github.com/hirendra-rathor/continuous-assurance/blob/main/docs/user/build-and-maintain-a-design-graph.md)
before testing access. For connection problems,
[inspect the stdio session](https://github.com/hirendra-rathor/continuous-assurance/blob/main/apps/corpus-mcp/stdio-operations.md).

## Update an installation

The installation source determines how to update the package. Run
`ca version` in the active environment to identify that source.

- **Git and local builds.** A Git installation can report a repository
  and commit. A wheel or archive reports its location. Even in a Git
  checkout, `pip install .` records a local directory. The command also
  identifies editable installations.
- **Source details.** The command omits URL credentials, queries and
  fragments. Unreadable metadata leaves the source unknown.

Before updating, finish modeling and close the assistant sessions, servers
and other commands that use the environment. Select the command that matches
the intended source.

| Installation or goal | Command |
| --- | --- |
| Follow the installed source, including a recognized Git installation on `main` | `ca upgrade` |
| Select a published version, downgrade or switch from Git to a release | `ca upgrade --version VERSION` |
| Switch to the current GitHub `main` revision | `ca upgrade --dev` |
| Replace a local wheel | Repeat [manual installation](#manual-installation), then run `ca setup --refresh`. |

1. **Preview the changes.** Add `--check` to the selected upgrade command.
   For example, `ca upgrade --check` reports proposed package and dependency
   changes without changing packages or profiles. Reports require pip 23 or
   later. If pip is missing, run `python -m ensurepip --default-pip` first.

   Upgrades use the interpreter’s [pip configuration](https://pip.pypa.io/en/stable/topics/configuration/),
   including `PIP_INDEX_URL`. If installation used a one-time `--index-url`,
   configure the private mirror again. There is no fallback index. Relative
   paths resolve from the current directory. Keep the output of
   `python -m pip config debug` private because it may contain credentials.

2. **Apply the change.** Run the chosen upgrade command without `--check`.
   A release upgrade requires a compatible wheel even at the installed
   version. The default keeps a newer installed package but may upgrade
   dependencies. A development upgrade builds the verified Git commit
   outside the checkout and replaces the package even at the same version.
   Use absolute paths for build dependencies.

3. **Check each profile.** A successful upgrade checks the CLI and refreshes
   registered profiles. Disabled plugins remain disabled and uninstalled
   plugins stay uninstalled. After enabling a previously disabled Codex
   plugin, run `ca setup --refresh`. Removing the local marketplace or
   transferring it to another runtime ends refreshes from the previous
   environment. Re-export [portable plugins](#portable-plugin) separately.
   Run Doctor and start a fresh session after changes.

4. **Check existing models.** Upgrading preserves each model’s layout and
   area selections. Earlier validation records without private receipts
   remain author-reported. [Verify the model locally](https://github.com/hirendra-rathor/continuous-assurance/blob/main/docs/user/manage-system-model-workspaces.md#verify-a-shared-system-model)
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

Because the export omits the runtime, put the matching release of `ca` on
the assistant’s `PATH` and supply the absolute path to its Python interpreter
for modeling. Load the directory through the plugin manager in a profile
separate from any managed installation. In a fresh session, select `$continuous-assurance-mcp:design-graph` in Codex or
`/continuous-assurance-mcp:design-graph` in Claude Code.

## Recover an installation

### Installation or setup failed

- **Interrupted installation.** After an `ensurepip` or download failure,
  correct the reported problem and rerun the installer with the original
  destination and release options. The installer can reinstall a package
  whose command no longer starts.

  For detailed pip output, pass `--verbose` to `install.sh`. With a saved
  script, run `sh install.sh --version 0.3.0rc3 --verbose`. With a pipeline,
  append the option to the arguments after `sh -s --`.

  ```sh
  curl -fsSL https://raw.githubusercontent.com/hirendra-rathor/continuous-assurance/main/install.sh | sh -s -- --version 0.3.0rc3 --verbose
  ```

- **Unusable environment.** Choose another destination if the existing
  directory is not a virtual environment or contains an editable installation.
  If `bin/activate` is missing, restore it or select a fresh environment.
- **Missing base Python.** Restore the interpreter, or move the old
  environment aside and recreate it with the same `CA_RUNTIME` and a
  supported `CA_PYTHON`. Reinstall other required packages before setting
  up each profile again.
- **Git or uv unavailable.** Development installation and upgrade exclude
  Git under the current directory. Doctor excludes local uv when checking
  an incomplete environment. This can hide the tools when running from
  home or the filesystem root. Retry from an empty directory outside
  their installation paths.
- **Profile setup or refresh failed.** A failed refresh leaves the updated
  package in place. Other profiles can still update. Match the profile
  environment in the error, correct the cause and repeat only the printed
  setup command or `ca setup --refresh`. Setup checks completed steps.

### Upgrade stopped during pip installation

The environment may contain a partial update. The reported log identifies
where pip stopped. For more detail, `ca upgrade --verbose` includes installer
output. Both upgrade logs and pip output omit URLs.

Preserve the working directory, pip settings and any temporary development
repair script. The printed repair commands retain the selected interpreter
and version or commit. Run them in order, using PowerShell on Windows, and
stop if a command fails. Cancellation returns `130`. Other failures return a
nonzero status.
