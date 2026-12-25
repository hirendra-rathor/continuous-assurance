# Install the Continuous Assurance Toolkit on macOS and Linux

## Contents

1. **[Install on macOS or Linux](#1-install-on-macos-or-linux)**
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

<a name="install-on-macos-or-linux"></a>

## 1. Install on macOS or Linux

Use Python 3.11 or later with `venv` and `ensurepip`. Debian and Ubuntu
may require `python3-venv`. Both Intel and Apple silicon Macs require
macOS 15 or later.

Choose PyPI for a published release or GitHub for the development version.

<a name="install-from-pypi"></a>

### 1.1. Install from PyPI

1. **Default installation.** Run the installer to get the latest compatible
   stable release.

   ```sh
   curl -fsSL https://raw.githubusercontent.com/hirendra-rathor/continuous-assurance/main/install.sh | sh
   ```

   The installer uses `python3` to create a virtual environment in
   `~/.virtualenvs/continuous-assurance`.

2. **Custom installation.** You can choose a different release, change the
   environment or do both. Set any environment variables before running the
   installer.

   - **Install an earlier release or a prerelease.** Find the version number
     in the [PyPI release history](https://pypi.org/project/continuous-assurance/#history)
     and pass it to the installer with `--version`. This example installs
     `0.3.0rc3`.

     ```sh
     curl -fsSL https://raw.githubusercontent.com/hirendra-rathor/continuous-assurance/main/install.sh | sh -s -- --version 0.3.0rc3
     ```

   - **Choose the environment.** Set `CA_RUNTIME` to the directory where
     you want the installer to create the Python virtual environment.
     For example, to use `~/envs/ca`, run this command before installing.

     ```sh
     export CA_RUNTIME="$HOME/envs/ca"
     ```

     To choose the Python interpreter, run `export CA_PYTHON=/path/to/python3`
     with the actual path to the executable. Run the installer in the same
     terminal.

To review the installer before running it, download `install.sh` into an
empty directory.

```sh
curl -fsSL https://raw.githubusercontent.com/hirendra-rathor/continuous-assurance/main/install.sh -o install.sh
```

After installation, [activate the environment and check the version](#2-activate-the-environment-and-check-the-version).

<a name="install-from-github"></a>

### 1.2. Install from GitHub

Use Git to install the development version from
`git+https://github.com/hirendra-rathor/continuous-assurance.git@main`.
This example keeps it in a separate environment.

```sh
export CA_RUNTIME="$HOME/envs/ca-dev"
curl -fsSL https://raw.githubusercontent.com/hirendra-rathor/continuous-assurance/main/install.sh | sh -s -- --dev
```

<a name="activate-the-toolkit-environment"></a>

## 2. Activate the environment and check the version

Activate the environment after installation and in each new terminal
where you plan to run `ca`. Use the command printed by the installer or
the one below. If you chose a custom directory, set `CA_RUNTIME` to that
path first.

```sh
. "${CA_RUNTIME:-$HOME/.virtualenvs/continuous-assurance}/bin/activate"
```

Run `ca version` to confirm the release. For a GitHub installation, check
the repository and commit as well. Use `ca --version` for the release
number alone.

<a name="continuous-assurance-mcp-skills"></a>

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

### 3.2. Choose a profile or resolve a conflict

- **Dedicated profile.** In the activated environment, run the commands
  for your assistant. Each example creates a separate profile under
  `~/ca-profiles`.

  **Codex**

  ```sh
  export CODEX_HOME="$HOME/ca-profiles/codex"
  ca setup --assistant codex
  ca modeler doctor --assistant codex
  ```

  **Claude Code**

  ```sh
  export CLAUDE_CONFIG_DIR="$HOME/ca-profiles/claude"
  ca setup --assistant claude
  ca modeler doctor --assistant claude
  ```

  Start the assistant in the same terminal. In each new terminal, repeat
  the `export` command before running Doctor or starting the assistant.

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

<a name="update-an-installation"></a>

## 4. Update an installation

[Activate the environment](#2-activate-the-environment-and-check-the-version)
you want to update. Run `ca version` and check the `Package` and `Installation`
lines to confirm which copy you’re about to change.

### 4.1. Choose an update command

| Goal | Command |
| --- | --- |
| Update from PyPI or GitHub, whichever you used to install the toolkit | `ca upgrade` |
| Select a published release, including an earlier version, or switch from GitHub to a release | `ca upgrade --version VERSION` |
| Switch to the latest commit on GitHub’s `main` branch | `ca upgrade --dev` |

If the `Installation` line says `Package (source not recorded)`, `ca upgrade`
checks [pip’s configured package sources](https://pip.pypa.io/en/stable/topics/configuration/).
If it says `GitHub`, `ca upgrade` follows `main`.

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

<a name="recover-an-installation"></a>

## 5. Troubleshoot installation and updates

<a name="installation-or-setup-failed"></a>

### 5.1. Installation or setup failed

- **Interrupted installation.** Correct the reported problem and rerun
  the installer with the original destination and release options. To
  see detailed output, add `--verbose`. For example, to retry the default
  installation, run the following command.

  ```sh
  curl -fsSL https://raw.githubusercontent.com/hirendra-rathor/continuous-assurance/main/install.sh | sh -s -- --verbose
  ```

- **Unusable environment.** Choose another destination if the existing
  directory is not a virtual environment or contains an editable installation.
  If `bin/activate` is missing, restore it or select a fresh environment.
- **Missing base Python.** Restore the interpreter, or move the old
  environment aside and recreate it with the same `CA_RUNTIME` and a
  supported `CA_PYTHON`. Reinstall other required packages before setting
  up each profile again.
- **Assistant command unavailable.** Make sure your assistant’s command-line
  program is on `PATH` in the terminal where you run `ca setup`.
- **Profile setup or refresh failed.** A failed refresh leaves the updated
  package in place. Check the profile named in the error, correct the cause
  and repeat only the suggested setup command or `ca setup --refresh`.

<a name="upgrade-stopped-during-pip-installation"></a>

### 5.2. Upgrade stopped during pip installation

The environment may contain a partial update. The reported log identifies
where pip stopped. For more detail, `ca upgrade --verbose` includes installer
output. Both upgrade logs and pip output omit URLs.

Preserve the working directory, pip settings and any temporary development
repair script. The printed repair commands retain the selected interpreter
and version or commit. Run them in order and stop if a command fails.
Cancellation returns `130`. Other failures return a nonzero status.
