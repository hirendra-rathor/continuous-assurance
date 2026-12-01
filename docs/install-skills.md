# Install Design Graph

Design Graph ships in the `continuous-assurance` Python package. Install the package to open
an existing model with `ca browse`. The package also includes four skills for your coding
agent to create a Design Graph, prepare a design proposal, explore the design, and trace
the modeling process. Set up the four skills and their MCP server together for Codex or Claude Code.

On Windows 11 x64, use the [Command Prompt walkthrough](windows.md) to install a
wheel with pip, set up either assistant, and build and maintain a model on NTFS.

The shell installer is served from `hirendra-rathor/continuous-assurance`, configured
in `project.urls.Source` in the [package metadata](../pyproject.toml). It installs
published wheels from PyPI. Public installation requires the installer, approved
release metadata and compatible project and dependency wheels. Until publication, use `--dev` or the
[checkout development and local wheel procedures](modeling-development.md).

Use a Python interpreter supported by the [package metadata](../pyproject.toml).
On macOS or Linux, run:

```sh
curl -fsSL https://raw.githubusercontent.com/hirendra-rathor/continuous-assurance/main/install.sh | sh
```

The installer creates or reuses `~/.virtualenvs/continuous-assurance` and installs
the approved stable release from `https://pypi.org/simple/`, including the
Corpus MCP Server and its dependencies. It reports the installed version, package
index, and activation command. Run that activation command in your terminal to
use `ca`; a piped script cannot activate its parent shell. Activate the same
environment in each new shell and reuse it across modeled repositories.

The installer reads the stable selection and its versioned manifest over HTTPS
from the project's protected GitHub `main` branch. It downloads the pinned
project and transitive dependency wheels into a private directory, checks their
filenames and SHA-256 values, and resolves the complete set offline for your
interpreter. This preflight runs before the installer creates or changes the
destination. If a manifest, hash or compatible wheel is unavailable, retry
after the maintainer supplies it, or use a separately verified local wheel as
described below.

If the interpreter cannot verify the release channel's TLS certificate, install
its CA certificates or set `SSL_CERT_FILE` to an approved CA bundle. For
python.org Python on macOS, run its `Install Certificates.command`. If Python
cannot create a virtual environment, install its venv/ensurepip support
(`python3-venv` on Debian/Ubuntu). Follow the reported path to remove a failed new
environment, or choose an unused `CA_RUNTIME`, before retrying.

Set `CA_RUNTIME` to choose another environment or `CA_PYTHON` to select another
Python executable. With a pipeline, set these variables on the `sh` command:

```sh
curl -fsSL https://raw.githubusercontent.com/hirendra-rathor/continuous-assurance/main/install.sh | CA_RUNTIME="$HOME/envs/ca" sh
```

Select a published version with `--version`, or install the current development
revision with `--dev`:

```sh
# Select a published version (replace VERSION with the required release).
curl -fsSL https://raw.githubusercontent.com/hirendra-rathor/continuous-assurance/main/install.sh | sh -s -- --version VERSION

# Install from the main branch of the GitHub repository. Requires Git and read access.
curl -fsSL https://raw.githubusercontent.com/hirendra-rathor/continuous-assurance/main/install.sh | sh -s -- --dev
```

`--dev` reports the repository URL and resolved commit as well as the package
version. `--version` and `--dev` cannot be combined. Arbitrary Git revision
selection is not supported by the installer. Use separate runtime environments
for release and development installations; repeating an installation must use
the same source. `ca upgrade` detects that source automatically.

Development installation and upgrade exclude Git under the current directory.
Doctor applies the same rule when it needs an installed `uv` to check an
incomplete environment. If you run from the filesystem root or your home
directory, this can exclude installed tools. Retry from an empty directory that
does not contain those tools. This keeps files in the modeled project out of
executable discovery, including when the project occupies your home directory.

To inspect the script first, add `-o install.sh` to the curl command and omit
`| sh`. Read the downloaded file, then run `sh install.sh` with your chosen options.
Repeating a release installation checks for updates, or selects the requested
version. A default installation or `ca upgrade` stops if the installed version
is newer than the approved stable release. Use `--version` to select an older
approved release explicitly. Version aliases such as `v0.11.0` and
`0.11.0_RC1` are normalized before looking up the release record.
If `ca` cannot start afterward, the installer reinstalls that version
from the verified downloads. Dependencies already at their release pins stay installed.
Repeating a development installation replaces the code even when its
package version is unchanged. Development installation retains dependencies
that still satisfy the selected source and runs its build code. The commands isolate
pip from its option environment variables and configuration files and explicitly
select production PyPI; additional indexes, local wheel directories, and an eager
dependency-upgrade setting cannot silently change that policy, including when
pip installs build dependencies in a subprocess.

