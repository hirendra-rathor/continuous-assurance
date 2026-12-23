# Developing Continuous Assurance

Use this guide to prepare the repository environment and select development
checks. For corpus validation, inspection, and application operation, use the
[operating guide index](docs/README.md).

## Prepare The Environment

Use Python and Node releases allowed by [the Python project](pyproject.toml) and
[the Node package](package.json), along with uv, npm, and Git. Repository checks use the OPA
executable pinned in the [release manifest](distribution/opa/release.json). The
[environment setup](.codex/setup.md) installs and verifies the matching asset. Set `OPA` to its
absolute path if it is outside `PATH`.

Install the locked Python and Node environments for repository validation:

```sh
uv sync --locked --all-groups
npm ci
```

`uv sync` installs `continuous_assurance` as an editable package, including the
shared schema and YAML utilities it uses. Product imports work from ordinary
Python processes as well as pytest. `bash .codex/setup.sh` also provisions a
verified OPA executable with the Python and Node tools.
The distribution includes the MCP dependencies for application tests and server
execution.

The appropriate check for a modeling skill depends on where it runs.

- **During development**, [test the local build](docs/maintainers/test-local-builds.md)
  in the editable checkout or an isolated installation. The
  [plugin development guide](docs/maintainers/develop-plugins.md) covers
  changes shared by the standalone and MCP plugins.
- **Before deployment**, [qualify the candidate](docs/maintainers/qualify-system-modeling.md)
  with disposable source repositories and isolated assistant profiles.
  Run native host checks locally.
- **To investigate a run**, [profile system model operations](docs/maintainers/profile-system-model-operations.md)
  or [evaluate modeling results](evaluations/README.md).

Platform wheels and offline packaging tests require the exact upstream release
asset pinned in `distribution/opa/release.json`. A package manager build with the
same OPA version may have different bytes. Run `.codex/setup.sh` without an
external `OPA` override to prepare the verified executable, or set
`CA_OPA_ASSET_DIR` to a directory containing the pinned asset under its original
filename. See the
[wheel build and OPA update procedure](distribution/opa/README.md) for other
targets and offline preparation.

### Updating runtime and renderer dependencies

Qualify each Markdown parser update against the source-coordinate contract. The
adapter instruments block and inline rules to preserve Unicode offsets, original
line endings, table cells and link spans. Run the Markdown and layout suites
before changing the exact parser pin. Run the stdio server suites after an MCP
SDK update. Its JWT and OpenTelemetry dependencies ship with the SDK, although
the stdio transport does not accept HTTP authorization or trace headers.
[Markdown adapter requirements](src/continuous_assurance/source_markdown/design.md)

