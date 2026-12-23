# Install the standalone Continuous Assurance plugin by tag

Use a Git tag to reproduce a release of Design Proposal and Explore Design.
For everyday use, [install from `main`](../../README.md#install-and-update-the-skills).
For Design Graph or Trace Modeling, [install Continuous Assurance MCP](install-toolkit.md)
in a separate profile.

1. **Find the tag.** Copy `skills-plugin-v<version>` from the
   [GitHub release](https://github.com/hirendra-rathor/continuous-assurance/releases).
   Other tags need the [marketplace catalog](../../.claude-plugin/marketplace.json).
2. **Check the active profile.** If the marketplace is already registered for
   `main` or a different tag, [remove that registration](#change-the-installed-version)
   first. Claude Code can also uninstall plugins from that marketplace.
3. **Install the selected release.** Replace `TAG_NAME` with the full tag in
   the command for the selected assistant.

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
The plugin entries have the `continuous-assurance:` prefix. If the expected
version is missing, check the selected profile and marketplace registration.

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
