# Install the Continuous Assurance toolkit on Windows 11 x64

Use **Command Prompt** as an ordinary Windows user. Start with x64 CPython
3.11 or later, Git for Windows, a local NTFS directory and a Windows x64
wheel. To build a system model, also install Codex or Claude Code with
access to a language model and native subagents enabled.

## Install once

1. **Check the platform.** Start outside the Continuous Assurance checkout.
   Confirm that Python reports `win-amd64` and Git prints its Windows version.
   Create a dedicated environment for use across projects.

   ```bat
   cd /d "%USERPROFILE%"
   python -c "import sys, sysconfig; print(sys.version, sysconfig.get_platform())"
   git --version
   python -m venv "%USERPROFILE%\venvs\ca"
   call "%USERPROFILE%\venvs\ca\Scripts\activate.bat"
   ```

2. **Check the wheel.** Replace the example prerelease with the full path of
   the downloaded `-py3-none-win_amd64.whl` file. It includes OPA for validation.

   ```bat
   set "CA_WHEEL=%USERPROFILE%\Downloads\continuous_assurance-0.3.0rc3-py3-none-win_amd64.whl"
   "%SystemRoot%\System32\certutil.exe" -hashfile "%CA_WHEEL%" SHA256
   ```

   For a [published wheel](https://pypi.org/project/continuous-assurance/),
   select the version, open **Release files**, then **Details** for the exact
   filename. Compare the SHA-256 checksum. For an unpublished wheel, obtain the
   expected checksum from the maintainer independently of the download.
   Stop if the checksums differ.

3. **Install and verify.** Use the activated interpreter. The first `where ca`
   result should be the environment’s `Scripts\ca.exe`. Compare the installed
   release and source with the selected wheel.

   ```bat
   set "PIP_CONFIG_FILE=NUL"
   "%VIRTUAL_ENV%\Scripts\python.exe" -I -m pip --isolated install --only-binary=:all: "%CA_WHEEL%"
   "%VIRTUAL_ENV%\Scripts\python.exe" -I -m pip check
   where ca
   ca
   ca version
   ```

Repeat the `call` command in each new Command Prompt that needs `ca`.
To browse an existing model without an assistant, go to
[opening a shared model](#open-a-shared-system-model).

## Connect an assistant

Put the assistant CLI on `PATH`. In the activated Command Prompt, choose one
block. The examples use dedicated profiles because even a disabled standalone
Continuous Assurance plugin conflicts with Continuous Assurance MCP. Omit the
`set` line to use an existing profile free of that conflict. Both hosts can
share the runtime.

1. **Codex**

   ```bat
   set "CODEX_HOME=%USERPROFILE%\ca-test\codex"
   ca setup --assistant codex
   ca modeler doctor --assistant codex
   ```

2. **Claude Code**

   ```bat
   set "CLAUDE_CONFIG_DIR=%USERPROFILE%\ca-test\claude"
   ca setup --assistant claude
   ca modeler doctor --assistant claude
   ```

`set` applies to this Command Prompt and programs started from it. In a new
window, repeat the matching `set` command before running Doctor or starting
the assistant. Changing windows does not require another setup.

Doctor checks the installed wheel, bundled OPA, native plugin, four skills and MCP launcher.
The registration stores the environment's
full Python path, so the assistant can start MCP from an ordinary shell without
activating the environment.

If setup was interrupted, close sessions using that profile and rerun the same
setup command. It checks the native installation before retrying. Use the
assistant’s plugin manager to disable or remove Continuous Assurance MCP.

## Choose a source repository

### Use an existing repository

Use a clean checkout that preserves committed
bytes. Run `git ls-files --eol` in the project directory. An entry with
`i/lf w/crlf` means Git converted that file's line endings on checkout. Even
when `git status` is clean, the modeler will reject that checkout as a baseline.
To keep existing work intact, clone into a new directory with conversion
disabled before the first checkout. Substitute the repository URL.

```bat
git clone --config core.autocrlf=false https://example.org/team/project.git "%USERPROFILE%\Projects\ca-model"
cd /d "%USERPROFILE%\Projects\ca-model"
git ls-files --eol
```

Check the index and working-tree endings again because the repository's
`.gitattributes` can also request conversion. Changing `core.autocrlf` in an
existing checkout leaves files already on disk as they are.

### Try a disposable repository

Start in a new directory and make one commit. Git
needs an author name and email for this step.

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

Launch `codex` or `claude` in the chosen source directory with the selected profile.
Follow [Build the first graph](build-and-maintain-a-design-graph.md#build-the-first-graph)
to request construction and reconciliation. Before granting access, check
the source worktree and registered model directory.

## Check the result

From the project directory in an activated Command Prompt, run these commands.

```bat
git rev-parse HEAD
ca modeler lifecycle progress --source-root "%CD%"
ca validate-model --source-root "%CD%" --format json
ca browse
```

Progress should report `complete` and give the commit printed by Git as the
baseline. Validation should report `pass` with `complete` coverage. Browse opens
the model in the default browser.

See [Inspect a connection](build-and-maintain-a-design-graph.md#inspect-a-connection)
to check a claim against source. For diagrams, follow the
[Mermaid CLI setup](../../apps/design-explorer/operations.md#render-diagrams).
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
Run the progress command and compare its
baseline to the new commit. Ask for maintenance once more without changing
the source. The assistant should report the same baseline and account for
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

`verify-local` reruns the checks, keeps the model records intact, and writes
receipts under `%USERPROFILE%\.continuous-assurance\state\validation\<clone_id>` by default.
A true `baseline_verified` result means the recorded baseline can be used for
maintenance here. If it is false, inspect the reported source and lifecycle
conditions. A different revision or incomplete reconciliation can prevent
baseline verification. You can inspect this clone’s active model with
`ca modeler workspace locate`. See the
[lifecycle operations](../../apps/agent-tools/model-lifecycle-operations.md#verify-an-imported-model-locally).

## Upgrade and recover

Finish modeling work and close running assistant sessions, MCP servers, and
Browse processes that use this installation. Activate the same environment.
For a wheel installed by path, set `CA_WHEEL` to the new file and
[verify its SHA-256](#install-once) before running pip. Run the commands below
from the user profile with the activated environment's interpreter. Pip
resolves the wheel's dependencies separately.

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

For a package installed by name, use `ca upgrade --check` to preview changes
and `ca upgrade` to apply them. Use `--version VERSION` to select a release.
Both commands use [pip’s configured package sources](install-toolkit.md#update-an-installation).
If the session used `PIP_CONFIG_FILE=NUL` for a manual installation, open a new Command
Prompt and reactivate the environment so pip can read its `pip.ini` again.

If a file is in use, close the process holding it. Run the printed repair
commands in PowerShell with the same pip settings, continuing only after
each succeeds. They use the environment’s absolute interpreter. If only a
profile refresh failed, correct the reported settings and run `ca setup --refresh`.
Run Doctor for the selected host and start a fresh assistant session.