When updating the [renderer dependencies](package.json), check that the
[lockfile](package-lock.json) retains the
[KaTeX security fix](https://github.com/KaTeX/KaTeX/security/advisories/GHSA-238p-pmpm-9mq7).
Install the candidate lockfile with `npm ci` and run `make validate-mermaid-render`.
The browser check covers state diagrams with both labeled and unlabeled
transitions. A change in how Mermaid represents empty labels can leave the
diagram visible while disabling node and transition selection.

### Investigating fresh Python dependencies

In [Test platforms and dependencies nightly](.github/workflows/test-platforms-nightly.yml), open the failed
**Fresh runtime dependencies** job. If pip could not install the wheel, check
the resolver output for conflicting requirements or missing distributions for
that Python version and platform. After installation, download the matching
`dependencies-*` artifact. Use `install.json` to trace a package to the
requirement that pulled it in. Compare `runtime.txt` with `uv.lock` and the
last passing run.

- **Compatibility failure.** Download the matching original wheel from the same
  run. In a new virtual environment on that platform, reproduce the installation
  with `python -m pip install -c runtime.txt PATH_TO_WHEEL`. Vary one suspect
  version at a time in a copy of the constraints and repeat the failed check.
- **Advisory.** Review the ID, affected versions and available fixes in the
  [pip-audit](https://pypi.org/project/pip-audit/) output. Check whether the
  affected code runs in the toolkit and whether the parent dependency allows
  a fixed version. A failed lookup leaves the audit incomplete.

Fix the incompatibility and add a regression test where possible. If pip must
avoid a broken release or require a security fix, narrow the relevant runtime
requirement in [pyproject.toml](pyproject.toml). Document when a temporary
constraint can be removed. Refresh `uv.lock` and run the affected locked
suites. Changing the lock alone leaves wheel installs unchanged. Start a new
[nightly run](#validation-checkpoints) on the candidate branch to verify a
fresh resolution and repeat the audit.

## Validation Checkpoints

1. **During development.** Commits require no Git hook or validation checkpoint.
   Choose focused checks for the behavior you change. The
   [suite inventory](tools/testing/suites.yaml) identifies owners, consumers,
   and test layers. For a schema change, run
   `make validate-schemas` and the tests exercising the changed contract. For
   changes to version declarations or the version guide template, run
   `make validate-versions`. `make validate-pre-commit` is an optional check
   of the working changes.

2. **Before opening or updating a PR.** Fetch its intended base and run the
   branch checkpoint. Plain `make` builds the skills-only plugin.

   ```sh
   make validate-pre-pr BASE=origin/main
   ```

   The comparison includes staged, unstaged, and non-ignored untracked files.
   The local pre-PR checkpoint runs affected unit and component tests, including
   the frontend unit suite when selected, plus lint and type checks. Shared or
   unknown inputs widen the selection to every component within those layers.
   Deliver the state tested and follow the
   [shared validation rules](guidance/foundations/core/repository-invariants.md#deterministic-and-semantic-validation)
   when the candidate changes.

   To preview the plan, use the following command.

   ```sh
   make validate-pre-pr PLAN=1 BASE=origin/main
   ```

   A preview establishes no validation result. Execution commands print their
   plan, run its checks, and report a fresh evidence directory. Investigate a
   nonzero exit before delivery. See [results and recovery](#results-and-recovery).

3. **Documentation changes.** For changes classified as documentation-only,
   local and PR checkpoints run whitespace checks without software tests.
   Review the wording and affected references under the
   [documentation validation rules](tools/testing/design.md#documentation-changes).
   If a requirement, instruction, or example changes software behavior, register
   its path under the owning component's `sources` in the [suite inventory](tools/testing/suites.yaml)
   so subsequent checkpoints select its checks. The main checkpoint runs the complete software suite even for
   documentation changes.

4. **Hosted Linux validation.** [Validate pull requests and main](.github/workflows/validate-changes.yml)
   checks each PR against its base revision. Software PRs run the unit and
   component baseline, smoke cases, changed tests, affected integrations, and
   end-to-end tests for directly changed components and the affected packaging
   consumer. PRs that change wheel inputs or trigger a full selection also
   build and test the installed Linux x64 wheel. A newer PR revision cancels
   the previous run. Every push to `main` runs the complete Linux suite,
   including after a documentation merge. To reproduce a checkpoint locally,
   use the corresponding command.

   | Scope | Command |
   | --- | --- |
   | Pull-request selection, including affected integration tests | `make validate-pr BASE=origin/main` |
   | Complete software suite | `make validate-main` |
   | Complete software suite with Python coverage | `make validate-ci` |

   The **Required validation** job reports the result of the selected checks.
   After the workflow has run successfully, select this GitHub Actions check
   in the `main` ruleset to require it before merge. To collect combined Python
   coverage, run **Validate pull requests and main** in Actions with checkpoint `coverage`.

5. **Cross-platform validation.** GitHub schedules
   [**Test platforms and dependencies nightly**](.github/workflows/test-platforms-nightly.yml) for 3:17 a.m.
   Eastern every day on the latest commit on `main`. It builds and verifies
   the five platform wheels, [checks fresh Python dependencies](#investigating-fresh-python-dependencies)
   and runs the Windows source cases on NTFS.
   For a manual run, both `main` and the branch or tag you select must contain
   `.github/workflows/test-platforms-nightly.yml` with the `workflow_dispatch` trigger.
   In Actions, choose **Run workflow** and select the branch. For a tag, run
   `gh workflow run test-platforms-nightly.yml --ref TAG`. Inspect the wheel and dependency
   jobs and the Windows source report for that revision. GitHub retains their
   artifacts for seven days.

To [build and release the Python package](distribution/python-release.md),
choose a destination or retain the build for inspection. Each publication
includes a Linux installation check. For broader coverage, run
[Verify a published Python release](tools/release_qualification/operations.md#run-the-manual-github-workflow).
For a local wheel, use the
[development installation procedure](docs/maintainers/test-local-builds.md).
To verify the public skills-only plugin locally or publish a reviewed ZIP to
GitHub Releases, follow the [plugin build and release guide](docs/maintainers/test-and-release-standalone-plugin.md).

The generated [supported-version guide](VERSIONS.md) links to the authoritative
layout and package declarations. Run `make validate-versions` after changing a
supplied release or the template. Commit the regenerated guide with its inputs.

## Focused Development Checks

`make validate-lint` runs Ruff's `F` and `B` correctness rules across the core
package and all three shipped applications. `make validate-types` runs mypy on
the module list in `pyproject.toml`: captured source records, compiler references
and orchestration, snapshot qualification, Agent Tools paths and errors,
Design Explorer resources and navigation, and all Corpus MCP modules. The locked
development dependencies provide both tools and the external library stubs.
Mypy checks existing annotations and follows imported signatures without reporting
errors outside that initial module list. Unannotated function bodies remain
outside this first baseline. Expand coverage when the owning behavior and annotations are ready;
do not silence a package to make the check pass.

Both checks run during local software branch validation. A failed static check does not suppress the other checks, and its
output and status remain in the checkpoint report. Documentation-only checks
retain their whitespace-only route. See the
[Ruff configuration](https://docs.astral.sh/ruff/configuration/) and
[mypy configuration](https://mypy.readthedocs.io/en/stable/config_file.html) for
tool options. Temporary per-file waivers name the owning cleanup and removal
condition beside the rule in `pyproject.toml`; local suppressions explain the
specific invariant that makes a reported pattern intentional.

Use component targets to investigate a change or failure. They select the named
components without expanding their consumers. Delivery checkpoints perform that
expansion automatically; a component target does not replace the branch check.

| Component or boundary | Focused target |
| --- | --- |
| Source capture, Markdown, and corpus commands | `make validate-authoring` |
| Compiler, projection, and profiles | `make validate-compilation` |
| Integrity Engine and Rego policies | `make validate-integrity` |
| Integrated corpus validation and area upgrades | `make validate-corpus` |
| Graph Access and its snapshot query suites | `make validate-graph-access` |
| Corpus lenses and reconciled navigation | `make validate-corpus-lenses` |
| Schemas, areas, compiler, and integrity contracts | `make validate-contract` |
| Schema documents and embedded examples | `make validate-schemas` |
| Design Explorer application layers and frontend | `make validate-design-explorer` |
| Shared runtime and stdio MCP | `make validate-corpus-mcp` |
| Stdio process and MCP scenarios | `make validate-corpus-mcp-integration` |
| Agent Tools operations and contracts | `make validate-agent-tools` |
| Reusable visualizer foundations | `make validate-visualizers` |
| Explore System, Proposal, Review, Trace, and their installer | `make validate-skills` |
| JavaScript behavior and syntax | `make validate-design-explorer-frontend` |
| Design Explorer browser scenarios | `make validate-design-explorer-browser` |
| Mermaid rendering scenarios | `make validate-mermaid-render` |

The Design Explorer target includes its browser cases. Installed-wheel checks have a
shared packaging owner and join application changes through checkpoint consumer
selection. To investigate a component with no Make alias, or several components
together, use their names from the [suite inventory](tools/testing/suites.yaml):

```sh
uv run --locked python -m tools.testing --stage component --component packaging
uv run --locked python -m tools.testing --stage component --component compiler --component graph-access
```

`make validate-routine` runs all parallel-safe Python cases;
`make validate-sequential` runs all serial Python cases. Neither runs the native
schema or JavaScript commands. These are broad investigation selections,
independent of changed paths.

### Selection And Execution Options

The [shared test guide](tests/README.md) locates tests by layer and owner.
The [classification requirements](tools/testing/design.md#test-classification)
define layers and orthogonal markers. Use direct pytest selection when an
investigation needs marker expressions or individual files:

```sh
make validate-compilation PYTEST_ARGS='-k captured --durations=10'
make test PYTEST_ARGS='-m "unit and scope_graph_access"'
make test PYTEST_ARGS='-m "component and scope_graph_access"'
make test PYTEST_ARGS='-m contract'
make test PYTEST_WORKERS=0 PYTEST_ARGS='tests/integration/compiler/test_compiler_failures.py -x'
```

| Option | Use |
| --- | --- |
| `PLAN=1` | Preview a runner-backed Make target without executing checks. Pass it on the Make command line. |
| `BASE=REF` | Select the comparison revision; branch checkpoints use its merge base with `HEAD`. Pass it on the Make command line. |
| `PYTEST_WORKERS=N` | Change parallel-lane workers from the local default of four. Zero runs in-process; an empty value omits xdist arguments. |
| `PYTEST_ARGS='...'` | Supply name filters or reporting options for component, routine, or sequential investigations. Checkpoints reject this option; use `make test` for marker or path exclusions. |
| `COVERAGE=1` | Add Python coverage to a runner invocation. |
| Runner `--component NAME` | Add a component to a checkpoint, or select it in the component stage; repeat for several names. |
| Runner `--all` | Select every component within the stage's test layers. |
| Runner `--report-dir PATH` | Choose the parent directory for fresh invocation reports. |
| `TEST_LANE=parallel`, `serial`, or `journey`, or runner `--lane` | Select one hosted execution category. Local delivery checkpoints require `all`, the default. |
| `TEST_SHARD=INDEX/COUNT` or runner `--shard INDEX/COUNT` | Partition the hosted parallel lane. Local pre-commit and pre-PR checkpoints reject sharding. |

Runner options use `uv run --locked python -m tools.testing --stage STAGE`.
Use `make test` for unrestricted pytest invocation and `PYTEST` overrides.
Checkpoint commands clear inherited `PYTEST_ADDOPTS`; exported `PLAN`, `BASE`,
and `PYTEST` cannot silently change their execution. If a local checkpoint
reports an inherited lane, shard, or filter, unset `TEST_LANE`, `TEST_SHARD`, or `PYTEST_ARGS` and
rerun it. Use zero workers when selecting process-sensitive cases directly
through `make test`.

### Maintaining Test Classification

Before changing the runner, inventory, or CI cadence, read the
[validation requirements](tools/testing/design.md).

1. **Test ownership and layers.** Register new test files in
   [the inventory](tools/testing/suites.yaml) with their component and default
   layer. Shared suite directories, inventory layers, and explicit markers must
   agree. Move a case to the right directory when its layer differs. Colocated
   application suites may use explicit markers for mixed layers. Collection
   errors identify missing or conflicting classifications.

2. **Maintain consumer dependencies** when a suite begins exercising another
   component, including subprocess, schema, and runtime-file inputs that
   imports cannot reveal.

3. **Run the focused runner regressions** while changing
   the runner, inventory, or CI cadence.

   ```sh
   make test PYTEST_ARGS='tests/component/validation tests/integration/validation'
   ```

   The required checkpoints then select broader checks for these shared inputs.

## Browser And Process Prerequisites

Use the prepared Python environment, OPA, and locked Node tools. Browser checks
need Chrome or Chromium; set `DESIGN_EXPLORER_CHROME` if discovery cannot find the
executable. Make selects the checkout's locked Mermaid CLI by absolute path.
The [shared environment setup](.codex/setup.md) prepares the matching browser and
OPA and writes their paths to a file you can source for a validation command.

Browser and process checks bind local HTTP ports and use temporary corpora and
settings. They require no personal corpus or live-service credentials. Missing
tools fail validation; prepare the environment and rerun the affected checkpoint.
The browser and Mermaid targets in the table run without xdist workers.

## Results And Recovery

1. **Read the result.** Each execution prints the path to
   `.validation-reports/<invocation>/result.json`. Read its `outcome`, selected
   scope, and per-command exit statuses, then use the adjacent command logs and
   JUnit files to investigate failures. The runner reports an empty Python lane
   separately from a pass.

2. **Recover from an interruption.** An interrupted report is incomplete.
   Retain it for diagnosis and run a new checkpoint after correcting the cause.

3. **Timing comparisons.** When comparing speed, use equivalent selections
   and prepared environments. Retain the revision, changed paths, worker count,
   Python and dependency versions, and environment with the report. Recorded
   command wall times exclude dependency installation. JUnit case durations
   include setup and teardown and can overlap across workers, so their sum is
   not elapsed checkpoint time.

4. **Coverage reports.** Fresh invocations do not reuse earlier coverage data
   automatically. Coverage runs add `coverage.xml` and `htmlcov/` under the
   invocation directory. Use the reports to inspect untested accepted behavior
   and rejection paths within [the coverage scope and limits](tools/testing/design.md#execution-evidence).

## Review Diagrams

The package diagrams use Mermaid's ELK layout, supported by the repository's
locked Mermaid CLI. Render an SVG for inspection and zooming, for example from
the repository root:

```sh
./node_modules/.bin/mmdc \
  -i src/continuous_assurance/corpus_sources/component-design.mmd \
  -o /tmp/corpus-sources.svg -b white
```

### Maintain Review Diagrams

Review the local component or authoring-check diagram when a change affects a
depicted class, interface, processing responsibility, or failure path. Review
the verification diagram when a change affects its test boundaries, fixtures,
or assertions. A shared-interface change may affect diagrams in several
directories; restrict the review to those that depict the affected interface.

Changes confined to an unrepresented helper implementation do not require
diagram review. Render and visually inspect diagrams whose graph definition or
rendering configuration changes. Reuse prior rendering evidence when only a
diagram's location or comments change.

For readable flowcharts, put each styled node declaration on its own line and label dashed edges
with `a -.->|label| b`. Render changed diagrams and inspect their labels and connections.
