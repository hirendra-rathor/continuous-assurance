# Publish a reviewed candidate to TestPyPI

The [TestPyPI candidate workflow](../.github/workflows/publish-testpypi.yml)
builds and tests the five platform wheels. A maintainer reviews those wheels
before selecting the build in a second manual run that publishes them to TestPyPI.
Both runs use `main` in `hirendra-rathor/continuous-assurance`.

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

Compare the repository, revision and attempt in `candidate.json` with the
selected run. Archive the wheels and manifests if you need them beyond 30 days.
`expected-artifacts.yaml` contains the filenames and hashes for qualification.
`install-manifest.json` adds the locked runtime dependencies used by the installer.

## Publish the selected build

The TestPyPI project `continuous-assurance` trusts GitHub owner `hirendra-rathor`,
repository `continuous-assurance`, workflow filename `publish-testpypi.yml`,
and environment `testpypi`. The GitHub environment allows deployments from the
`main` branch. Only the upload job can request the short-lived identity token.
This staging workflow uses the reviewed wheel hashes for verification and
keeps separate Sigstore attestations disabled.
[TestPyPI publisher settings](https://test.pypi.org/manage/project/continuous-assurance/settings/publishing/)

```sh
gh workflow run publish-testpypi.yml --ref main -f mode=publish \
  -f candidate_run_id="$build_run_id" -f candidate_attempt="$build_attempt"
```

The workflow checks the build’s provenance, its place in `main` history and
the retained wheels against the original builder hashes. It compares the
reviewed files with those already on TestPyPI and uploads only missing wheels.
After an interrupted upload, select the **same build and attempt** again.
Matching files are skipped. An unexpected, yanked or mismatched file stops
publication and requires investigation. If the originals have expired or the
package version or platform declarations have changed, build and review a new
candidate. Rebuilding a version can produce different bytes.

After publication, pass the reviewed wheel hashes to the
[release qualification workflow](../tools/release_qualification/operations.md#run-the-manual-github-workflow).