This isolation also ignores pip-specific proxy, certificate, trusted-host,
timeout, and retry settings. If reaching PyPI requires those settings, use the
manual installation procedure and manage subsequent package updates with pip
directly. `ca upgrade` does not apply your pip network configuration. After a
manual update, activate that runtime and run `ca setup --refresh` to update its
assistant configuration. Use pip directly for a different package source too.

Finish Design Graph tasks and close assistant sessions and other `ca` commands
using the environment before reinstalling. If installation fails,
correct the reported error and rerun with the same options. The installer
preserves the environment but does not roll back a partial package installation.
An editable development install requires a separate destination.

## Manual installation

To manage a local wheel yourself, obtain its filename and SHA-256 from an
independent maintainer-approved record. Set `CA_WHEEL` to the absolute path
and compare the printed hash with that record before installing.

```sh
export CA_RUNTIME="${CA_RUNTIME:-$HOME/.virtualenvs/continuous-assurance}"
python3 -m venv "$CA_RUNTIME"
. "$CA_RUNTIME/bin/activate"
python -I -c 'import hashlib,sys; print(hashlib.file_digest(open(sys.argv[1],"rb"),"sha256").hexdigest())' "$CA_WHEEL"
python -I -m pip install --only-binary=:all: "$CA_WHEEL"
ca version
```

For development, the equivalent Git requirement is
`git+https://github.com/hirendra-rathor/continuous-assurance.git@main`.
Run `ca version` for the installation report: the package release and source,
each bundled Semantic Area release, the current Corpus Layout, and the modeler
revision. The source comes from metadata saved by the installer:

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

Direct pip users choose the source, dependency constraints and integrity checks.
Installing a wheel by path or a package by name does not read the project's
release manifest. To reproduce the managed guarantees with pip, obtain the
verified wheelhouse and complete hash-pinned requirements from the maintainer
and install with `--no-index --find-links WHEELHOUSE --only-binary=:all: --require-hashes -r REQUIREMENTS`.
Continue managing a local-file installation with pip. The package includes OPA for validation. The
[wheel build guide](../distribution/opa/README.md) lists supported platforms and
explains how to build from a checkout.

## Public skills

The Python package includes four skills, installed together for the selected host:

| Skill | Purpose | Inputs |
| --- | --- | --- |
| `design-graph` | Create, reconcile, maintain, or independently review a Design Graph. | Source and model files through the installed CLI. |
| `design-proposal` | Prepare and revise a change proposal for approval. | The requested change, governing design, implementation, tests, and the Design Graph when available. |
| `explore-design` | Answer ordinary design, behavior, and change-impact questions. | Repository code, tests, documentation, and the Design Graph when available. |
| `trace-modeling` | Explain the observed modeling process in an HTML walkthrough. | Modeling execution records. |

From the activated wheel environment, configure the assistant you use. You can configure both:

| Assistant | Setup | Check the setup |
| --- | --- | --- |
| Claude Code | `ca setup --assistant claude` | `ca modeler doctor --assistant claude` |
| Codex | `ca setup --assistant codex` | `ca modeler doctor --assistant codex` |

Assistant values are case-insensitive in both commands: `Codex` and `CODEX`
work like `codex`, and `Claude` works like `claude`.

Setup installs all four skills, binds them and one generic MCP registration
to the same interpreter, and remembers this profile for upgrades. It replaces the
retired `ca skills install` command. Project paths are selected when the server
is used, so one registration serves every project.

Run `ca` for a short introduction or `ca --help` for the command overview.
Setup reports what it installed and how to begin a new assistant session.
Use `--verbose` with setup or Doctor to show installation paths and runtime
details. Use `--format json` when a script needs their structured results;
human-readable text is the default. The JSON result is written to standard
output without surrounding instructions. An unsuccessful command exits nonzero.

Setup replaces earlier `ca-` skill folders that carry its ownership marker and
preserves unrelated skills and configuration. If a destination such as
`skills/design-proposal/` already contains a skill that setup cannot identify
as its own, setup leaves the profile’s skills and MCP settings in place. Move the conflicting
folder outside the profile’s skills directory to preserve it, then rerun setup.
If this happens during `ca upgrade`, use the retry command printed for that profile.

