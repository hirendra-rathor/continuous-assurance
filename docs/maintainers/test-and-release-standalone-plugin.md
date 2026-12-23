# Test and release the standalone Continuous Assurance plugin

This release ships Design Proposal and Explore Design. Use Git, Make and
Python 3 to build the ZIP. Test it with the Codex CLI and Claude Code in
disposable profiles. Local checks require no language model credentials.
For Continuous Assurance MCP, [test a local wheel](test-local-builds.md).

## Prepare the release inputs

- **Match the manifests.** Update the version in `.claude-plugin/plugin.json`
  and `plugin.json` under `plugins/continuous-assurance/` for a changed release.
  The build checks shared metadata.
- **Check the listing.** Edit `extensions["com.openai"].interface` in
  `plugin.json`. Both `logo` and `composerIcon` and Claude’s `icon` use
  [the same PNG](../../plugins/continuous-assurance/.claude-plugin/icon.png)
  at `./.claude-plugin/icon.png`. After merge, check both listings’ GitHub
  Issues and [privacy](../../plugins/continuous-assurance/PRIVACY.md) links
  as a signed-out visitor before submission.
- **Check the unpacked instructions.** Keep both assistants’ commands in the
  [plugin README](../../plugins/continuous-assurance/README.md#get-started)
  and [repository README](../../README.md#using-the-command-line) in sync.
  Use relative links to bundled examples, diagrams, privacy and license files.
  Support and third-party policies can use external links.

## Build from a worktree

Commit the packaging inputs locally or use a clean detached checkout. From
the repository root, run `make plugin`. Correct any reported pending changes
to the inputs. A successful build validates the [catalog](../../.claude-plugin/marketplace.json)
and prints the source commit, SHA-256 checksum and marketplace path.

- **Archive.** `dist/continuous-assurance-plugin-<version>.zip` contains the two
  manifests, shared icon, privacy policy, README, license and both complete
  skills with SVG examples. The build uses tracked files.
- **Local marketplace.** `dist/marketplace/` contains the catalog and plugin
  extracted from the verified ZIP. Use it to test the archive.

## Prepare disposable profiles

Use Bash or Zsh from the repository root. These commands select the built
archive. To check the worktree instead, set `ca_market="$(pwd -P)"` before
changing directories. Keep the same shell for both clients.

```sh
ca_market="$(pwd -P)/dist/marketplace"
ca_id=continuous-assurance@continuous-assurance-plugins
ca_trial=$(mktemp -d)
mkdir -p "$ca_trial/codex" "$ca_trial/claude" "$ca_trial/project"

ca_codex() { env CODEX_HOME="$ca_trial/codex" codex "$@"; }
ca_claude() { env CLAUDE_CONFIG_DIR="$ca_trial/claude" claude "$@"; }

cd "$ca_trial/project"
```

### Codex

```sh
ca_codex plugin marketplace add "$ca_market"
ca_codex plugin list --marketplace continuous-assurance-plugins --available --json
ca_codex plugin add "$ca_id"
ca_codex plugin list --marketplace continuous-assurance-plugins --json
```

The first list should offer `continuous-assurance` from the local marketplace. The last list should show the same plugin ID with `installed` and `enabled` both set to `true`. To inspect the skills interactively, start `ca_codex` in that project and open the skill picker with `$`. Look for **Design Proposal** (`continuous-assurance:design-proposal`) and **Explore Design** (`continuous-assurance:explore-design`).

### Claude Code

```sh
ca_claude plugin validate "$ca_market"
ca_claude plugin validate "$ca_market/plugins/continuous-assurance" --profile directory
ca_claude plugin marketplace add "$ca_market"
ca_claude plugin install "$ca_id"
ca_claude plugin details continuous-assurance
```

Both validations should pass, and the directory check should recognize the shared icon. In the component inventory, expect **two skills**, `design-proposal` and `explore-design`, and **zero MCP servers**. In an interactive `ca_claude` session, typing `/continuous-assurance:` shows the plugin's skills.

For another revision, repeat the trial with fresh profiles so each client reads the selected plugin files. After closing the clients, discard the temporary directory printed by `echo "$ca_trial"`.

## Review and publish a GitHub Release

After merge, run the [release workflow](../../.github/workflows/release-skills-plugin.yml)
from `main` in `hirendra-rathor/continuous-assurance`. Open **Actions → Build and
release the skills-only plugin → Run workflow**.

1. **Build the candidate.** Choose `build`. The workflow runs `make plugin`,
   retains the ZIP for 30 days and downloads it again to verify its name and bytes.
2. **Download the original.** Use **Download** in the successful attempt’s
   summary. The link, artifact and local file must all name
   `continuous-assurance-plugin-<version>.zip`. If the browser expanded it,
   [retrieve the original archive](#recover-a-download-or-publication).
   Recompressing the directory can change the checksum.
3. **Verify contents and bytes.** Substitute the actual version. Run these
   checks in the download directory and compare the SHA-256 with both the
   summary and the artifact digest on the run page.

   ```sh
   archive='continuous-assurance-plugin-<version>.zip'
   shasum -a 256 "$archive"
   unzip -l "$archive"
   ```

   Check for `plugin.json`, `.claude-plugin/plugin.json`,
   `skills/design-proposal/SKILL.md` and `skills/explore-design/SKILL.md`
   at those exact paths. If another ZIP is nested inside, the digest differs
   or the publisher cannot identify the artifact, build and review a new candidate.

4. **Publish the reviewed ZIP.** Select **Run workflow → publish**. Supply
   `candidate_run_id`, `candidate_attempt` and `zip_sha256` from that same
   attempt. The publisher retrieves and verifies its artifact, attaches the
   unchanged ZIP and tags the reviewed commit as `skills-plugin-v<version>`.
   Check the release notes for the [tagged installation guide](../user/install-standalone-plugin-by-tag.md).
5. **Submit separately if required.** Use the unchanged ZIP for the OpenAI
   directory. For Anthropic, select the repository and set **Plugin path**
   to `plugins/continuous-assurance`.

## Recover a download or publication

To retrieve the original archive, authenticate the GitHub CLI and run this
in an empty directory. Use the version from the summary and the last number
in the **Download** link as the artifact ID. Repeat the checks above.

```sh
archive='continuous-assurance-plugin-<version>.zip'
artifact_id='<artifact-id>'
gh api "repos/hirendra-rathor/continuous-assurance/actions/artifacts/$artifact_id/zip" > "$archive.part" &&
  mv "$archive.part" "$archive"
```

- **Main advanced.** The reviewed commit remains eligible unless publishing
  it would add or modify files under `.github/workflows/` relative to current
  `main`. The Actions token lacks the [additional permission](https://docs.github.com/en/rest/releases/releases#create-a-release).
  If blocked, build and review current `main`. Inspect any existing tag or draft
  for the earlier commit before using the new attempt and checksum.
- **Interrupted publish.** Rerun the publish job to complete a matching draft
  or retrieve a matching release. The workflow replaces a single empty
  [`starter` asset](https://docs.github.com/en/rest/releases/assets#upload-a-release-asset)
  with the reviewed filename. Conflicting tags, drafts or assets require inspection.
- **No release or draft.** Start a fresh **Run workflow → publish** dispatch,
  including after withdrawal. Reuse the reviewed run ID, attempt and checksum
  while the artifact is available. After expiry, build and review a new candidate.
