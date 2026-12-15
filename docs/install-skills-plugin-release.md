# Install the Continuous Assurance plugin from a Git tag

When you first add the Continuous Assurance marketplace, you can pin it to a Git tag to install a specific version of **Design Proposal** and **Explore Design**.

Copy the tag from the [GitHub release](https://github.com/hirendra-rathor/continuous-assurance/releases). Skills-only plugin releases use `skills-plugin-v<version>`. You can also use any tag that contains the [marketplace catalog](../.claude-plugin/marketplace.json).

Replace `TAG_NAME` with the full tag in the command for your assistant and run it in a terminal.

## Claude Code

The [`--marketplace` option](https://code.claude.com/docs/en/plugins/install#add-and-install-from-your-shell) requires Claude Code 2.1.292 or later.

```sh
claude plugin install continuous-assurance --marketplace "hirendra-rathor/continuous-assurance#TAG_NAME"
```

## Codex

```sh
codex plugin marketplace add hirendra-rathor/continuous-assurance --ref TAG_NAME && codex plugin add continuous-assurance@continuous-assurance-plugins
```

## Check the installation

Start a new session in your project and [look for both skills](../README.md#using-the-skills). The plugin entries have the `continuous-assurance:` prefix.
