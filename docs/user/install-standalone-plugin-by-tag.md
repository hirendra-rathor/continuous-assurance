# Install the standalone Continuous Assurance plugin by tag

## Contents

1. **[Choose a release and check your profile](#1-choose-a-release-and-check-your-profile)**
2. **[Install the plugin](#2-install-the-plugin)**
   - [2.1. Claude Code](#21-claude-code)
   - [2.2. Codex](#22-codex)
3. **[Check the installation](#3-check-the-installation)**
4. **[Change the installed version](#4-change-the-installed-version)**

## 1. Choose a release and check your profile

Use a Git tag to install a specific release of the standalone plugin.
For the latest skills, [install from `main`](../../README.md#install-and-update-the-skills).

The standalone plugin includes **Design Proposal** and **Explore Design**.
It does not include **Design Graph** or **Trace Modeling**.

1. **Select the release.** Copy `skills-plugin-v<version>` from the
   [GitHub release](https://github.com/hirendra-rathor/continuous-assurance/releases).
2. **Check the active profile.** If you’ve already installed the
   [standalone plugin](#change-the-installed-version) or **Continuous Assurance MCP**
   in this profile, uninstall it first.

## 2. Install the plugin

Run the command for your assistant. Replace `TAG_NAME` with the full
release tag you selected.

<a name="claude-code"></a>

### 2.1. Claude Code

This command requires [Claude Code 2.1.292 or later](https://code.claude.com/docs/en/plugins/install#add-and-install-from-your-shell).

```sh
claude plugin install continuous-assurance --marketplace "hirendra-rathor/continuous-assurance#TAG_NAME"
```

<a name="codex"></a>

### 2.2. Codex

```sh
codex plugin marketplace add hirendra-rathor/continuous-assurance --ref TAG_NAME && codex plugin add continuous-assurance@continuous-assurance-plugins
```

<a name="check-the-installation"></a>

## 3. Check the installation

Start a new project session and [look for both skills](../../README.md#using-the-skills).
Both entries should have the `continuous-assurance:` prefix. If either skill
is missing or the version differs, check the profile and marketplace registration.

<a name="change-the-installed-version"></a>

## 4. Change the installed version

To switch tags or return to `main`, remove the existing registration in the
selected profile. In Claude Code, check which other plugins could be removed
before continuing.

**Claude Code**

```sh
claude plugin marketplace remove continuous-assurance-plugins --scope user
```

**Codex**

```sh
codex plugin marketplace remove continuous-assurance-plugins
```

Run the [Claude Code](#claude-code) or [Codex](#codex) installation command
with the new tag, or [install from `main`](../../README.md#using-the-command-line).
Start a new session and repeat the [installation check](#check-the-installation).
