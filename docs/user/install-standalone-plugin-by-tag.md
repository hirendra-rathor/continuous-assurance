# Install the Continuous Assurance plugin from a Git tag

Use a Git tag to test a specific release of the skills-only plugin or reproduce a reported problem. For everyday use, [install the latest skills from `main`](../../README.md#install-and-update-the-skills).

If you already registered the Continuous Assurance marketplace for `main` or another tag, [remove the existing registration](#change-the-installed-version) first.

Copy the tag from the [GitHub release](https://github.com/hirendra-rathor/continuous-assurance/releases). Skills-only plugin releases use `skills-plugin-v<version>`. You can also use any tag that contains the [marketplace catalog](../../.claude-plugin/marketplace.json).

Replace `TAG_NAME` with the full tag in the command for your assistant and run it in a terminal.

## Claude Code

This command requires [Claude Code 2.1.292 or later](https://code.claude.com/docs/en/plugins/install#add-and-install-from-your-shell).

```sh
claude plugin install continuous-assurance --marketplace "hirendra-rathor/continuous-assurance#TAG_NAME"
```

## Codex

```sh
codex plugin marketplace add hirendra-rathor/continuous-assurance --ref TAG_NAME && codex plugin add continuous-assurance@continuous-assurance-plugins
```

## Change the installed version

To switch between tags or between a tag and `main`, first remove the existing marketplace registration. Run only the command for your assistant. In Claude Code, removing a marketplace can also uninstall plugins you installed from it.

**Claude Code**

```sh
claude plugin marketplace remove continuous-assurance-plugins --scope user
```

**Codex**

```sh
codex plugin marketplace remove continuous-assurance-plugins
```

Then run the [Claude Code](#claude-code) or [Codex](#codex) installation command with the new tag, or [install from `main` using the command line](../../README.md#using-the-command-line).

## Check the installation

Start a new session in your project and [look for both skills](../../README.md#using-the-skills). The plugin entries have the `continuous-assurance:` prefix.
