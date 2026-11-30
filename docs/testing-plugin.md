# Test the plugin locally

Build the skills-only Continuous Assurance plugin with Git, Make, and Python 3. Use the Codex CLI and Claude Code to check installation and skill discovery. These checks run locally and require no model API keys.

## Build from a worktree

From the repository root, commit the packaging changes on your local branch or use a clean detached checkout. Run the following command.

```sh
make plugin
```

The build selects tracked files in the two public skill folders, reads them from disk, and takes the version from `distribution/.claude-plugin/plugin.json`. A pending change to a packaging input is reported by path. The command prints the source commit, the ZIP's SHA-256 digest, and the local marketplace path.

- `dist/continuous-assurance-plugin-<version>.zip` contains the plugin manifest, README, license, and complete skill folders.
- `dist/marketplace/` contains the catalog and the plugin extracted from that verified ZIP. Each successful build replaces this generated marketplace.

## Prepare disposable profiles

Run this block from the repository root in Bash or Zsh. Use the same shell for the install commands below. The empty project keeps the trial outside the source repository, and each assistant uses its own temporary profile.

```sh
ca_market="$(pwd -P)/dist/marketplace"
ca_id=continuous-assurance@continuous-assurance-plugins
ca_trial=$(mktemp -d)
mkdir -p "$ca_trial/codex" "$ca_trial/claude" "$ca_trial/project"

ca_codex() { env CODEX_HOME="$ca_trial/codex" codex "$@"; }
ca_claude() { env CLAUDE_CONFIG_DIR="$ca_trial/claude" claude "$@"; }

cd "$ca_trial/project"
```

## Codex

```sh
ca_codex plugin marketplace add "$ca_market"
ca_codex plugin list --marketplace continuous-assurance-plugins --available --json
ca_codex plugin add "$ca_id"
ca_codex plugin list --marketplace continuous-assurance-plugins --json
```

The first list should offer `continuous-assurance` from the local marketplace. The last list should show the same plugin ID with `installed` and `enabled` both set to `true`. To inspect the skills interactively, start `ca_codex` in that project and open the skill picker with `$`. Look for `continuous-assurance:ca-design-proposal` and `continuous-assurance:ca-explore-design`.

## Claude Code

```sh
ca_claude plugin validate "$ca_market"
ca_claude plugin validate "$ca_market/distribution" --profile directory
ca_claude plugin marketplace add "$ca_market"
ca_claude plugin install "$ca_id"
ca_claude plugin details continuous-assurance
```

Both validations should pass. The directory check may report a missing listing icon. In the component inventory, expect **two skills**, `ca-design-proposal` and `ca-explore-design`, and **zero MCP servers**. In an interactive `ca_claude` session, typing `/continuous-assurance:` shows the plugin's skills.

For another candidate, rebuild from the repository root and repeat the trial with fresh profiles so an earlier cached install cannot supply the result. After closing the clients, you can discard the temporary directory printed by `echo "$ca_trial"`.
