# Test and release the standalone Continuous Assurance plugin

## Contents

1. **[Prepare the release inputs](#1-prepare-the-release-inputs)**
2. **[Build and inspect the ZIP](#2-build-and-inspect-the-zip)**
3. **[Test the local marketplace](#3-test-the-local-marketplace)**
   - [3.1. Prepare disposable profiles](#31-prepare-disposable-profiles)
   - [3.2. Check Codex](#32-check-codex)
   - [3.3. Check Claude Code](#33-check-claude-code)
   - [3.4. Finish the local checks](#34-finish-the-local-checks)
4. **[Review the release candidate](#4-review-the-release-candidate)**
5. **[Publish the reviewed ZIP](#5-publish-the-reviewed-zip)**
6. **[Recover a download or publication](#6-recover-a-download-or-publication)**
   - [6.1. Retrieve the original ZIP](#61-retrieve-the-original-zip)
   - [6.2. Resume publication](#62-resume-publication)

<a name="prepare-the-release-inputs"></a>

## 1. Prepare the release inputs

The standalone Continuous Assurance plugin distributes **Design Proposal**
and **Explore Design** as a single ZIP. The release process uses the same
archive for marketplace testing, review and publication. The
[Continuous Assurance MCP plugin](test-local-builds.md) ships with the
toolkit and follows the wheel installation procedure.

Building the ZIP requires Git, Make and Python 3. The local checks use
the Codex CLI and Claude Code in disposable profiles and require no language
model credentials.

- **Match the manifests.** Update the version in `.claude-plugin/plugin.json`
  and `plugin.json` under `plugins/continuous-assurance/` for a changed release.
  The build checks shared metadata.
- **Check the listing.** OpenAI listing metadata lives in
  `extensions["com.openai"].interface` in `plugin.json`. Its `logo` and
  `composerIcon` fields and Claude’s `icon` field use
  [the same PNG](../../plugins/continuous-assurance/.claude-plugin/icon.png)
  at `./.claude-plugin/icon.png`.
- **Check the unpacked instructions.** Keep both assistants’ commands in the
  [plugin README](../../plugins/continuous-assurance/README.md#get-started)
  and [repository README](../../README.md#using-the-command-line) in sync.
  Use relative links to bundled examples, diagrams, privacy and license files.
  Support and third-party policies can use external links.

<a name="build-from-a-worktree"></a>

## 2. Build and inspect the ZIP

The build uses tracked files at a specific commit. Commit the packaging
inputs locally or use a clean detached checkout, then run `make plugin`
from the repository root. If the build reports pending changes to those
inputs, resolve them before retrying.

A successful build validates the [catalog](../../.claude-plugin/marketplace.json)
and prints the source commit, SHA-256 checksum and marketplace path.

- **Archive.** `dist/continuous-assurance-plugin-<version>.zip` contains the two
  manifests, shared icon, privacy policy, README, license and both complete
  skills with SVG examples.
- **Local marketplace.** `dist/marketplace/` contains the catalog and plugin
  extracted from the verified ZIP. Use it to test the archive.

## 3. Test the local marketplace

Check both clients against the same archive so you can compare the
skills they discover before submitting the change.

<a name="prepare-disposable-profiles"></a>

### 3.1. Prepare disposable profiles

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

<a name="codex"></a>

### 3.2. Check Codex

```sh
ca_codex plugin marketplace add "$ca_market"
ca_codex plugin list --marketplace continuous-assurance-plugins --available --json
ca_codex plugin add "$ca_id"
ca_codex plugin list --marketplace continuous-assurance-plugins --json
```

- **Marketplace listing.** The first list should offer `continuous-assurance`
  from the local marketplace. The last list should show the same plugin ID
  with `installed` and `enabled` both set to `true`.
- **Skill discovery.** Start `ca_codex` in that project and open the skill
  picker with `$`. Look for **Design Proposal** (`continuous-assurance:design-proposal`)
  and **Explore Design** (`continuous-assurance:explore-design`).

<a name="claude-code"></a>

### 3.3. Check Claude Code

```sh
ca_claude plugin validate "$ca_market"
ca_claude plugin validate "$ca_market/plugins/continuous-assurance" --profile directory
ca_claude plugin marketplace add "$ca_market"
ca_claude plugin install "$ca_id"
ca_claude plugin details continuous-assurance
```

- **Package contents.** Both validations should pass, and the directory
  check should recognize the shared icon. The component inventory should
  show the two skills, `design-proposal` and `explore-design`, and zero
  MCP servers.
- **Skill discovery.** In an interactive `ca_claude` session, typing
  `/continuous-assurance:` should display both skills.

<a name="finish-the-local-checks"></a>

### 3.4. Finish the local checks

After closing both clients, discard the temporary directory identified by
`echo "$ca_trial"`. Use fresh profiles for each revision so that both clients
read the selected plugin files.

<a name="review-and-publish-a-github-release"></a>

## 4. Review the release candidate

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

## 5. Publish the reviewed ZIP

Use the same workflow and the values from the build attempt you reviewed.

1. **Publish the reviewed ZIP.** Select **Run workflow → publish**. Supply
   `candidate_run_id`, `candidate_attempt` and `zip_sha256` from that same
   attempt. The publisher retrieves and verifies its artifact, attaches the
   unchanged ZIP and tags the reviewed commit as `skills-plugin-v<version>`.
   Check the release notes for the [tagged installation guide](../user/install-standalone-plugin-by-tag.md).
2. **Check the public listings before submission.** After merge, check each
   listing’s GitHub Issues and [privacy](../../plugins/continuous-assurance/PRIVACY.md)
   links as a signed-out visitor. If a separate submission is required, use
   the unchanged ZIP for the OpenAI directory. For Anthropic, select the
   repository and set **Plugin path** to `plugins/continuous-assurance`.

<a name="recover-a-download-or-publication"></a>

## 6. Recover a download or publication

### 6.1. Retrieve the original ZIP

To retrieve the original archive, authenticate the GitHub CLI and run this
in an empty directory. Use the version from the summary and the last number
in the **Download** link as the artifact ID. Repeat the [archive checks](#4-review-the-release-candidate).

```sh
archive='continuous-assurance-plugin-<version>.zip'
artifact_id='<artifact-id>'
gh api "repos/hirendra-rathor/continuous-assurance/actions/artifacts/$artifact_id/zip" > "$archive.part" &&
  mv "$archive.part" "$archive"
```

### 6.2. Resume publication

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
