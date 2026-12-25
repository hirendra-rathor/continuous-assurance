# OPA release inputs

Each platform wheel includes the official OPA executable identified by
`release.json`. The SHA-256 values come from the
[upstream release assets](https://github.com/open-policy-agent/opa/releases/tag/v1.20.2).
The macOS wheels require macOS 15 or later on Intel and Apple silicon.
The bundled Mach-O executables have a lower deployment target of macOS 13.
The wheel tags reflect the oldest macOS release we test on both architectures
with [GitHub-hosted runners](https://docs.github.com/en/actions/reference/runners/github-hosted-runners).

The two Linux executables are statically linked. Their wheel tags admit glibc 2.17+ and musl 1.2+ on the
named architecture. The Windows x64 wheel installs the upstream PE executable
as `opa.exe`. The Python code and binary communicate over a subprocess
boundary, so the wheel tag is independent of the Python ABI.

`make build-wheel` selects the build machine's platform. To build another
wheel, set `CA_WHEEL_TARGET` to a key from the manifest. For example:

```sh
CA_WHEEL_TARGET=Linux-aarch64 make build-wheel
```

The build can reuse a matching development executable or download the pinned
asset. For an offline release build, set `UV_OFFLINE=true` and set
`CA_OPA_ASSET_DIR` to a directory containing the upstream files under their
original asset names. `uv build --offline` alone does not pass offline mode to
the build backend. A matching verified development executable can also supply
the native asset. A package manager build with the same version may have different
bytes. The build checks the bytes it will package before creating the wheel.
It resolves local OPA inputs from the source directory before staging, so relative
prepared-asset and executable paths keep their meaning.

Build wheels and source distributions from a Git checkout. The build stages
the working contents of tracked paths before setuptools selects package files.
Existing entries must supply regular-file contents, and file links must resolve
to selected files within the source tree. Unsupported entries stop the build.
The wheel adds the verified OPA executable and generated package metadata.
An unpacked source distribution carries its own file list so it can rebuild a
wheel without Git. Files added beside those sources stay out of the wheel.

## Updating OPA

Verify each new asset against the upstream checksum. Inspect the macOS minimum
deployment version and Linux linkage before retaining the platform tags.
Review the dependencies recorded by `go version -m <binary>` for every target,
including version replacements and the Go toolchain version. For 1.20.2 the
five assets together include 97 Go modules. The source links in
`THIRD-PARTY-NOTICES.txt` identify their versioned Go proxy archives.

Refresh the OPA license, the applicable license and notice texts from those
source archives, and the Go runtime notices. Include the copied sources inside
OPA, especially the AWS notice and the libraries compiled into its embedded
WebAssembly runtime. Keep the corresponding source available for MPL-covered
code and update its source link in the notices. The wheel carries both text
files in its distribution metadata. Update the notices and the manifest
together, then install and validate each wheel on its target platform before
publishing the release.

To build a wheel locally, run `make build-wheel` from a prepared checkout with
the pinned OPA for the target. Install the result on its target platform and
run `ca modeler doctor` to check that the runtime selects the bundled evaluator.
Follow the [local wheel test procedure](../../docs/maintainers/test-local-builds.md#test-a-build-from-this-worktree).
For Windows, the `windows-wheel` job in the [wheel workflow](../../.github/workflows/build-and-test-wheels.yml)
shows how to install and verify the wheel in Command Prompt.

Native verifiers use the runtime file hashes in `uv.lock`. On Intel macOS,
the locked cryptography release supplies a source archive. The verifier builds
it with the runner's Rust and OpenSSL, the locked CFFI dependency, and the
Python build tools pinned in `distribution/macos-intel-build.txt`.
Windows also installs pytest from its wheel-hash requirements and the two
native assistant executables from the npm lock under `tools/windows_workflow/`.
A setuptools update requires the backend wheel hash in
`distribution/build-constraints.txt`.

After installing the wheel on Windows, [build a Design Graph](../../docs/user/build-and-maintain-a-design-graph.md)
in a test project. Commit a change, then [update the graph](../../docs/user/build-and-maintain-a-design-graph.md#resume-or-update-a-system-model)
and check that the baseline matches the new commit.
