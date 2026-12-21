#!/usr/bin/env bash
# Fetch the same attempt-specific provenance for publication retries and qualification.
set -euo pipefail

if [[ ! "${1:-}" =~ ^([1-9][0-9]*)/([1-9][0-9]*)$ ]]; then
  echo '::error::Enter the original build as RUN_ID/ATTEMPT using positive integers.'
  exit 1
fi
run_id=${BASH_REMATCH[1]}
attempt=${BASH_REMATCH[2]}
run="repos/$GITHUB_REPOSITORY/actions/runs/$run_id"
gh api "$run/attempts/$attempt" > "$RUNNER_TEMP/build-run.json"
revision="$(jq -er '.head_sha | select(test("^[0-9a-f]{40}$"))' "$RUNNER_TEMP/build-run.json")"
# A Windows rehearsal may use a different driver ref. Its build still comes from main.
main_revision="$GITHUB_SHA"
if [[ "$GITHUB_REF" != refs/heads/main ]]; then main_revision=main; fi
gh api "repos/$GITHUB_REPOSITORY/compare/$revision...$main_revision" > "$RUNNER_TEMP/build-main-comparison.json"
gh api --paginate --slurp "$run/attempts/$attempt/jobs?per_page=100" > "$RUNNER_TEMP/jobs.json"
gh api --paginate --slurp "$run/artifacts?per_page=100" > "$RUNNER_TEMP/artifacts.json"
printf 'run-id=%s\nattempt=%s\nrevision=%s\n' "$run_id" "$attempt" "$revision" >> "$GITHUB_OUTPUT"
