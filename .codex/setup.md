# Prepare the contributor environment

Use a trusted development checkout with Git, Make, uv, npm and supported
Python and Node releases. Setup runs `uv sync --locked --all-groups` and
`npm ci` to install the locked dependencies, including the MCP server and
Mermaid CLI. It writes the tool paths to a file for use in a validation shell.
[Development prerequisites](../DEVELOPMENT.md#prepare-the-environment)

```sh
bash .codex/setup.sh
```

The generated file sets `OPA`, `MMDC`, `DESIGN_EXPLORER_CHROME` and the
browser and dependency cache locations. Source it only from a checkout you
trust. For example, load it in a subshell when running a selected schema check.

```sh
( source .codex-runtime/environment.sh && make validate-schemas )
```

The subshell limits those settings to the selected check. To use a different
tools directory, set `CODEX_CLOUD_RUNTIME_DIR` to an absolute path
you control and source `environment.sh` from that directory.

Setup uses curl to download the pinned OPA release for Linux or macOS on
x86-64 or ARM64. It verifies the SHA-256 digest before installing or reusing
`.codex-runtime/bin/opa`. To supply an existing OPA, set `OPA` to its absolute
path. Setup and `bash .codex/setup.sh --check` require OPA 1.8 or later with Rego v1.
The check verifies prerequisites without installing dependencies.
[OPA release manifest](../distribution/opa/release.json)

By default, Puppeteer installs the Chrome build for the locked Mermaid CLI.
Set `PUPPETEER_EXECUTABLE_PATH` to an installed browser's absolute path before
setup to skip the download. The validation browser wrapper supplies desktop
hover and pointer settings for the interaction tests. Local validation and
diagram rendering use Chromium's sandbox.

## Codex cloud validation

In Codex cloud, select supported Python and Node versions in the environment
settings. Run `bash .codex/setup.sh` during setup and maintenance so a resumed
environment uses the tools for its current lockfiles. Ordinary repository
validation can run offline after dependency installation. Source the
generated environment file when invoking validation in the agent phase.
[Codex cloud environment settings](https://learn.chatgpt.com/docs/environments/cloud-environment)

A disposable CI runner that cannot start a sandboxed Chromium process may set
both `CI=true` and `CA_CI_DISABLE_CHROMIUM_SANDBOX=1` for the validation job.
That opt-in applies to the browser journeys and Mermaid subprocesses in that job.
For a Codex cloud container with that restriction, set both variables in its
environment settings before running validation.

## Remove startup settings installed by earlier versions

If you ran an older setup script, open `~/.bashrc`, or the file you selected
with `CODEX_CLOUD_SHELL_INIT`. Find the two markers for the affected checkout.
They use this form, with the checkout's absolute path in parentheses.

```text
# >>> continuous-assurance Codex cloud tools (/path/to/checkout) >>>
# <<< continuous-assurance Codex cloud tools (/path/to/checkout) <<<
```

Remove those two lines and the exports between them. Preserve other shell
settings and any blocks belonging to other checkouts. Open a fresh terminal
and use `type -a mmdc` to check which installations your shell can find.
Rerun setup and use its environment file for contributor validation.
