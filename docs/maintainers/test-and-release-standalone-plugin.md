# Build, review, and release the skills-only plugin

Use the Codex CLI and Claude Code to check that the repository marketplace installs both skills in disposable profiles. Git, Make, and Python 3 are also needed to build the ZIP for directory submission. These checks run locally and require no model API keys.

## Build from a worktree

From the repository root, commit the packaging changes on your local branch or use a clean detached checkout. Run the following command.

```sh
make plugin
```

The build checks the [repository catalog](../../.claude-plugin/marketplace.json) and packages the tracked files under `plugins/continuous-assurance/`. It reports pending changes to packaging inputs by path. On success, it prints the source commit, the ZIP’s SHA-256 digest, and the local marketplace path.

- `dist/continuous-assurance-plugin-<version>.zip` contains both plugin manifests, the shared PNG icon, privacy policy, README, license, and the complete Design Proposal and Explore Design skill folders with their SVG diagram examples. This is the skills-only archive for OpenAI directory submission. For Anthropic’s directory, use the repository and set **Plugin path** to `plugins/continuous-assurance`.
- `dist/marketplace/` contains the repository catalog and the plugin extracted from the verified ZIP. Use this directory as the marketplace source to test the archive.

Someone who unpacks the ZIP must be able to read the installation, update, and usage instructions without a repository checkout. Keep both assistants’ commands in the [plugin README](../../plugins/continuous-assurance/README.md#get-started) in sync with the [repository README](../../README.md#using-the-command-line). Link to the bundled examples, diagrams, privacy policy, and license using relative paths. External links are appropriate for support and third-party policies.

When releasing changed plugin contents, update the version in both `.claude-plugin/plugin.json` and `plugin.json` inside the plugin folder. The build checks that their shared metadata agrees. A Git tag on that commit lets users install the same release by name.

Edit the OpenAI listing in `plugin.json` under `extensions["com.openai"].interface`. Its `logo` and `composerIcon` fields and Claude’s `icon` field point to [the same PNG](../../plugins/continuous-assurance/.claude-plugin/icon.png) using the path `./.claude-plugin/icon.png` from the plugin root. Both listings link to GitHub Issues for support and to the [privacy policy](../../plugins/continuous-assurance/PRIVACY.md) on `main`. After merging and before submitting, open the privacy and support links as a visitor.

## Review and publish a GitHub Release

After merging the intended plugin version, open **Actions → Build and release the skills-only plugin → Run workflow**. Both runs use `main` in `hirendra-rathor/continuous-assurance`. [Release workflow](../../.github/workflows/release-skills-plugin.yml)

1. **Build.** Choose `build`. The workflow runs `make plugin`, retains the ZIP for 30 days and downloads it again to verify the filename and bytes. Use the summary of a successful build attempt.
2. **Review.** Click **Download** in the summary. The link, the Actions artifact and the downloaded file should all have the same name, `continuous-assurance-plugin-<version>.zip`. Check the SHA-256 and [package contents](#build-from-a-worktree) as shown below. You can upload this ZIP directly to the OpenAI plugin directory without extracting or repackaging it. Directory submission is a separate maintainer operation.
3. **Publish the reviewed ZIP.** Choose **Run workflow → publish**. Enter `candidate_run_id`, `candidate_attempt` and the verified `zip_sha256` from the same build summary. The publisher uses the artifact ID recorded by that attempt to retrieve the original ZIP, verifies its name and SHA-256, and attaches it unchanged to a GitHub Release. The tag `skills-plugin-v<version>` points to the reviewed build commit. The release notes link to the [installation instructions](../user/install-standalone-plugin-by-tag.md) at that tag.

If Safari expands the ZIP automatically, compressing the folder again can change the checksum. To retrieve the original bytes, sign in with the GitHub CLI and run the following in an empty directory. Replace `<version>` with the version in the summary and `<artifact-id>` with the final number in the **Download** link.

```sh
archive='continuous-assurance-plugin-<version>.zip'
artifact_id='<artifact-id>'
gh api "repos/hirendra-rathor/continuous-assurance/actions/artifacts/$artifact_id/zip" > "$archive.part" &&
  mv "$archive.part" "$archive"
```

For either download method, run these checks in the directory containing the ZIP. Replace `<version>` with the version in the link. Compare the printed SHA-256 with both the summary and the artifact digest on the run page.

```sh
archive='continuous-assurance-plugin-<version>.zip'
shasum -a 256 "$archive"
unzip -l "$archive"
```

The listing should include `plugin.json`, `.claude-plugin/plugin.json`, `skills/design-proposal/SKILL.md` and `skills/explore-design/SKILL.md` at those paths. If you see only another ZIP, the digest differs, or the publisher cannot identify the verified artifact, start a fresh **Run workflow → build** and review its download before proceeding.

If `main` advances, the reviewed commit can still be released. Before writing, the workflow checks whether that commit would add or modify any file under `.github/workflows/` compared with current `main`. GitHub requires a permission the Actions token cannot receive for those changes. If the check fails, build from current `main`, review its ZIP, and use the new build's run ID, attempt, and checksum. If the version already has a draft or tag for the earlier commit, inspect it before publishing the new candidate. [GitHub release permissions](https://docs.github.com/en/rest/releases/releases#create-a-release)

After an interruption, rerun the **publish** job to finish a matching draft or retrieve the link to a matching published release. If an upload left a single empty `starter` asset with the reviewed filename, the workflow removes that placeholder and uploads the verified ZIP. A conflicting tag, draft, or asset stops publication for inspection. [GitHub release asset recovery](https://docs.github.com/en/rest/releases/assets#upload-a-release-asset)

If there is no release or draft, only a fresh **Run workflow → publish** dispatch can create one. This also applies when a maintainer withdrew the release or the first publish run stopped before creating its draft. Reuse the reviewed build's run ID, attempt, and checksum if its Actions artifact is still available. If it has expired, build and review a new candidate.

## Prepare disposable profiles

Run this block from the repository root in Bash or Zsh. It selects the checked-in marketplace. To test the built archive, append `/dist/marketplace` to `ca_market` before changing directories. Use the same shell for the commands below so each assistant uses its temporary profile.

```sh
ca_market="$(pwd -P)"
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

The first list should offer `continuous-assurance` from the local marketplace. The last list should show the same plugin ID with `installed` and `enabled` both set to `true`. To inspect the skills interactively, start `ca_codex` in that project and open the skill picker with `$`. Look for **Design Proposal** (`continuous-assurance:design-proposal`) and **Explore Design** (`continuous-assurance:explore-design`).

## Claude Code

```sh
ca_claude plugin validate "$ca_market"
ca_claude plugin validate "$ca_market/plugins/continuous-assurance" --profile directory
ca_claude plugin marketplace add "$ca_market"
ca_claude plugin install "$ca_id"
ca_claude plugin details continuous-assurance
```

Both validations should pass, and the directory check should recognize the shared icon. In the component inventory, expect **two skills**, `design-proposal` and `explore-design`, and **zero MCP servers**. In an interactive `ca_claude` session, typing `/continuous-assurance:` shows the plugin's skills.

For another revision, repeat the trial with fresh profiles so each client reads the selected plugin files. After closing the clients, you can discard the temporary directory printed by `echo "$ca_trial"`.
