# Build and release the Python package

Merge the intended [release version](../product/design/versioning-specification.md#software-releases)
and matching `uv.lock` before starting a release. Wheels use the normalized
Python version, for example `0.3.0rc1` for `0.3.0-rc.1`. Before the first upload
or after changing the workflow filename, check the
[publisher registrations and environments](#configure-publishing-and-production-approval).

PyPI and TestPyPI display the [package description](python-package-description.md)
embedded in the distribution. Before building, check that it introduces
the toolkit and links to the [documentation index](../docs/README.md).
Use absolute links so they resolve on both package indexes.

## Run a release

Open **Actions → [Build and release the Python package](../.github/workflows/release-python-package.yml) → Run workflow**
in `hirendra-rathor/continuous-assurance`. Select `main` and leave the optional
build field empty for a new build.

| What would you like to do? | Result |
| --- | --- |
| Build and test only | The default retains the verified wheels for inspection. |
| Build, test and publish to PyPI | For a routine release, review the summary and approve the production deployment in this run. |
| Build, test and publish to TestPyPI | Rehearse changes to packaging or publishing without affecting PyPI. |

To start a routine release from the command line, run

```sh
gh workflow run release-python-package.yml --ref main -f mode='Build, test and publish to PyPI'
```

The workflow builds all five wheels once, checks their metadata and native
installations, then verifies the original builder hashes and bundled OPA
executables. For publication it compares those same wheels with the selected
index. Direct PyPI releases do not depend on TestPyPI.

Before an upload to PyPI, the workflow waits up to ten minutes for
**Validate pull requests and main** to report a successful push to `main`
for the build commit. A failed GitHub API request uses one of the remaining
polls. If validation itself failed, inspect that run before retrying.
In **Review deployments**, confirm the version, destination, source commit
and files to upload in the run summary. Approve only if these are the files
you intend to publish. Reject or cancel to stop the upload.

GitHub serializes releases to each destination through approval and verification.
A newer dispatch can replace a pending run for that destination.

## Check the result

After an upload, or when all files already match, a separate job checks the
published version. It compares every filename and SHA-256 hash with the build
and downloads the Linux x64 wheel from that index. The release metadata and
the listing used by pip can update at different times. The job allows up to
six retries across both checks, 15 seconds apart. A hash mismatch stops the
check immediately. The job verifies the downloaded bytes, installs the wheel
in a clean Python 3.11 environment with dependencies from PyPI, and checks
`ca --version` and `ca --help`.

**If verification fails, the package is already published.** Inspect the job
logs and any retained `release-check-*` logs. For a temporary index or network
problem, rerun only **Verify published wheels and run the installed CLI**.
Investigate conflicting bytes or a broken installation before deciding how to
correct the release. Verification has no upload permissions.

For broader platform, installation and upgrade coverage, run
[Verify a published Python release](../tools/release_qualification/operations.md#run-the-manual-github-workflow)
on `main`. Enter the original `RUN_ID/ATTEMPT` from the build summary in
`build`. If you promoted a build or retried an upload, use the run that
produced the wheels. Verification defaults to PyPI. Select TestPyPI for
a staging rehearsal.

## Reuse a verified build

GitHub retains the original wheels and candidate for 30 days. Copy the
`RUN_ID/ATTEMPT` value from the summary of the run that built the wheels.
Select the desired publication option on `main` and supply the optional
`reuse` field. This skips rebuilding.

- **Resume an interrupted upload** or publish a build you inspected earlier.
  Enter `RUN_ID/ATTEMPT` and select the same destination for a retry. The
  workflow checks the destination again and uploads only missing wheels.
- **Promote from TestPyPI.** Select PyPI and enter `testpypi:RUN_ID/ATTEMPT`.
  The workflow requires every staged filename and hash to match the build.
  Before requesting PyPI approval, it repeats the [installation and CLI
  checks](#check-the-result) against TestPyPI. If the check fails, the
  workflow stops before uploading to PyPI, even if the original build passed.

For example, to promote the build identified by `build_run_id` and
`build_attempt`, run

```sh
gh workflow run release-python-package.yml --ref main \
  -f mode='Build, test and publish to PyPI' -f reuse="testpypi:$build_run_id/$build_attempt"
```

The selected attempt must have completed on `main` in this workflow, and
**Check and retain the complete candidate** must have succeeded even if a
later job failed. Preparation checks that the build commit belongs to the
publishing revision's history and verifies the retained candidate against
the original artifact IDs and hashes. An unexpected, duplicate, yanked or
mismatched file stops publication.

If the build or its tests failed, use **Re-run all jobs** to produce and
test all originals in one attempt. If the originals expired or the version
or platform declarations changed, prepare a new build. Rebuilding can change
the bytes. Use a new version if a filename with different bytes was already
published.

## Inspect or archive a candidate

Set `build_run_id` and `build_attempt` to the original build values. Download
into a fresh directory and check the hashes.

```sh
gh run download "$build_run_id" --name "python-release-candidate-$build_run_id-$build_attempt" --dir reviewed
jq '.source, .version' reviewed/candidate.json
(cd reviewed && jq -r '.expected_artifacts[] | "\(.sha256)  dist/\(.filename)"' candidate.json | shasum -a 256 -c)
```

Compare the repository, workflow, revision and attempt with the selected run.
If using a release tag, check that it matches the declared version and points
to the build commit. Archive the candidate directory to keep the wheels and
`expected-artifacts.yaml` beyond the retention period.

## Configure publishing and production approval

Each index has its own Trusted Publisher registration for the `continuous-assurance`
project. Use GitHub owner `hirendra-rathor`, repository `continuous-assurance`,
and workflow filename `release-python-package.yml` in both registrations.

| Index | GitHub environment | Publisher registration |
| --- | --- | --- |
| TestPyPI | `testpypi` | [TestPyPI project settings](https://test.pypi.org/manage/project/continuous-assurance/settings/publishing/) |
| PyPI | `pypi` | [PyPI project settings](https://pypi.org/manage/project/continuous-assurance/settings/publishing/) or a [pending publisher for the first upload](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/) |

In GitHub, restrict both environments to the `main` branch. For `pypi`, choose
**Selected branches and tags** and add a single **Branch** rule named `main`.
Enable **Required reviewers**, select the people or teams who can approve
production, and clear **Allow administrators to bypass configured protection
rules**. Before making wheels available to the production job, the workflow
checks the branch rule, the required reviewers and the bypass setting.
[Repository environment settings](https://github.com/hirendra-rathor/continuous-assurance/settings/environments)

GitHub holds the upload until a configured reviewer explicitly approves the
deployment. A maintainer who dispatched the run can approve it if they are a
configured reviewer and **Prevent self-review** is off. To require a second
person, enable **Prevent self-review** and designate another eligible reviewer.

Only the two upload jobs can request a Trusted Publishing token. The TestPyPI
job uses the verified wheel hashes and disables separate Sigstore attestations.
The PyPI job uses the publishing action’s default attestations. The candidate
manifest records the original build commit and its wheel hashes.

## Install a production release

Once the wheels are available on PyPI, users can
[install the release](../docs/README.md#11-set-up-the-toolkit) without a separate release
record in Git or a GitHub Release. The shell installer uses production PyPI.
For packages installed by name, `ca upgrade` and `ca upgrade --check` use the
virtual environment’s pip sources, so a private mirror must carry the release
for users who rely on that mirror alone.
