# Install the Continuous Assurance Toolkit on Windows 11 x64

## Contents

1. **[Install the toolkit](#1-install-the-toolkit)**
   - [1.1. Install from PyPI](#11-install-from-pypi)
   - [1.2. Install a downloaded wheel](#12-install-a-downloaded-wheel)
2. **[Activate the environment and check the version](#2-activate-the-environment-and-check-the-version)**
3. **[Connect Codex or Claude Code](#3-connect-codex-or-claude-code)**
   - [3.1. Set up the plugin for your coding assistant](#31-set-up-the-plugin-for-your-coding-assistant)
   - [3.2. Choose a profile or resolve a conflict](#32-choose-a-profile-or-resolve-a-conflict)
   - [3.3. Skills included with the plugin](#33-skills-included-with-the-plugin)
4. **[Update an installation](#4-update-an-installation)**
   - [4.1. Update a PyPI installation](#41-update-a-pypi-installation)
   - [4.2. Update from a downloaded wheel](#42-update-from-a-downloaded-wheel)
   - [4.3. Check the result](#43-check-the-result)
5. **[Troubleshoot installation and updates](#5-troubleshoot-installation-and-updates)**
   - [5.1. Installation or setup failed](#51-installation-or-setup-failed)
   - [5.2. Upgrade stopped during installation](#52-upgrade-stopped-during-installation)

<a name="install-once"></a>

## 1. Install the toolkit

Use **Command Prompt** with an ordinary user account, x64 CPython 3.11 or
later, Git for Windows and a local NTFS directory. Start outside the
toolkit checkout. Check that Python reports `win-amd64` and Git reports
its Windows version.

```bat
cd /d "%USERPROFILE%"
python -c "import sys, sysconfig; print(sys.version, sysconfig.get_platform())"
git --version
```

Create a virtual environment for the toolkit and activate it. The examples
use `%USERPROFILE%\venvs\ca`. You can choose another directory and use
that path throughout the guide.

```bat
python -m venv "%USERPROFILE%\venvs\ca"
call "%USERPROFILE%\venvs\ca\Scripts\activate.bat"
```

Choose one installation method. Install a published release from PyPI
or [verify and install a downloaded wheel](#12-install-a-downloaded-wheel).

### 1.1. Install from PyPI

1. **Default installation.** Install the latest compatible stable release.

   ```bat
   "%VIRTUAL_ENV%\Scripts\python.exe" -I -m pip --isolated install --only-binary=:all: continuous-assurance
   ```

2. **Specific release.** Choose a [published version](https://pypi.org/project/continuous-assurance/#history).
   This example installs the `0.3.0rc3` prerelease.

   ```bat
   "%VIRTUAL_ENV%\Scripts\python.exe" -I -m pip --isolated install --only-binary=:all: continuous-assurance==0.3.0rc3
   ```

Next, [check the installation](#2-activate-the-environment-and-check-the-version).

### 1.2. Install a downloaded wheel

Set `CA_WHEEL` to the full path of the downloaded `-py3-none-win_amd64.whl`
file and calculate its SHA-256 checksum.

```bat
set "CA_WHEEL=%USERPROFILE%\Downloads\continuous_assurance-0.3.0rc3-py3-none-win_amd64.whl"
"%SystemRoot%\System32\certutil.exe" -hashfile "%CA_WHEEL%" SHA256
```

For a [published wheel](https://pypi.org/project/continuous-assurance/),
select the version, open **Release files**, then **Details** for the exact
filename. Compare the SHA-256 checksum. For an unpublished wheel, obtain the
expected checksum from the maintainer independently of the download.
Stop if the checksums differ.

Once the checksums match, install the verified wheel. Pip resolves the
dependencies separately.

```bat
set "PIP_CONFIG_FILE=NUL"
"%VIRTUAL_ENV%\Scripts\python.exe" -I -m pip --isolated install --only-binary=:all: "%CA_WHEEL%"
```

<a name="activate-the-toolkit-environment"></a>

## 2. Activate the environment and check the version

In each new Command Prompt, activate the environment before running `ca`.
Skip this command if the environment is already active.

```bat
call "%USERPROFILE%\venvs\ca\Scripts\activate.bat"
```

Check the dependencies, the location of `ca` and the installed version.

```bat
"%VIRTUAL_ENV%\Scripts\python.exe" -I -m pip check
where ca
ca version
```

Pip should report no broken requirements. The first `where ca` result
should be the environment’s `Scripts\ca.exe`. Compare the package version
with the release you selected.

<a name="connect-an-assistant"></a>

## 3. Connect Codex or Claude Code

The **Continuous Assurance MCP** plugin adds four skills to your coding
assistant. Codex and Claude Code can share one toolkit installation. Make
sure the assistant’s command is on `PATH` and set up the plugin once per
profile.

<a name="open-a-shared-system-model"></a>

To browse a model without an assistant, [associate your team’s model with the clone](https://github.com/hirendra-rathor/continuous-assurance/blob/main/docs/user/manage-system-model-workspaces.md#associate-a-shared-model).

### 3.1. Set up the plugin for your coding assistant

For your usual profile, run the two commands for your assistant in the
activated environment. If you prefer a separate profile or already use
the standalone **Continuous Assurance** plugin, use the
[dedicated profile commands](#32-choose-a-profile-or-resolve-a-conflict) instead.

| Assistant | Setup | Check |
| --- | --- | --- |
| Codex | `ca setup --assistant codex` | `ca modeler doctor --assistant codex` |
| Claude Code | `ca setup --assistant claude` | `ca modeler doctor --assistant claude` |

**Setup output.** This example shows a first installation in Codex.
For Claude Code, look for `Setup complete for Claude Code.`

```text
Checking installed plugins in Codex...
Registering the Continuous Assurance marketplace in Codex...
Installing Continuous Assurance MCP in Codex...
Verifying the installed plugin in Codex...
Setup complete for Codex.

Continuous Assurance MCP is enabled in Codex. The plugin supplies four Design
Graph skills and the MCP server.

Start a new Codex session in your project, then ask:
  "Create a Design Graph for this project."
```

**Doctor output.** Compare the package version with `ca --version` and
look for `OK` beside each check.

```text
Configuration checks passed for Codex.

  Package version ................. 0.3.0rc4
  Required tools ........................ OK
  Native plugin ......................... OK
  Design Graph skills ................... OK
  MCP server configuration .............. OK
```

If a check reports `NEEDS ATTENTION`, follow the diagnostic and run
Doctor again in the same profile. Once the checks pass, start a fresh
assistant session in your project.

<a name="verify-the-assistant-profile"></a>

### 3.2. Choose a profile or resolve a conflict

To keep the toolkit separate from your usual assistant settings, run the
commands for your assistant in the activated Command Prompt.

**Codex**

```bat
set "CODEX_HOME=%USERPROFILE%\ca-profiles\codex"
ca setup --assistant codex
ca modeler doctor --assistant codex
```

**Claude Code**

```bat
set "CLAUDE_CONFIG_DIR=%USERPROFILE%\ca-profiles\claude"
ca setup --assistant claude
ca modeler doctor --assistant claude
```

Start the assistant in the same window. In a new Command Prompt, repeat
the `set` command before running Doctor or starting the assistant.

- **Standalone plugin already installed.** Use a dedicated profile or
  uninstall the standalone plugin. Disabling it leaves the conflict in place.
- **Marketplace conflict.** If the marketplace ID already points to a
  different location, correct that registration before repeating setup.
  A managed device may require administrator approval.

### 3.3. Skills included with the plugin

| Skill | When to use it |
| --- | --- |
| **Design Graph** (`design-graph`) | Build, reconcile, maintain or independently review a system model. |
| **Design Proposal** (`design-proposal`) | Prepare or revise a proposed change against the design, implementation and tests. |
| **Explore Design** (`explore-design`) | Investigate behavior and change impact using the graph and source evidence. |
| **Trace Modeling** (`trace-modeling`) | Explain a modeling run in an HTML walkthrough using its execution records. |

<a name="choose-a-source-repository"></a>

<a name="check-the-result"></a>

To try the plugin, [build your first graph](https://github.com/hirendra-rathor/continuous-assurance/blob/main/docs/user/build-and-maintain-a-design-graph.md#build-the-first-graph)
or [practice in a disposable repository](https://github.com/hirendra-rathor/continuous-assurance/blob/main/docs/user/build-and-maintain-a-design-graph.md#try-a-disposable-repository).
You can also [check an existing build](https://github.com/hirendra-rathor/continuous-assurance/blob/main/docs/user/build-and-maintain-a-design-graph.md#check-the-result).

<a name="upgrade-and-recover"></a>

## 4. Update an installation

[Activate the environment](#2-activate-the-environment-and-check-the-version)
and run `ca version` to confirm which installation you are about to change.
Choose the procedure that matches how you installed the toolkit. Before
applying an update, finish modeling and close any assistant sessions, MCP
servers and Design Explorer processes that use this environment.

<a name="package-installed-by-name"></a>

### 4.1. Update a PyPI installation

The `ca upgrade` command uses [pip’s configured package sources](https://pip.pypa.io/en/stable/topics/configuration/).
If you previously set `PIP_CONFIG_FILE=NUL`, open a new Command Prompt
and reactivate the environment so pip can read `pip.ini`.

To select a particular release, add `--version VERSION` to both the
preview and the upgrade. The examples show a Codex installation with
illustrative version numbers.

1. **Preview the changes.** Run `ca upgrade --check` to see what would
   change without updating the installation.

   ```text
   Package version: 0.3.0rc4
   Checking the package sources configured for pip.
   Would install continuous-assurance 0.3.0.
   ```

   Check the proposed version and any dependency changes.
   If everything is up to date, no package update is needed.

2. **Apply the upgrade.** Run `ca upgrade` to install the proposed update.

   ```text
   Package version: 0.3.0rc4
   Checking the package sources configured for pip.

   Updated package: 0.3.0rc4 to 0.3.0.

   Continuous Assurance MCP plugin:
     Codex .......................... REFRESHED

   Start a new session in your assistant to use the updated setup.
   ```

<a name="wheel-installed-by-path"></a>

### 4.2. Update from a downloaded wheel

Set `CA_WHEEL` to the new file and [verify its SHA-256](#12-install-a-downloaded-wheel).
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

### 4.3. Check the result

Run `ca --version` and compare it with the preview or the selected wheel.
For a configured assistant, `REFRESHED` means the profile changed and
`CURRENT` means it was already up to date. [Run Doctor](#31-set-up-the-plugin-for-your-coding-assistant)
for each profile, then start a new assistant session. If a refresh failed,
[repair that profile](#51-installation-or-setup-failed) without reinstalling
the package.

## 5. Troubleshoot installation and updates

### 5.1. Installation or setup failed

- **Wrong Python or toolkit.** Check `win-amd64`, activate the intended
  environment and repeat `where ca`. Resolve any errors from `pip check`
  before setting up an assistant.
- **Assistant command unavailable.** Check that `codex` or `claude` is on
  `PATH` in the same Command Prompt.
- **Interrupted setup.** Close sessions using the profile and repeat its
  setup command. Setup checks the existing installation before retrying.
- **Profile refresh failed.** Correct the reported settings, then run
  `ca setup --refresh` and repeat Doctor.

### 5.2. Upgrade stopped during installation

If a file is in use, close the process holding it. Choose the recovery
procedure for your installation and stop if a command fails.

**PyPI installation.** Run the repair commands printed by `ca upgrade` in
**PowerShell** with the same pip settings and working directory. The commands
use the environment’s full interpreter path.

**Downloaded wheel.** In Command Prompt, set `CA_WHEEL` to the
[verified wheel](#12-install-a-downloaded-wheel). Restore the package and
its dependencies, check the installation and refresh the profiles.

```bat
cd /d "%USERPROFILE%"
set "PIP_CONFIG_FILE=NUL"
"%VIRTUAL_ENV%\Scripts\python.exe" -I -m pip --isolated install --only-binary=:all: --force-reinstall --no-deps "%CA_WHEEL%"
"%VIRTUAL_ENV%\Scripts\python.exe" -I -m pip --isolated install --only-binary=:all: "%CA_WHEEL%"
"%VIRTUAL_ENV%\Scripts\python.exe" -I -m pip check
"%VIRTUAL_ENV%\Scripts\python.exe" -I -m continuous_assurance setup --refresh
```
