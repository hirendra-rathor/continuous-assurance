# Qualify and archive a published distribution

To check a published build in GitHub Actions, [run the manual workflow](#run-the-manual-github-workflow).
For local checks, prepare the [development environment](../../DEVELOPMENT.md#prepare-the-environment)
in the checkout that runs the qualification driver. The driver installs the
candidate in a separate environment. Repository paths in this guide refer to
the driver checkout, including in an archived report.

## Plan a local check

Copy `tools/release_qualification/example-request.yaml` outside the checkout
as `/tmp/qualification.yaml`. Replace the example version with the published
version and select the index and Python minors to check.

```sh
uv run --locked python -m tools.release_qualification plan \
  --request /tmp/qualification.yaml --output /tmp/qualification-plan.json
```

Planning is offline and refuses to overwrite its output. Review the printed cases
and exclusions before preparing matching hosts. With the default five targets and
Python 3.11–3.15, the native assignments are Linux x64/3.11, Linux ARM64/3.12,
macOS Intel/3.13, macOS ARM64/3.14, Linux x64/3.15, and Windows x64/3.11.
Six additional cases cover the macOS and Linux libc minima advertised by the
wheel tags. This plan exercises each selected Python minor and target without
testing every Python and OS combination.

Add `expected_artifacts` entries with `filename` and `sha256` when the publishing
process supplies them. For upgrade coverage, select a published baseline that
precedes the candidate in Python version order. For a native-plugin upgrade
journey, both releases must supply the local marketplace and implement native
`ca setup` and `ca modeler doctor --assistant`. Follow the
[journey instructions](#exercise-documented-installation-and-upgrade-journeys)
to exercise upgrades.

## Install one case

A candidate must already be published. Provide the exact case ID from the plan,
a matching CPython executable, and an evidence directory outside the checkout:

```sh
uv run --locked python -m tools.release_qualification install \
  --plan /tmp/qualification-plan.json \
  --case Linux-x86_64-native-py3.11 --python /usr/bin/python3.11 \
  --output /tmp/qualification-runs
```

The executable must support `venv` and its bundled pip bootstrap. The driver
records the host's OS, architecture, Python, and libc before acquiring a wheel.
For a macOS minimum case, use the major release in the wheel tag. For example,
a runner on 15.8.3 covers `macosx_15_0`, while macOS 26 cannot establish that
minimum. For Linux, match the advertised libc family, major and minor version.

The candidate download uses only the requested index and requires a wheel. The
driver then installs those verified local bytes, resolving their dependencies
from PyPI. TestPyPI and PyPI are never combined as competing candidate sources.
Each invocation creates its own environment, home, assistant configuration
directories, caches, and working directory. Parent pip and Python configuration,
user packages, and repository imports cannot supply the installed application.
Network proxy and TLS trust settings remain available for the host's network.

`--timeout SECONDS` bounds each child command (default 300 seconds). A timed-out
command's process group is stopped and its logs retained. `--keep-workspace`
retains a successful environment for inspection; otherwise success removes only
the disposable workspace. Failures retain that workspace and the failing stage.
Every invocation gets a fresh run directory, including retries.

The command prints the result and its evidence path. Each run directory retains
`plan.json`, `result.json`, the downloaded wheel, `commands.json`, stdout/stderr
logs, and a pip installation report when pip produces one. These contain paths
and package-resolution details; keep them with the release's review evidence.
An installed outcome establishes candidate identity and environment isolation.
Run the smoke operation for package startup, bundled OPA, assistant setup and MCP
evidence. Use the journey operation below for installer and upgrade coverage.

## Run runtime smoke checks

Use `smoke` with the same plan, case, interpreter and output arguments. It creates
a fresh installation, runs package, binary, assistant and MCP checks before cleanup, and retains
one result under the original plan/case identity:

```sh
uv run --locked python -m tools.release_qualification smoke \
  --plan /tmp/qualification-plan.json \
  --case Linux-x86_64-native-py3.11 --python /usr/bin/python3.11 \
  --output /tmp/qualification-runs
```

The operation checks installed imports and release identity, dependency consistency,
CLI startup, representative packaged resources, and the wheel's own OPA. It removes
host OPA paths and overrides, compares the selected binary with the candidate's
manifest, checks its version, and evaluates a small Rego v1 rule with expected
result 42. The same per-command timeout and workspace retention options apply.

The same installed candidate then adds its local marketplace and installs the four-skill MCP plugin in a fresh Codex profile.
Native Linux x64 and Windows x64 cases also test a fresh Claude profile. An
ARM-only or macOS-only plan exercises Codex alone. On Windows
the dependency check imports `win32api` and records the installed `pywin32` version.
The driver verifies copied skill bytes,
runtime bindings, the installed plugin’s stdio declaration and `modeler doctor`. It launches the
saved registration with the driver's MCP client, checks initialization and tool
schemas, opens a metadata-only fixture, reads its expected unavailable-content
status, closes the workspace, and requires a natural zero exit after stdin EOF.
All server stdout must be MCP protocol output, and the fixture must remain unchanged.
Install the native CLI for each assistant in the case and put it on the driver’s search path. The checks use disposable profiles and require no assistant credentials or model calls.

A passing result has `scope: runtime-smoke`, `outcome: passed`, and
`release_qualified: false`. Every required check appears in `result.json` with an
expectation, observation or diagnostic, outcome, and command indexes. Inspect
`commands.json` for the indexed command's arguments, exit status, timeout and
stdout/stderr paths. A process that required emergency cleanup records
`forced_termination: true`; that cannot satisfy the MCP check. `smoke-checks.json` retains the checks independently once
smoke execution begins. A failure preserves the workspace and completed checks;
dependent checks remain blocked. A rerun always uses a fresh installation.

These results establish runtime smoke behavior for one planned case. Keep
results for every requested case for later release assessment. The `coverage`
command below accepts installation results only and rejects smoke results rather
than silently treating partial runtime evidence as complete release coverage.

## Evaluate installation coverage

Pass one selected result for every required case, repeating `--result` as needed:

```sh
uv run --locked python -m tools.release_qualification coverage \
  --plan /tmp/qualification-plan.json --result /tmp/run/result.json
```

Exit status is zero for a generated plan, successful installation or smoke run,
or complete installation coverage; one for a failed installation/smoke run or
incomplete/failed coverage; and two for invalid inputs or command errors. Coverage
always reports
`release_qualified: false`. Keep earlier attempts for diagnosis. If support
declarations or the driver change, generate a new plan rather than editing an
existing plan or mixing its evidence.

The driver's ordinary integration tests use local HTTP indexes and tiny fixture
wheels with real pip and virtual environments. They establish harness behavior.
They cannot substitute for running published candidate bytes on the planned hosts.


## Exercise documented installation and upgrade journeys

Use the native Linux x64 Python 3.11 reference host for broader user journeys.
For the first public Python package, add this selection to the request before
generating a new plan. The earlier standalone skills ZIP provides no installed
Python package to upgrade.

```yaml
journeys:
  upgrade: first-release
  latest_stable: false
```

The plan marks upgrade routes inapplicable for this first release. For a later
candidate, set `upgrade: previous-release` and supply its published predecessor.
For example, when qualifying `0.2.0rc2` after `0.2.0rc1` has been published to
TestPyPI, use `previous: {version: '0.2.0rc1', index: testpypi}`. An unavailable
predecessor fails acquisition and blocks the stages that depend on it.

```sh
uv run --locked python -m tools.release_qualification journey \
  --plan /tmp/qualification-plan.json \
  --case Linux-x86_64-native-py3.11 --python /usr/bin/python3.11 \
  --output /tmp/qualification-journeys
```

The command runs manual installation, the published shell installer with its
default destination, the installer with a custom destination containing spaces,
manual upgrade with explicit profile refresh, and `ca upgrade`. Fresh routes
repeat installation and setup in the same environment. Every route checks both
Codex and Claude profiles, retains unrelated settings and skills, and exports a
portable plugin to a new directory. Upgrade checks observe existing profiles
before any corrective setup, verify older exports remain unchanged, and export
the new release separately. No assistant application or model construction runs.

Both candidate and predecessor wheels are downloaded and recorded. Manual routes
install those files and resolve dependencies from PyPI. The public shell installer
uses production PyPI. The qualification sandbox uses pip’s default index for
`ca upgrade`, so both routes require production PyPI. They remain pending
when either required release is selected from TestPyPI. A complete manual route does not
satisfy a pending public route. The downloaded installer script and its hash are
retained because the documented URL follows the repository's main branch.

Pinned versions are the default. Set `latest_stable: true` only when testing the
unpinned installer's claim that this candidate is the current stable release.
The selected candidate must be stable; an unpinned command that chooses another
version fails identity verification. Pre-release candidates remain supported by
the pinned routes.

Use the printed `result_path` to evaluate one selected attempt:

```sh
uv run --locked python -m tools.release_qualification coverage --scope journeys \
  --plan /tmp/qualification-plan.json \
  --result /tmp/qualification-journeys/RUN/result.json
```

Each route owns a fresh workspace, wheels, process logs and command records under
the attempt directory. A failed route keeps its workspace; independent routes
continue. `--keep-workspace` also retains successful workspaces. The result records
ordered stages and their observations, while command indexes locate raw process
evidence. A retry creates a new attempt; select exactly one for coverage rather
than combining partial successes from different attempts. Missing, blocked or
pending requirements prevent complete journey coverage. This scope always reports
`release_qualified: false`; it is one input to later release-wide evaluation.

Offline development tests use substitute releases and local indexes. They verify
the tooling without publishing packages. A public rehearsal still requires the
selected releases on the stated public indexes.

## Run the manual GitHub workflow

Use this workflow after publishing the candidate. For a full PyPI check,
the only value you need to enter is the original build's `RUN_ID/ATTEMPT`.

1. **Find the build.** Open the summary of
   [Build and release the Python package](../../distribution/python-release.md#reuse-a-verified-build)
   and copy the run ID and attempt that produced the wheels. If you retried an
   upload or promoted a build from TestPyPI, use the original pair without
   the `testpypi:` prefix.
2. **Select the workflow.** In **Actions**, open
   [Verify a published Python release](../../.github/workflows/verify-python-release.yml)
   and choose **Run workflow**. Select `main` and paste the pair into
   **Original RUN_ID/ATTEMPT** (`build`). The workflow retrieves the version,
   filenames and SHA-256 hashes from the retained candidate.
3. **Choose coverage.** Keep the defaults to check PyPI across all five
   targets and distribute Python 3.11–3.15 across them. Review the
   [upgrade and scope options](#choose-upgrade-and-platform-coverage), then
   choose **Run workflow**.

To start the same check from the repository with the GitHub CLI, set
`build_run_id` and `build_attempt` to the two numbers from the build summary
and run

```sh
gh workflow run verify-python-release.yml --ref main -f build="$build_run_id/$build_attempt"
```

### Choose upgrade and platform coverage

- **Upgrade from a previous release.** Leave `previous_version` blank to use
  the highest eligible version below the candidate on `previous_index`
  (PyPI by default). Prereleases count. The index must list a non-yanked
  wheel that supports the Linux x64 Python 3.11 host and matches a
  [declared Linux x64 platform tag](../../distribution/opa/release.json).
  For example, a universal `py3-none-any` wheel can install on the host but
  cannot establish platform coverage. Set `previous_version` to test a
  specific eligible version.
- **First release.** Select `upgrade=first-release` only if no predecessor
  exists. Leave `previous_version` blank.
- **Staging rehearsal.** Select `index=testpypi` to check TestPyPI.
  Public installer checks and any applicable automatic upgrade remain
  pending until you qualify from PyPI.
- **Stable release.** Enable `latest_stable` only to check that the unpinned
  installer selects this stable release.
- **Selected platforms.** To limit coverage, enter a comma-separated list
  in `targets`. Put `Linux-x86_64` first so the installation and upgrade
  journeys run on Python 3.11.
- **Windows-only rehearsal.** Select `windows_smoke_only` with the same
  build reference. Only this mode can use another ref containing the
  workflow. It skips predecessor lookup and produces one Windows x64
  Python 3.11 smoke result without a release qualification report.

### Check the run

Confirm the candidate version, index and any upgrade baseline in the run
summary. If planning stops, check the failed step before retrying.

- **Build lookup.** Check the run ID and attempt and confirm that
  **Check and retain the complete candidate** succeeded. GitHub retains
  the candidate and original artifacts for 30 days. After expiry, use the
  [local procedure](#run-a-complete-local-attempt) with the
  [archived inventory](../../distribution/python-release.md#inspect-or-archive-a-candidate).
- **Upgrade lookup.** Check `previous_index` and its availability. Retry a
  temporary failure or specify an eligible `previous_version`. A failed
  lookup or an empty result does not establish a first release.
- **Platform mismatch.** Compare the wheel tags with the
  [platform declarations](../../distribution/opa/release.json) on the
  current `main` branch. For example, a `macosx_13_0_arm64` wheel cannot
  qualify when `main` requires `macosx_15_0_arm64`. Choose a matching
  published build.

The driver verifies each downloaded wheel against the build hashes before
installation. After a full run, download `qualification-report-attempt-N`
and [review the report](#review-diagnose-and-accept-a-report). For Intel and
Apple silicon, check the observed OS versions in both the native and minimum
cases. GitHub retains the plan, job evidence and report for 30 days.
[Archive the evidence](#archive-the-evidence) with the driver revision,
verification run ID, attempt and scope decision. For a retry, start a new
run or choose **Re-run all jobs** so every receipt belongs to one attempt.

## Run a complete local attempt

For one portable report across local hosts, add the
[journey selection](#exercise-documented-installation-and-upgrade-journeys)
to the [local request](#plan-a-local-check) and create an execution manifest.
Use a clean checkout at the recorded driver revision on every participating
host. Keep the request and outputs outside the checkout.

```sh
test -z "$(git status --porcelain)"
driver_revision="$(git rev-parse HEAD)"
uv run --locked python -m tools.release_qualification local-plan \
  --request /tmp/qualification.yaml --revision "$driver_revision" \
  --output /tmp/qualification-local-plan
```

This writes `plan.json` and `execution.json` and allocates a fresh `local-` UUID.
The manifest's `jobs` list is the work inventory. Copy the unchanged manifest and
plan to matching hosts, then run each job once into a distinct artifact directory.
Read the generated `run_id` into the local shell variable below; `job_id` must be
one of the manifest's job IDs and `candidate_python` must name that case's matching
interpreter:

```sh
run_id="$(uv run --locked python -c 'import json; print(json.load(open("/tmp/qualification-local-plan/execution.json"))["run_id"])')"
job_id=smoke-Linux-x86_64-native-py3.11
candidate_python=/usr/bin/python3.11
uv run --locked python -m tools.release_qualification local-run \
  --execution /tmp/qualification-local-plan/execution.json \
  --revision "$driver_revision" --run-id "$run_id" --attempt 1 \
  --job "$job_id" --python "$candidate_python" \
  --output "/tmp/qualification-evidence/$job_id"
```

`local-run` uses the same smoke and journey harness as Actions. It does not create
remote hosts or launch the containers listed in the manifest; prepare matching
hosts yourself. Local plans preserve the same unavailable-host blockers as hosted
plans. Existing per-case `smoke` and `journey` commands remain useful for diagnosis,
but their unbound results cannot replace receipts in a complete attempt.

Gather each job directory under one evidence root without merging filenames:
`qualification-evidence/JOB/receipt.json` and that job's sibling `records/` tree.
Keep each job directory intact, including route directories, wheels and logs;
exclude disposable `workspace` directories. Once all producers have stopped
writing, generate the report on the recorded driver checkout:

```sh
uv run --locked python -m tools.release_qualification report \
  --plan /tmp/qualification-local-plan/plan.json \
  --execution /tmp/qualification-local-plan/execution.json \
  --evidence /tmp/qualification-evidence --output /tmp/qualification-report \
  --revision "$driver_revision" --run-id "$run_id" --attempt 1
```

Local attempts have no Actions job conclusions; omit `--jobs`. For a downloaded
GitHub attempt, first use a clean driver checkout at the revision recorded in its
execution manifest. Supply that revision, numeric run ID and attempt, and add
`--jobs /path/to/jobs.json` containing the actual `plan` and `qualify` conclusions.
Do not invent successful conclusions or substitute a new local identity for
hosted evidence. Reporting is offline. A new output directory is required, outside
the evidence root, so it cannot overwrite or recursively ingest an earlier bundle.

The CLI compares the supplied revision with the manifest; it does not inspect the
checkout's Git state. Before `local-run` or `report`, verify that `git rev-parse HEAD`
matches the manifest's revision and `git status --porcelain` is empty. Reporting
rebuilds the plan using the driver's support declaration, so another checkout can
reject the plan or apply different rules to the retained evidence.

## Review, diagnose and accept a report

The local command and the hosted workflow write `report.json` and `report.md`. The report bundle
contains the plan, execution manifest, original job artifacts, available pip and
dependency observations, completion result, Actions conclusions where applicable,
this procedure, `summary.md`, and `checksums.json`. It excludes disposable candidate workspaces.

Review the report in this order:

1. Match the package, version, index, driver revision and attempt to the intended
   qualification. Compare acquired filenames and hashes with publisher evidence
   when supplied. An observed hash alone is not a publisher comparison.
2. Check required and observed environments, including the actual Python version
   and advertised minima. Read the exclusions and the striped-Python limitation
   before deciding whether the selected scope meets the release's needs.
3. Inspect every smoke case and journey. First-release upgrades must be explicitly
   not applicable; TestPyPI public routes and unavailable hosts remain unsatisfied.
4. Follow failing stages to their receipt, command indexes and raw stdout/stderr.
   Review dependency versions and runtime paths in the retained observations.
5. Accept the selected scope only when `outcome` is `complete`, `evidence_valid`
   and `release_qualified` are true, and the scope meets the intended release
   requirements. Record the operator's decision with the archived bundle.

| Outcome | Meaning and next action | Exit |
| --- | --- | --- |
| `complete` | Every selected requirement passed with valid evidence. Review scope and publisher comparison before acceptance. | 0 |
| `failed` | A case, journey or required Actions job failed. Inspect its diagnostic and command logs. | 1 |
| `incomplete` | Required evidence is missing, a route is pending, or a host is blocked. Supply the missing execution capability and rerun the whole attempt. | 1 |
| `invalid` | Evidence is malformed, inconsistent or missing a referenced file. Inspect `diagnostics`; claimed check passes cannot establish qualification. | 2 |

An invalid plan or manifest prevents report assembly and exits 2. Inspect the
failed command logs. Missing output, changed wheel bytes, duplicate receipts
and receipts from another attempt require a new execution.
Retain the failed bundle. For a hosted retry, rerun all jobs in Actions. For
a local retry, start a fresh plan.

A driver, support declaration or runner change also requires a new plan. Report
rendering may be repeated from unchanged retained evidence into a new directory;
that does not constitute a new candidate execution.

A complete report establishes distribution behavior only within its declared
scope. It does not qualify excluded environments, every Python/OS combination,
source installation, model construction/validation, or actual assistant discovery
and modeling. Publication remains a separate operator decision.

## Archive the evidence

Copy the entire report bundle to the release's durable evidence location. Keep the failed attempts used for diagnosis
alongside the accepted attempt, with their original identities. Include the driver
revision and the operator's scope/acceptance decision in the archive record.

Verify `checksums.json` after copying or extracting the bundle. It maps each
relative bundled filename to SHA-256 and excludes itself; verify every listed file
against its digest. These checks detect accidental corruption, not deliberate
replacement of both evidence and checksum inventory. Preserve the archive through
an appropriate trusted storage process when its provenance matters.

No public qualification is implied by the driver's offline tests or sample
reports. Before relying on live release readiness, publish the selected candidate
and any predecessor to the declared indexes and execute the intended plan on
matching hosts. Public installer and automatic-upgrade coverage requires PyPI;
TestPyPI manual evidence cannot satisfy those routes.
