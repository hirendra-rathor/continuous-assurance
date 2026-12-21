# Publish reviewed wheels to TestPyPI or PyPI

The [Python package release workflow](../.github/workflows/publish-testpypi.yml)
builds and tests the five platform wheels once. A maintainer reviews the build
and selects its run ID and attempt in a separate publication run for each
destination. Build and publication runs use `main` in
`hirendra-rathor/continuous-assurance`.

## Build and review

Merge the intended [release version](../product/design/versioning-specification.md)
and matching `uv.lock` before building. Wheel filenames use the normalized
Python version, for example `0.3.0rc1` for `0.3.0-rc.1`.

```sh
gh workflow run publish-testpypi.yml --ref main -f mode=build
gh run list --workflow publish-testpypi.yml --branch main
```

Select the successful build and its attempt number in Actions. Each builder
records the SHA-256 of its original wheel and the ID assigned by GitHub. After
the native installation and metadata checks pass, the workflow retains the
complete candidate for 30 days. Set `build_run_id` and `build_attempt` to the
reviewed values, then download into a fresh directory and check the hashes.
If the build failed, use **Re-run all jobs** to produce and test all five
originals in one attempt before selecting it.

```sh
gh run download "$build_run_id" --name "testpypi-candidate-$build_run_id-$build_attempt" --dir reviewed
jq '.source, .version' reviewed/candidate.json
(cd reviewed && jq -r '.expected_artifacts[] | "\(.sha256)  dist/\(.filename)"' candidate.json | shasum -a 256 -c)
```

Compare the repository, workflow, revision and attempt in `candidate.json` with
the selected run. If you identify a release by tag, check that the tag matches the
version declared in the build commit and resolves to the same revision.
`expected-artifacts.yaml` lists the wheel filenames and SHA-256 hashes for
independent qualification. Archive the candidate directory if you need the
wheels and review evidence beyond 30 days.

## Configure publishing and production approval

Each index has its own Trusted Publisher registration for the `continuous-assurance`
project. Use GitHub owner `hirendra-rathor`, repository `continuous-assurance`,
and workflow filename `publish-testpypi.yml` in both registrations.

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
job uses the reviewed wheel hashes and disables separate Sigstore attestations.
The PyPI job uses the publishing action’s default attestations. The candidate
manifest records the original build commit and its wheel hashes.

## Publish the selected build

Set the workflow’s `index` input to `testpypi` (the default) or `pypi`. Both destinations
use the same build ID and attempt. A direct PyPI publication reads only PyPI.

```sh
gh workflow run publish-testpypi.yml --ref main -f mode=publish \
  -f index=testpypi -f candidate_run_id="$build_run_id" -f candidate_attempt="$build_attempt"
```

To promote a build you already staged, select PyPI and request the extra
TestPyPI check. Preparation stops unless all five staging filenames and SHA-256
hashes match the build. The production job uploads the retained build files.

```sh
gh workflow run publish-testpypi.yml --ref main -f mode=publish -f index=pypi \
  -f candidate_run_id="$build_run_id" -f candidate_attempt="$build_attempt" -f verify_testpypi=true
```

Preparation checks the build’s provenance, its place in `main` history and the
retained wheels against the original builder hashes. It then compares the
reviewed files with the selected destination and selects only missing wheels.
For PyPI, review the destination, source revision, build attempt and filenames in
the run summary before approving. A complete match finishes without an upload.

If you decide against publishing while a production run awaits approval, reject
the deployment or cancel the run. While it waits, GitHub keeps one later PyPI
run pending. A newer PyPI dispatch replaces that pending run.

After an interrupted upload, select the **same destination, build and attempt**
again. An unexpected, duplicate, yanked or mismatched file stops publication.
If the originals have expired or the package version or platform declarations
have changed, build and review a new candidate. Rebuilding a version can produce
different bytes. Wheels with changed bytes need a new version if that filename
was already published.

After publication, pass the reviewed wheel hashes to the
[release qualification workflow](../tools/release_qualification/operations.md#run-the-manual-github-workflow).
Once the wheels are available on PyPI, users can
[install the release](../docs/install-skills.md) without a separate release
record in Git or a GitHub Release. The shell installer uses production PyPI.
For packages installed by name, `ca upgrade` and `ca upgrade --check` use the
virtual environment’s pip sources, so a private mirror must carry the release
for users who rely on that mirror alone.
