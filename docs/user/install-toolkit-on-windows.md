# Install the Continuous Assurance Toolkit on Windows 11 x64

The Continuous Assurance Toolkit includes the `ca` command, **Design Explorer**
and the **Continuous Assurance MCP** plugin with four skills. Design Explorer
can display an existing **system model** without an assistant. Building a
model with the **Design Graph** skill requires Codex or Claude Code with
access to a language model and native subagents enabled.

The commands below run in **Command Prompt** under an ordinary user account.
They require x64 CPython 3.11 or later, Git for Windows, a local NTFS
directory and a Windows x64 wheel.

## Install once

1. **Prepare the environment.** Start outside the toolkit checkout. Before
   creating the virtual environment, confirm that Python reports `win-amd64`
   and that Git prints its Windows version.

   ```bat
   cd /d "%USERPROFILE%"
   python -c "import sys, sysconfig; print(sys.version, sysconfig.get_platform())"
   git --version
   python -m venv "%USERPROFILE%\venvs\ca"
   call "%USERPROFILE%\venvs\ca\Scripts\activate.bat"
   ```

2. **Check the wheel.** Replace the example prerelease with the full path of
   the downloaded `-py3-none-win_amd64.whl` file. The wheel
   includes Open Policy Agent (OPA) for validation.

   ```bat
   set "CA_WHEEL=%USERPROFILE%\Downloads\continuous_assurance-0.3.0rc3-py3-none-win_amd64.whl"
   "%SystemRoot%\System32\certutil.exe" -hashfile "%CA_WHEEL%" SHA256
   ```

   For a [published wheel](https://pypi.org/project/continuous-assurance/),
   select the version, open **Release files**, then **Details** for the exact
   filename. Compare the SHA-256 checksum. For an unpublished wheel, obtain the
   expected checksum from the maintainer independently of the download.
   Stop if the checksums differ.

3. **Install the verified wheel.** The following commands run pip through
   the activated environment’s interpreter, check dependencies and identify
   the installed `ca` command.

   ```bat
   set "PIP_CONFIG_FILE=NUL"
   "%VIRTUAL_ENV%\Scripts\python.exe" -I -m pip --isolated install --only-binary=:all: "%CA_WHEEL%"
   "%VIRTUAL_ENV%\Scripts\python.exe" -I -m pip check
   where ca
   ca
   ca version
   ```

   The first `where ca` result should be the environment’s `Scripts\ca.exe`.
   Compare the release and source reported by `ca version` with the selected wheel.

## Activate the toolkit environment

Each new Command Prompt needs the following command before running `ca`.

```bat
call "%USERPROFILE%\venvs\ca\Scripts\activate.bat"
```

To browse an existing model without an assistant, continue with
[Open a shared system model](#open-a-shared-system-model).

## Connect an assistant

Configure the plugin once per assistant profile to use the
[four skills](install-toolkit.md#continuous-assurance-mcp-skills) across
projects. Codex and Claude Code can use the same toolkit installation.
Each assistant starts its own MCP server and can request a registered
model by its source worktree.

The examples use dedicated profiles because the standalone Continuous
Assurance plugin conflicts with Continuous Assurance MCP even when disabled.

Put the selected assistant’s CLI on `PATH` and run the corresponding commands
in the activated Command Prompt. Omit the `set` line to use an existing
profile that has no conflicting plugin.

- **Codex**

   ```bat
   set "CODEX_HOME=%USERPROFILE%\ca-test\codex"
   ca setup --assistant codex
   ca modeler doctor --assistant codex
   ```

- **Claude Code**

   ```bat
   set "CLAUDE_CONFIG_DIR=%USERPROFILE%\ca-test\claude"
   ca setup --assistant claude
   ca modeler doctor --assistant claude
   ```

### Verify the assistant profile

- **Profile selection.** The `set` command applies to this Command Prompt
  and its child processes. In a new window, repeat that command before
  running Doctor or launching the assistant. The registration persists
  across windows.
- **Installation checks.** Doctor checks the wheel, bundled OPA, native
  plugin, four skills and MCP launcher. The launcher stores the environment’s
  full Python path, so the assistant can start the server without activating
  the environment.
- **Recovery.** After an interrupted setup, close sessions using the profile
  and repeat the same setup command. Setup checks the existing installation
  before retrying. Use the assistant’s plugin manager to disable or remove
  Continuous Assurance MCP.

## Choose a source repository

### Use an existing repository

A maintenance baseline requires a clean checkout whose files preserve
the committed bytes. Git can convert line endings even when `git status`
reports a clean worktree. Run `git ls-files --eol` in the project directory.
An entry such as `i/lf w/crlf` identifies a conversion that prevents the
modeler from establishing the baseline.

If Git converted the files, preserve the existing checkout and clone into a
new directory with conversion disabled before the first checkout. Replace
the example URL with the repository URL.

```bat
git clone --config core.autocrlf=false https://example.org/team/project.git "%USERPROFILE%\Projects\ca-model"
cd /d "%USERPROFILE%\Projects\ca-model"
git ls-files --eol
```

Check the index and working-tree endings again because the repository's
`.gitattributes` can also request conversion. Changing `core.autocrlf` in an
existing checkout leaves files already on disk as they are.

### Try a disposable repository

A small repository with one committed file is sufficient to test the full
sequence. Git requires an author name and email for the commit.

```bat
mkdir "%USERPROFILE%\Projects\ca-demo"
cd /d "%USERPROFILE%\Projects\ca-demo"
git init -b main
git config core.autocrlf false
echo print("Hello")>hello.py
git add -- hello.py
git commit -m "Greet the user"
```

### Request the graph

Before granting access, confirm the source worktree and the registered
model directory, if one exists. Launch `codex` or `claude` in that worktree
with the selected profile. Follow [Build the first graph](build-and-maintain-a-design-graph.md#build-the-first-graph)
to request construction and reconciliation.

## Check the result

From the project directory in an activated Command Prompt, run these commands.

```bat
git rev-parse HEAD
ca modeler lifecycle progress --source-root "%CD%"
ca validate-model --source-root "%CD%" --format json
ca browse
```

- **Maintenance baseline.** Progress should report `complete` and identify the
  commit printed by Git as the baseline.
- **Conformance.** Validation should report `pass` with `complete` coverage.
- **Evidence.** The `ca browse` command opens Design Explorer in the default
  browser. [Inspect a connection](build-and-maintain-a-design-graph.md#inspect-a-connection)
  to compare a claim with the source. Diagrams require the
  [Mermaid CLI](../../apps/design-explorer/operations.md#render-diagrams).
  Press Ctrl+C in Command Prompt to stop the server.

### Update the disposable example

**Use only the demo repository for these commands.** First ask the assistant
to explain the greeting using the Continuous Assurance MCP server. Then
change the greeting and commit it.

```bat
echo print("Welcome")>hello.py
git add -- hello.py
git commit -m "Change the greeting"
git rev-parse HEAD
```

Ask the Design Graph skill to **maintain the model through the current commit**.
Run the progress command again. The new baseline should match the commit
that changed the greeting. A second maintenance request with no further
source changes should preserve that baseline. The assistant should explain
why the existing model still applies.

## Open a shared system model

Keep the model outside the source checkout. From a checkout of the same
revision, run `ca associate-model "C:\path\to\model"`, then `ca browse`.
The browser can display the author’s validation result. For local verification,
stop the server, exclude other writers and keep the checkout and model stable.

```bat
ca validate-model --source-root "%CD%" --format json
ca modeler lifecycle verify-local --source-root "%CD%" --exclusive
```

The `verify-local` command reruns the checks without changing the model
records. By default it writes receipts under
`%USERPROFILE%\.continuous-assurance\state\validation\<clone_id>`.

- **If `baseline_verified` is true**, the recorded baseline can support
  maintenance in this worktree.
- **If it is false**, check the active model with `ca modeler workspace locate`
  and inspect the [verification diagnostics](../../apps/agent-tools/model-lifecycle-operations.md#verify-an-imported-model-locally).
  A different source revision or incomplete reconciliation can prevent
  verification.

## Upgrade and recover

Before replacing the package, finish modeling and close the assistant
sessions, MCP servers and Design Explorer processes that use this installation.
Activate the same environment. The installation source determines the update
procedure.

### Wheel installed by path

Set `CA_WHEEL` to the new file and [verify its SHA-256](#install-once).
Run the following commands from the user profile directory. Pip resolves
the wheel’s dependencies separately. After the dependency check succeeds,
refresh the registered assistant profiles.

```bat
cd /d "%USERPROFILE%"
set "PIP_CONFIG_FILE=NUL"
"%VIRTUAL_ENV%\Scripts\python.exe" -I -m pip --isolated install --only-binary=:all: "%CA_WHEEL%"
"%VIRTUAL_ENV%\Scripts\python.exe" -I -m pip check
"%VIRTUAL_ENV%\Scripts\python.exe" -I -m continuous_assurance setup --refresh
```

If files are in use or a wheel installation stopped partway through, close the
process holding the file. Restore the selected wheel and its dependencies,
then refresh the profiles. Continue after each command succeeds.

```bat
cd /d "%USERPROFILE%"
set "PIP_CONFIG_FILE=NUL"
"%VIRTUAL_ENV%\Scripts\python.exe" -I -m pip --isolated install --only-binary=:all: --force-reinstall --no-deps "%CA_WHEEL%"
"%VIRTUAL_ENV%\Scripts\python.exe" -I -m pip --isolated install --only-binary=:all: "%CA_WHEEL%"
"%VIRTUAL_ENV%\Scripts\python.exe" -I -m pip check
"%VIRTUAL_ENV%\Scripts\python.exe" -I -m continuous_assurance setup --refresh
```

### Package installed by name

Use `ca upgrade --check` to preview changes
and `ca upgrade` to apply them. Add `--version VERSION` to select a release.
Both commands use [pip’s configured package sources](install-toolkit.md#update-an-installation).
If the session used `PIP_CONFIG_FILE=NUL` for a manual installation, open a new Command
Prompt and reactivate the environment so pip can read its `pip.ini` again.

If a file is in use, close the process holding it. Run the printed repair
commands in PowerShell with the same pip settings, continuing only after
each succeeds. They use the environment’s absolute interpreter. If only a
profile refresh failed, correct the reported settings and run `ca setup --refresh`.
Run Doctor for the selected host and start a fresh assistant session.