Setup refuses an existing `continuous-assurance` server entry unless a prior
setup owns its unchanged launcher. Rename or remove a conflicting entry before retrying. Owned server
options such as timeouts are retained. Setup stages the full integration and
records recovery data before publication. A failed publication restores prior
content; the next setup recovers an interrupted transaction. If setup detects a
concurrent edit to a destination, it preserves that edit, restores the other
destinations, and reports the affected paths. Retry setup after those settings
are idle. A damaged or incompatible recovery journal requires inspection before
retrying. Keep assistant settings and setup processes idle during updates.

The runtime retains its coordinated recovery journal beside its integration registry
under the virtual environment's `.continuous-assurance` directory. Keep the
profiles and state in a location you control. On POSIX, setup checks ownership
and write permissions on the selected paths and their ancestors. On Windows,
use your per-user directories on local NTFS. An older
profile-local transaction directory requires manual inspection; it cannot authorize
automatic restoration. Keep its contents until the interrupted installation has
been reconciled.

| Assistant | Skills | MCP configuration |
| --- | --- | --- |
| Codex | `$CODEX_HOME/skills`, default `~/.codex/skills` | `$CODEX_HOME/config.toml` |
| Claude Code | `$CLAUDE_CONFIG_DIR/skills`, default `~/.claude/skills` | `~/.claude.json`, or `$CLAUDE_CONFIG_DIR/.claude.json` with an explicit profile |

`ca setup --assistant codex --profile-root /absolute/test-profile` selects a
complete alternate profile. Launch the assistant with its corresponding profile
variable set to that directory; use the same variable when running Doctor.
For Codex, add `--skills-root PATH` to choose a `skills` directory outside
the profile. Use an absolute path whose final directory is named `skills`.
When you select the Codex profile
through its environment, `CODEX_SKILLS_INSTALL_ROOT` selects that directory.
To target the assistant's ordinary per-user configuration while an alternate
profile is active, run setup with `--default-profile`. For Claude Code this
selects `~/.claude.json` and the skills under `~/.claude`. Printed repair
commands use these options so you can paste them in a shell with another
profile active.

Doctor checks the wheel, prerequisites, all four skills, and the owned MCP
registration. Its Git check verifies that checkout inspection can suppress
fetches for missing objects. If the check fails, install Git with `--no-lazy-fetch`
support or a distribution update that backports the environment guard.
Its concise status table reports configuration checks, not a live
assistant connection. Use `--assistant codex` or `--assistant claude` to select
the assistant; the former `--host` selector is no longer accepted. Correct
reported failures, then start a fresh assistant session. Setup errors name the
actual settings file and print a shell-quoted retry command for the selected
interpreter and profile, including a separate skills directory when configured.
Ask `design-graph` to build or maintain a Design Graph, `design-proposal`
for a proposal, or `trace-modeling` for a modeling walkthrough. Explore Design
can be selected for ordinary system questions or invoked explicitly. No extra
`AGENTS.md` or `CLAUDE.md` adoption instruction is required.

## Connect your assistant to a model

The assistant launches the registered stdio server when it connects. The server
starts without a selected project. For a Git source, the assistant calls
`open_workspace(source_root)` with the worktree root and uses the returned workspace
and snapshot handles. Any assistant connected to your CA server can read models registered
in your profile, including from another project. The server verifies the worktree
and captures its associated model. Design Proposal and Explore Design use source
evidence when the project has no registration. See the [MCP operating guide](../apps/corpus-mcp/stdio-operations.md).

To browse an existing model directly, run `ca browse` in its source directory.

## Update an installation

Finish Design Graph tasks and close assistant sessions and other `ca` commands
using this installation before upgrading. This includes creating, updating, and
exploring a Design Graph. Then activate the environment and run:

```sh
. "${CA_RUNTIME:-$HOME/.virtualenvs/continuous-assurance}/bin/activate"
ca upgrade
```

`ca upgrade` updates its own virtual environment and selects the source from
installation metadata. A recognized Git installation uses the repository declared
in the package's Source URL and updates `main`. A package-index installation uses
the same protected release manifest, binary-only preflight and offline installation
as the shell installer. You do not need
`--dev` when upgrading. The command prints the upgrade source before installing.

Routine package-manager output is hidden. Use `ca upgrade --verbose` or pass
`--verbose` to the shell installer for those details. A failed package command
prints its main errors and the path to a complete diagnostic log. Release
installation and upgrade first require a successful package-index check, even
when a matching version is already installed. An unavailable index therefore
reports failure instead of claiming that the package is up to date.

