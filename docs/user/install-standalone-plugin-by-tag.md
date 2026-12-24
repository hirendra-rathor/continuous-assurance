# Install the standalone Continuous Assurance plugin by tag

A Git tag identifies a specific release of the standalone plugin, which
includes **Design Proposal** and **Explore Design**. For the latest instructions
and skills, [install from `main`](../../README.md#install-and-update-the-skills).
**Design Graph** and **Trace Modeling** require the [Continuous Assurance MCP plugin](install-toolkit.md)
in a separate profile.

1. **Select the release.** Copy `skills-plugin-v<version>` from the
   [GitHub release](https://github.com/hirendra-rathor/continuous-assurance/releases).
   Other tags work only if they contain the [marketplace catalog](../../.claude-plugin/marketplace.json).
2. **Check the active profile.** An existing registration for `main` or
   another tag points the assistant to a different version.
   [Remove that registration](#change-the-installed-version) before
   continuing. In Claude Code this can also uninstall other plugins from
   the same marketplace.
3. **Install the plugin.** Replace `TAG_NAME` with the full tag in the
   command for [Claude Code](#claude-code) or [Codex](#codex).

## Claude Code

This command requires [Claude Code 2.1.292 or later](https://code.claude.com/docs/en/plugins/install#add-and-install-from-your-shell).

```sh
claude plugin install continuous-assurance --marketplace "hirendra-rathor/continuous-assurance#TAG_NAME"
```

## Codex

```sh
codex plugin marketplace add hirendra-rathor/continuous-assurance --ref TAG_NAME && codex plugin add continuous-assurance@continuous-assurance-plugins
```

## Check the installation

Start a new project session and [look for both skills](../../README.md#using-the-skills).
Both entries should have the `continuous-assurance:` prefix. If either skill
is missing or the version differs, check the profile and marketplace registration.

## Change the installed version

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
