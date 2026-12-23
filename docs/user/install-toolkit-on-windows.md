# Use Design Graph on Windows 11 x64

Use a dedicated environment and assistant profile to test a supplied wheel.

You need x64 CPython 3.11 or later, Git for Windows, a local NTFS directory, and
a Windows x64 Continuous Assurance wheel. To create a model, you also need a
working Codex or Claude Code installation with model access and sub-agents
enabled. Run these commands in Command Prompt as your ordinary Windows user.

## Install once

Start outside the Continuous Assurance checkout. This example keeps the runtime
in your user profile so every project and assistant session can use the same
installation. Check that Python reports `win-amd64` and that Git prints its
Windows version.

```bat
cd /d "%USERPROFILE%"
python -c "import sys, sysconfig; print(sys.version, sysconfig.get_platform())"
git --version
python -m venv "%USERPROFILE%\venvs\ca-dev"
call "%USERPROFILE%\venvs\ca-dev\Scripts\activate.bat"
```

Set `CA_WHEEL` to the full path of your downloaded wheel, replacing the example
filename with yours. It must end in `-py3-none-win_amd64.whl`. The wheel includes
the OPA executable used for model validation.

```bat
set "CA_WHEEL=%USERPROFILE%\Downloads\continuous_assurance-0.3.0rc1-py3-none-win_amd64.whl"
"%SystemRoot%\System32\certutil.exe" -hashfile "%CA_WHEEL%" SHA256
```

Compare the SHA-256 printed by `certutil` with the expected checksum for that file.

1. **Wheel supplied before publication.** Obtain the expected SHA-256 for that
   filename from the maintainer independently of the wheel download.
2. **Published wheel.** Select the matching version on
   [PyPI](https://pypi.org/project/continuous-assurance/). Under **Release files**,
   open **Details** for the exact wheel filename and use its **SHA-256 checksum**.

Run the installation commands only if the checksums match.

```bat
set "PIP_CONFIG_FILE=NUL"
"%VIRTUAL_ENV%\Scripts\python.exe" -I -m pip --isolated install --only-binary=:all: "%CA_WHEEL%"
"%VIRTUAL_ENV%\Scripts\python.exe" -I -m pip check
where ca
ca
ca version
```

The first `where ca` result should be the environment's `Scripts\ca.exe`.
`ca` prints the available starting points and `ca version` identifies the
installed release and its source. In each new Command Prompt where you want to
use `ca`, repeat the activation command.

## Connect your assistant

Put your assistant CLI on `PATH`. In the activated Command Prompt, run
the block for your host to select a test profile, install the plugin and
run Doctor. Both hosts can share a Python environment. Use a dedicated
profile because even a disabled public plugin conflicts with Continuous
Assurance MCP in the same profile.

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

## Build a model and maintain it

To model your own repository, use a clean checkout that preserves committed
bytes. Run `git ls-files --eol` in the project directory. An entry with
`i/lf w/crlf` means Git converted that file's line endings on checkout. Even
when `git status` is clean, the modeler will reject that checkout as a baseline.
To keep existing work intact, clone into a new directory with conversion
disabled before the first checkout. Substitute your repository's URL.

```bat
git clone --config core.autocrlf=false https://example.org/team/project.git "%USERPROFILE%\Projects\ca-model"
cd /d "%USERPROFILE%\Projects\ca-model"
git ls-files --eol
```

Check the index and working-tree endings again because the repository's
`.gitattributes` can also request conversion. Changing `core.autocrlf` in an
existing checkout leaves files already on disk as they are.

For a disposable example, start in a new directory and make one commit. Git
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

In the Command Prompt with your test profile selected, start a fresh
`codex` or `claude` session in this directory. Select
`$design-graph` in Codex or `/design-graph` in Claude Code and ask it to
build the model.

> Build a Design Graph for this repository at the current commit. Complete
> construction and reconcile all four groups.

When the assistant finishes, check the result in an activated Command Prompt
in the project directory.

```bat
git rev-parse HEAD
ca modeler lifecycle progress --source-root "%CD%"
ca validate-model --source-root "%CD%" --format json
ca browse
```

Progress should report `complete` and give the commit printed by Git as the
baseline. Validation should report `pass` with `complete` coverage. Browse opens
the model in your default browser. For diagrams, follow the
[Mermaid CLI setup for Design Explorer](../../apps/design-explorer/operations.md#render-diagrams).
Press Ctrl+C in Command Prompt to stop the server. To query the model through
your assistant, ask it to use the Continuous Assurance MCP server to explain
how this project greets the user. If prompted, grant access to the source worktree
and the registered model directory.

Change the example's behavior and commit it.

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

## Open a model copied from another checkout

Keep the model files outside the source checkout. From a checkout of the same source
revision, run `ca associate-model "C:\path\to\model"`. The model carries its author's validation record. Browse and MCP
can show that record before you verify it. Ordinary browsing leaves the local
receipt store alone.

With the checkout and model stable and no other model writers, run the
following commands from the receiving checkout.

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
from your user profile with the activated environment's interpreter. Pip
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
If you set `PIP_CONFIG_FILE=NUL` for a manual installation, open a new Command
Prompt and reactivate the environment so pip can read its `pip.ini` again.

If a file is in use, close the process holding it. Run the printed repair
commands in PowerShell with the same pip settings, continuing only after
each succeeds. They use the environment’s absolute interpreter. If only a
profile refresh failed, correct the reported settings and run `ca setup --refresh`.
Run Doctor for the host you use and start a fresh assistant session.