For release installations, use `ca upgrade --version VERSION` to select a published
version, including an older release for recovery. This option is rejected for Git
installations. Development upgrades replace the package even when its version is
unchanged. Before pip runs, both development entrypoints read the exact
`refs/heads/main` advertisement from that repository and pin its full commit ID
for package replacement and dependency reconciliation. An absent or malformed
advertisement stops installation; arbitrary commits, other branches, tags and
pull-request refs are not accepted selections. A moving branch cannot change
which revision either package build executes. Release upgrades reconcile dependencies
to the selected release's pins. Both paths verify that the installed command starts and reports
the installed package version. Development results also report the resolved commit.

Python package metadata records direct Git and local-file origins but does not
identify the original package index. The reported PyPI URL is the source used by
this operation, not a claim about earlier installations. An unrecognized Git
origin, local file or directory, or malformed origin record stops automatic
upgrading before changes. When package metadata identifies the installer, the
error supplies commands for a separate release environment in an unused sibling
directory. Activate that environment and run setup for your assistant, or
manage the original installation with pip.

MCP dependencies are included automatically. Pip is prepared automatically if it
is missing. System Python and editable development installations are rejected;
update a development checkout through its existing development workflow.

After dependency reconciliation, the new runtime automatically refreshes every profile
remembered by setup, including skills and MCP registration. It forgets profiles
whose ownership receipt was deleted or rebound to another runtime, without
changing or recreating those profiles. Other conflicts do not block the remaining
refreshes. The command names each assistant it could not update, explains the error,
and prints a retry command that keeps its original configuration directory.
Resolve the error and run that command, or run `ca setup --refresh` to retry all
configured assistants from the activated runtime. The printed retry command
uses that runtime's full Python path, so it also works without activation.
A failure to update assistant settings does not undo a
completed package update; you do not need to reinstall the package. A successful
refresh needs no additional setup command. The output distinguishes changed
profiles from profiles that are already current. Start a new assistant session
when the package or its assistant configuration changed; an unchanged release
and unchanged profiles do not require a restart. Development code is reinstalled
even at the same version, so development upgrades still require a new session.

If the package source cannot be reached before installation begins, correct the
connection problem and retry `ca upgrade`, retaining any `--version` selection.
Cancellation identifies whether package installation had begun. If it had,
follow the printed Command Prompt steps on Windows to restore the package with pip,
reconcile its dependencies and refresh the profiles. On macOS and Linux, the
recovery command reruns the installer in the selected environment, preserving
an explicit release version or the development source, and refreshes the
remembered skills and MCP configurations with that environment's Python.
A cancelled assistant refresh needs only the printed setup command. Package cancellation
exits with status 130; other upgrade failures exit nonzero.

Models completed before private local validation receipts were introduced retain
their records, but those records alone no longer grant trusted qualification or
a maintenance baseline. Design Explorer and MCP expose them as author-reported evidence.
Use [explicit local verification](../apps/agent-tools/model-lifecycle-operations.md#verify-an-imported-model-locally)
with stable inputs and `--exclusive` to run the current checks without rewriting
model records. Associate a shared model using `ca associate-model MODEL` from the source worktree. Verification reports whether
the current records also establish a usable baseline; it cannot qualify another
source revision or incomplete baseline coverage.

If you previously registered a project-specific server with `--source-root`,
remove that old MCP entry from the assistant configuration and run
`ca setup --assistant codex` or `ca setup --assistant claude` in the same profile.
Older entries may have names such as `assurance_queue`; automatic refresh does
not own or remove them. The generic registration selects projects through
`open_workspace`, and the server no longer accepts `--source-root`.

After updating the runtime, re-export any portable plugins and check them with
`ca modeler doctor --plugin-root /absolute/path/to/plugin` so their release bindings
match the installed runtime.

If an older shell installation does not recognize `ca upgrade`, rerun the shell installer
with `--dev` and the same `CA_RUNTIME`: those earlier shell installations came from
GitHub. If an upgrade fails, correct the error and retry.
On macOS and Linux the error includes a shell installer command for the same
environment, retaining `--dev` for development or the requested `--version` for a release. A development
retry selects the then-current `main`; it does not promise to restore a previous
commit. An interrupted installation is not rolled back.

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
`/continuous-assurance-mcp:design-graph` in Claude Code. Avoid installing both this plugin and a personal setup for the
same assistant profile, because that would expose duplicate skills and servers.
After a runtime upgrade, export the plugin again from the matching release;
profile refresh does not rewrite independently distributed plugins.
