# Install the Continuous Assurance Toolkit on Windows 11 x64

## Contents

1. **[Install on Windows](#1-install-on-windows)**
   - [1.1. Install from PyPI](#11-install-from-pypi)
   - [1.2. Install from GitHub](#12-install-from-github)
2. **[Activate the environment and check the version](#2-activate-the-environment-and-check-the-version)**
3. **[Connect Codex or Claude Code](#3-connect-codex-or-claude-code)**
   - [3.1. Set up the plugin for your coding assistant](#31-set-up-the-plugin-for-your-coding-assistant)
   - [3.2. Choose a profile or resolve a conflict](#32-choose-a-profile-or-resolve-a-conflict)
   - [3.3. Skills included with the plugin](#33-skills-included-with-the-plugin)
4. **[Update an installation](#4-update-an-installation)**
   - [4.1. Choose an update command](#41-choose-an-update-command)
   - [4.2. Preview and apply the upgrade](#42-preview-and-apply-the-upgrade)
   - [4.3. Check the result](#43-check-the-result)
5. **[Troubleshoot installation and updates](#5-troubleshoot-installation-and-updates)**
   - [5.1. Installation or setup failed](#51-installation-or-setup-failed)
   - [5.2. Upgrade stopped during pip installation](#52-upgrade-stopped-during-pip-installation)

<a name="install-once"></a>

## 1. Install on Windows

Open **Command Prompt** with an ordinary user account. Use a local NTFS
directory outside the toolkit checkout. Check your Python and Git versions.

```bat
cd /d "%USERPROFILE%"
python -c "import sys, sysconfig; print(sys.version, sysconfig.get_platform())"
git --version
```

You’ll need the x64 build of CPython 3.11 or later and Git for Windows.
Python identifies its Windows x64 build as `win-amd64`.

Create a virtual environment for the toolkit and activate it. The examples
use `%USERPROFILE%\venvs\ca`. You can choose another directory and use
that path throughout the guide.

```bat
python -m venv "%USERPROFILE%\venvs\ca"
call "%USERPROFILE%\venvs\ca\Scripts\activate.bat"
```

Choose PyPI for a published release or GitHub for the development version.

### 1.1. Install from PyPI

1. **Default installation.** Install the latest compatible stable release.

   ```bat
   "%VIRTUAL_ENV%\Scripts\python.exe" -I -m pip --isolated install --only-binary=:all: continuous-assurance
   ```

2. **Install an earlier release or a prerelease.** Find the version number
   in the [PyPI release history](https://pypi.org/project/continuous-assurance/#history)
   and replace `0.3.0rc3` in this command with that number.

   ```bat
   "%VIRTUAL_ENV%\Scripts\python.exe" -I -m pip --isolated install --only-binary=:all: continuous-assurance==0.3.0rc3
   ```

After installation, [check the installed version](#2-activate-the-environment-and-check-the-version).

### 1.2. Install from GitHub

To install the development version from GitHub’s `main` branch, run this
command in the [new virtual environment](#1-install-on-windows).

```bat
"%VIRTUAL_ENV%\Scripts\python.exe" -I -m pip --isolated install git+https://github.com/hirendra-rathor/continuous-assurance.git@main
```

<a name="activate-the-toolkit-environment"></a>

## 2. Activate the environment and check the version

In each new Command Prompt, activate the environment before running `ca`.
Skip this command if the environment is already active.

```bat
call "%USERPROFILE%\venvs\ca\Scripts\activate.bat"
```

Check the dependencies and the installed version.

```bat
"%VIRTUAL_ENV%\Scripts\python.exe" -I -m pip check
ca version
```

Resolve any errors from `pip check` before setting up an assistant.
Check the release number on the `Package` line. For a GitHub installation,
check the repository and commit as well. Use `ca --version` for the release
number alone.

<a name="connect-an-assistant"></a>

## 3. Connect Codex or Claude Code

The **Continuous Assurance MCP** plugin adds four skills to your coding
assistant. You can use the same toolkit installation for Codex and Claude
Code. Set up each assistant once per profile.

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

- **Dedicated profile.** In the activated environment, run the commands
  for your assistant. Each example creates a separate profile under
  `%USERPROFILE%\ca-profiles`.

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

- **Standalone plugin already installed.** Use a separate profile or
  uninstall the standalone plugin first. Disabling it leaves the conflict
  in place. Its GitHub marketplace can remain registered.
- **Marketplace conflict.** If the local marketplace ID already points
  to another source, correct that registration before setup. On a managed
  device, you may need administrator approval for the local marketplace
  and Python launcher.

### 3.3. Skills included with the plugin

| Skill | When to use it |
| --- | --- |
| **Design Graph** (`design-graph`) | Build, reconcile, maintain or independently review a system model. |
| **Design Proposal** (`design-proposal`) | Prepare or revise a proposed change against the design, implementation and tests. |
| **Explore Design** (`explore-design`) | Investigate behavior and change impact using the graph and source evidence. |
| **Trace Modeling** (`trace-modeling`) | Explain a modeling run in an HTML walkthrough using its execution records. |

<a name="upgrade-and-recover"></a>

## 4. Update an installation

[Activate the environment](#2-activate-the-environment-and-check-the-version)
you want to update. Run `ca version` and check the `Package` and `Installation`
lines to confirm which copy you’re about to change.

<a name="package-installed-by-name"></a>

### 4.1. Choose an update command

| Goal | Command |
| --- | --- |
| Update from PyPI or GitHub, whichever you used to install the toolkit | `ca upgrade` |
| Select a published release, including an earlier version, or switch from GitHub to a release | `ca upgrade --version VERSION` |
| Switch to the latest commit on GitHub’s `main` branch | `ca upgrade --dev` |

### 4.2. Preview and apply the upgrade

The examples show a release upgrade for a Codex user. The version numbers
are illustrative.

1. **Preview the changes.** Add `--check` to the command you chose. For
   example, `ca upgrade --check` shows what would change without updating
   the installation.

   ```text
   Package version: 0.3.0rc4
   Checking the package sources configured for pip.
   Would install continuous-assurance 0.3.0.
   ```

   Check the proposed version or Git commit and any dependency changes.
   If everything is up to date, no package update is needed.

2. **Apply the upgrade.** Finish modeling and close assistant sessions,
   servers and other commands that use this environment. To install the
   proposed update, repeat the command without `--check`. In this example,
   run `ca upgrade`.

   ```text
   Package version: 0.3.0rc4
   Checking the package sources configured for pip.

   Updated package: 0.3.0rc4 to 0.3.0.

   Continuous Assurance MCP plugin:
     Codex .......................... REFRESHED

   Start a new session in your assistant to use the updated setup.
   ```

### 4.3. Check the result

Run `ca --version` and compare it with the preview. For a GitHub update,
use `ca version` to check the commit.

For each configured assistant, `REFRESHED` means the upgrade updated the
profile and `CURRENT` means it was already up to date.
[Run Doctor](#31-set-up-the-plugin-for-your-coding-assistant) and start
a fresh session. If a [profile refresh failed](#51-installation-or-setup-failed),
you can repair it without reinstalling the toolkit.

Disabled plugins stay disabled and uninstalled plugins stay uninstalled.
After enabling a previously disabled Codex plugin, run `ca setup --refresh`.

## 5. Troubleshoot installation and updates

### 5.1. Installation or setup failed

- **Unsupported Python build.** [Check your Python version and architecture](#1-install-on-windows).
  If you’re using an older version or a different architecture, create a
  new environment with the x64 build of CPython 3.11 or later.
- **Unexpected toolkit version.** [Activate the environment](#2-activate-the-environment-and-check-the-version)
  where you installed the toolkit and run `ca version` again.
- **Assistant command unavailable.** Check that `codex` or `claude` is on
  `PATH` in the same Command Prompt.
- **Interrupted setup.** Close sessions using the profile and repeat its
  setup command. Setup checks the existing installation before retrying.
- **Profile refresh failed.** Correct the reported settings, then run
  `ca setup --refresh` and repeat Doctor.

### 5.2. Upgrade stopped during pip installation

If a file is in use, close the process holding it.

On Windows, `ca upgrade` prints repair commands in PowerShell syntax.
To run them, enter `powershell -NoProfile` in the same Command Prompt.
This keeps the working directory and environment settings. Leave any
temporary repair script in place and run the printed commands in order.
Stop if a command fails. When you’re done, enter `exit` to return to
Command Prompt.
