# Install Design Graph

Use this guide for the Python toolkit and **Continuous Assurance MCP**.
For Design Proposal and Explore Design without the toolkit, install the public
[Continuous Assurance plugin](https://github.com/hirendra-rathor/continuous-assurance#install-and-update-the-skills).

Use a separate runtime and assistant profile for testing so you can keep
the public plugin installed.

1. **Published release.** On macOS or Linux, [install from PyPI](#install-from-pypi)
   to get the latest compatible stable release or select a published version.
2. **Source checkout.** [Test a local build](https://github.com/hirendra-rathor/continuous-assurance/blob/main/docs/maintainers/test-local-builds.md#test-a-build-from-this-worktree)
   from your worktree, or [install GitHub `main`](#install-from-github).
3. **Supplied wheel.** Follow [manual installation](#manual-installation) or
   the [Windows 11 x64 walkthrough](https://github.com/hirendra-rathor/continuous-assurance/blob/main/docs/user/install-toolkit-on-windows.md)
   for Command Prompt and NTFS. Use `ca browse` to open an existing model.
   For assistant access, [set up the four MCP skills](#continuous-assurance-mcp-skills).
4. **Exported plugin directory.** Follow the [portable plugin procedure](#portable-plugin)
   to load it with the matching runtime.

## Install on macOS or Linux

On Intel and Apple silicon Macs, use macOS 15 or later.
Use a [supported Python](https://github.com/hirendra-rathor/continuous-assurance/blob/main/pyproject.toml)
with `venv` and `ensurepip`. On Debian or Ubuntu you may need to install
`python3-venv`. Choose a dedicated environment and one installation source.

The installer creates or reuses `CA_RUNTIME`, which defaults to
`~/.virtualenvs/continuous-assurance` when unset. It checks that
`ca --version` reports the installed version. Run the printed activation command
in each terminal where you want to use `ca`. You can reuse the environment
across repositories.

### Install from PyPI

Check the [Python and runtime requirements](#install-on-macos-or-linux)
and choose one command for a published release. Without `--dev`, the
installer uses production PyPI (`https://pypi.org/simple/`) and requires wheels
for the package and all dependencies. It stops if no compatible stable release
is available unless you select a published version with `--version`.

```sh
# Latest compatible stable release.
curl -fsSL https://raw.githubusercontent.com/hirendra-rathor/continuous-assurance/main/install.sh | sh

# Specific published version, including a prerelease.
curl -fsSL https://raw.githubusercontent.com/hirendra-rathor/continuous-assurance/main/install.sh | sh -s -- --version 0.3.0rc1
```

### Install from GitHub

To build the development revision from GitHub `main`, follow the
[Python and runtime requirements](#install-on-macos-or-linux). You also
need Git and read access to the repository.

```sh
export CA_RUNTIME="$HOME/envs/ca-dev"
curl -fsSL https://raw.githubusercontent.com/hirendra-rathor/continuous-assurance/main/install.sh | sh -s -- --dev
```

### Installer options and recovery

To inspect the script first, replace the pipe and everything after it with
`-o install.sh`. Read the file, then run `sh install.sh` with your chosen options.
To select a different destination or Python executable, set `CA_RUNTIME` or
`CA_PYTHON` on the `sh` command.

```sh
curl -fsSL https://raw.githubusercontent.com/hirendra-rathor/continuous-assurance/main/install.sh | CA_RUNTIME="$HOME/envs/ca" sh
```

Finish Design Graph tasks and close assistant sessions and other `ca` commands
before reinstalling. Each invocation selects the source for that environment.
Use `--dev` to switch to GitHub and rerun without `--dev` to return to PyPI.
A development install reports the repository and commit and replaces the code
even if the package version is unchanged. If an installed PyPI release is newer
than the latest stable release, use `--version` to request a downgrade.
Pip keeps dependencies that still meet the selected package’s requirements.

The installer ignores pip configuration files and `PIP_*` variables, including
additional indexes, local wheel directories, and pip-specific proxy and
certificate settings. For a private index or custom network settings, use
[manual installation](#manual-installation).

If installation fails, check the reported error or use `--verbose` for pip
output. The installer creates the activation scripts before preparing pip.
If `ensurepip` or a package download fails, correct the problem and rerun the
installer with the same destination. If the selected package is already
installed but `ca` cannot start, the installer reinstalls that package.

The installer preserves an existing environment that lacks `bin/activate`.
Restore the activation script or select another `CA_RUNTIME`. Also choose
another destination if the directory is occupied by something other than a
virtual environment or contains an editable Continuous Assurance installation.

Development installation and upgrade exclude Git under the current directory.
Doctor applies the same rule when it needs an installed `uv` to check an
incomplete environment. If you run from the filesystem root or your home
directory, this can exclude installed tools. Retry from an empty directory that
does not contain those tools. This keeps files in the modeled project out of
executable discovery, including when the project occupies your home directory.

## Manual installation

To use your pip configuration, create a dedicated environment and install
the supplied wheel. Substitute its absolute path in the command below.
Once a version is published, you can replace the path with a package
requirement such as `"continuous-assurance==0.3.0rc1"`.

```sh
export CA_RUNTIME="$HOME/envs/ca-dev"
python3 -m venv "$CA_RUNTIME"
. "$CA_RUNTIME/bin/activate"
python -I -m pip install --only-binary=:all: /absolute/path/to/package.whl
ca version
```

The Git requirement for the development build is
`git+https://github.com/hirendra-rathor/continuous-assurance.git@main`.
Run `ca version` to see the package release and source, bundled Semantic Area
releases, Corpus Layout and modeler revision. The installer records source
information according to the installation method.

- A package installed by name reports `Package (source not recorded)` because
  that metadata does not identify the original package index.
- A direct GitHub Git installation reports `GitHub`, its repository URL, and
  the recorded Git commit when available. Other Git hosts retain their own URL.
- `pip install .` reports `Local directory` and the recorded source path, even
  when that directory is a Git checkout. Editable installations are labeled.
- A wheel or source archive installed by path or URL reports that location.

Missing details are not reconstructed from a current checkout; unreadable or
invalid origin metadata is reported as unknown while the versions remain
available. Source URLs omit credentials, query parameters, and fragments.
The command works outside a model workspace. Use `ca --version` when a script
or startup check needs only the package release number.

Continue managing a local wheel installation with pip. After a manual update,
run `ca setup --refresh` in the activated environment to refresh assistant
configuration. The package includes OPA for validation. The
[wheel build guide](https://github.com/hirendra-rathor/continuous-assurance/blob/main/distribution/opa/README.md) lists supported platforms and
explains how to build from a checkout.

<a name="public-skills"></a>

## Continuous Assurance MCP skills

The Python package includes four skills, installed together for the selected host:

| Skill | Purpose | Inputs |
| --- | --- | --- |
| `design-graph` | Create, reconcile, maintain, or independently review a Design Graph. | Source and model files through the installed CLI. |
| `design-proposal` | Prepare and revise a change proposal for approval. | The requested change, governing design, implementation, tests, and the Design Graph when available. |
| `explore-design` | Answer ordinary design, behavior, and change-impact questions. | Repository code, tests, documentation, and the Design Graph when available. |
| `trace-modeling` | Explain the observed modeling process in an HTML walkthrough. | Modeling execution records. |

1. **Choose the profile before setup.** Put the assistant CLI on your search path.
   For a separate profile, set `CODEX_HOME` or `CLAUDE_CONFIG_DIR` to a dedicated
   absolute directory before setup, Doctor and each assistant session. Setup
   also accepts `--profile-root PATH` for that directory or `--default-profile`
   to select your ordinary per-user profile.
2. **Check for conflicts.** If the public **Continuous Assurance** plugin is
   installed, even disabled, use another profile or uninstall it from the
   selected profile before setup. Its GitHub marketplace can stay registered.
   Resolve any local marketplace with the same ID and a different source.
   On managed devices, the administrator may need to allow the local
   marketplace and its Python launcher.
3. **Set up and check the assistant.** Run the matching commands from the
   activated wheel environment. You can configure both assistants.

| Assistant | Setup | Check the setup |
| --- | --- | --- |
| Claude Code | `ca setup --assistant claude` | `ca modeler doctor --assistant claude` |
| Codex | `ca setup --assistant codex` | `ca modeler doctor --assistant codex` |

Both commands accept assistant names in any letter case. In text mode,
setup reports each step and prints the elapsed time every 30 seconds while
it runs. If the assistant times out, the error identifies the native command
and the profile it used. To reproduce a lookup, set or unset `CODEX_HOME`
or `CLAUDE_CONFIG_DIR` as shown in the error before running that command.
Retry setup after resolving the problem. Use `--format json` to suppress
progress messages in scripts.

### Verify the installation

1. **Find the plugin.** Look for **Continuous Assurance MCP**
   (`continuous-assurance-mcp@continuous-assurance-toolkit`) in the plugin
   manager. You can enable, disable or uninstall it there. If setup stops,
   repeat the printed command. Setup checks which operations already completed.
2. **Check Doctor's results.** Doctor verifies the wheel, bundled modeler,
   enabled plugin, skill bindings and MCP declaration. Its Git check requires
   `--no-lazy-fetch` support or a backport of the environment guard. Use
   `--verbose` for paths or `--format json` for structured results.
3. **Try the connection.** Start a fresh assistant session and ask Explore
   Design a question about your project. You can also let the assistant select
   the skill. No additional instructions in `AGENTS.md` or `CLAUDE.md` are required.

Setup verifies the wheel's catalog at
`<venv>/share/continuous-assurance/marketplace/.claude-plugin/marketplace.json`
against its recorded digest and registers the marketplace directory. The
plugin uses the wheel's absolute Python path and release, so you can start
the assistant outside the activated environment.

## Connect your assistant to a model

The assistant launches the registered stdio server when it connects. The server
starts without a selected project. For a Git source, the assistant calls
`open_workspace(source_root)` with the absolute worktree root. It uses
`workspace_id` for status and `status.snapshot_id` for queries when the model
is readable. Any assistant connected to your CA server can read models registered
in your profile, including from another project. The server verifies the worktree
and captures its associated model. Design Proposal and Explore Design use source
evidence when the project has no registration. See the [MCP operating guide](https://github.com/hirendra-rathor/continuous-assurance/blob/main/apps/corpus-mcp/stdio-operations.md).

To browse an existing model directly, run `ca browse` in its source directory.

## Update an installation

Activate the environment that owns `ca`. For the default shell installation,
run the following commands to preview the update.

```sh
. "${CA_RUNTIME:-$HOME/.virtualenvs/continuous-assurance}/bin/activate"
ca upgrade --check
```

The preview uses pip’s dry run to report the toolkit version separately from
any dependency changes. It leaves packages and assistant profiles unchanged.
If pip is missing, run `python -m ensurepip --default-pip` first.
Use pip 23 or later for
[installation reports](https://pip.pypa.io/en/stable/reference/installation-report/).

For a package installed by name, both preview and upgrade use the running
interpreter’s [pip configuration](https://pip.pypa.io/en/stable/topics/configuration/).
This includes user settings, the environment’s `pip.conf` (`pip.ini` on Windows),
and environment variables such as `PIP_INDEX_URL`. If you use a private mirror,
configure it there before running either command. Pip does not save a one-off
`--index-url` from installation. CA cannot infer that URL and adds no fallback
index. Pip resolves relative paths to local wheels, constraints and certificates
from the directory where you run `ca`. Run `python -m pip config debug` locally
to inspect settings. Keep its output private because it may contain credentials.

Pip looks for compatible wheels and upgrades dependencies eagerly, so a
dependency can change even when the toolkit version stays the same. The
default upgrade preserves a newer installed version. When switching from Git
to a release, pip checks the release wheel’s requirements even if both builds
have the same version.

Before applying a release, CA checks that pip can find a compatible toolkit
wheel and resolve its dependencies. A matching installed version alone does
not confirm that the source is available. If either check fails, correct the
source, access settings or requested version and retry.

Finish Design Graph tasks and close assistant sessions and other commands using
this environment before applying changes. Choose the command for your source.
You can add `--check` to any of these commands to preview the selection.

| Command | Selection |
| --- | --- |
| `ca upgrade` | Follow the installed source. A package installation uses pip’s configured sources. A recognized Git installation follows the repository’s `main` branch. |
| `ca upgrade --version VERSION` | Select a published version, including an older release or a return from Git to a package installation. |
| `ca upgrade --dev` | Install the current development revision from GitHub in this environment. Requires Git and repository access. |

Development upgrades verify the repository’s advertised `main` commit before
running pip. Both package replacement and dependency reconciliation use that
commit even if the branch moves. Pip runs the build code and replaces the
package even at the same version. Git operations run outside the checkout so
local repository settings cannot redirect the source. Use absolute paths for
local build dependencies. The command reports the installed commit.

An upgrade can bootstrap missing pip. CA refuses system Python, editable
installations, unknown origins and local wheels or directories. Update an
editable checkout through its development workflow. For a local wheel, use the
[manual installation procedure](#manual-installation) and run `ca setup --refresh`.

After pip succeeds, CA checks that the installed command starts and reports the
installed version. It refreshes recorded assistant profiles even when pip had
nothing to install. It publishes the current wheel’s plugin at the same catalog
path, runs Claude Code’s native update when needed, and replaces stale enabled
Codex caches through native plugin add. It preserves disablement and uninstall
choices. After enabling a previously disabled Codex plugin, run
`ca setup --refresh` to load any deferred update. Removing the local marketplace
retires that profile from refresh. Registering the catalog from a different toolkit
environment also retires the previous runtime’s record once it verifies the new owner.

A failed profile update reports its reason and a retry command for that
interpreter and profile. Other profiles still receive their updates. Correct
the cause and run the printed command or `ca setup --refresh`. The Python
package has already been updated. Start a fresh assistant session when the
package or loaded plugin changed, including after a same-version development
upgrade.

Use `ca upgrade --verbose` for installer details. A failed pip command prints
the main errors and the path to a diagnostic log. CA omits URLs from pip output
and logs. If installation started, the environment may be partially updated.
Resolve the reported problem, then run the printed repair commands in order
(in PowerShell on Windows), stopping if a command fails. They use the same
interpreter, retain an explicit release version or the selected Git commit, and
refresh assistant profiles. Keep the same working directory and pip settings
in the repair shell. For a development upgrade, the printed commands use a
private temporary script to run pip with the selected Git installation outside
the checkout. Keep that script until the repair succeeds.
A cancelled assistant refresh needs only the printed setup command.
Cancellation exits with status 130. Other upgrade failures exit nonzero.

Models completed before private local validation receipts were introduced retain
their records, but those records alone no longer grant trusted qualification or
a maintenance baseline. Design Explorer and MCP expose them as author-reported evidence.
Use [explicit local verification](https://github.com/hirendra-rathor/continuous-assurance/blob/main/apps/agent-tools/model-lifecycle-operations.md#verify-an-imported-model-locally)
with stable inputs and `--exclusive` to run the current checks without rewriting
model records. Associate a shared model using `ca associate-model MODEL` from the source worktree. Verification reports whether
the current records also establish a usable baseline; it cannot qualify another
source revision or incomplete baseline coverage.

After updating the runtime, re-export any portable plugins and check them with
`ca modeler doctor --plugin-root /absolute/path/to/plugin` so their release bindings
match the installed runtime.

If the environment's base Python was removed, both `ca` and the environment's
interpreter can stop starting. The installer preserves that environment and
reports the unusable interpreter. Restore the base Python, or move the old
environment aside and rerun the installer with the same `CA_RUNTIME` and a
supported `CA_PYTHON` to recreate it. Reinstall any other packages you need in
the replacement environment and run setup again for each assistant profile.

## Portable plugin

Export **Continuous Assurance MCP**, which bundles the four skills and the MCP server launcher, to a new directory.

```sh
ca skills export-plugin --output /absolute/path/to/continuous-assurance-mcp
```

The plugin contains portable and Codex/Claude discovery manifests, MCP
configuration, and a release binding for every skill. It contains no Python
runtime or project paths. Its MCP command uses `ca` on the assistant's `PATH` and
checks that the runtime release matches the plugin. Supply the matching runtime
on that path and use its absolute interpreter for modeling operations.

Load the directory through the assistant's plugin mechanism, start a fresh
session, and run `ca modeler doctor --plugin-root /absolute/path/to/continuous-assurance-mcp`
from that runtime. To invoke a plugin skill explicitly, use its namespace, for
example `$continuous-assurance-mcp:design-graph` in Codex or
`/continuous-assurance-mcp:design-graph` in Claude Code. Use a separate profile when testing an export alongside a toolkit-managed installation.
After a runtime upgrade, export the plugin again from the matching release;
profile refresh does not rewrite independently distributed plugins.
