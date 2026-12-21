# Repository Validation Requirements

This detailed design defines the classification, selection, execution, and
evidence requirements for repository validation. Focused local checks must
support short development iterations while broader checkpoints retain complete
product qualification. These checks exercise software and bounded fixtures;
they do not establish the correctness of an external Assurance Corpus.

The [Linux CI workflow](../../.github/workflows/validate-changes.yml) uses the same test
selector as the local Make checkpoints. The [nightly workflow](../../.github/workflows/test-platforms-nightly.yml)
qualifies native platforms on the default branch and also accepts manual runs.

## Test Classification

Classify each collected Python test by the boundary its scenario exercises.
The four layers follow the [test kinds in the Compact Verification model](../../modelers/compact/semantic-areas/verification/semantic-model.md#value-definitions).

| Layer | Boundary |
| --- | --- |
| `unit` | One small implementation responsibility, such as cursor encoding or path validation, under controlled inputs. |
| `component` | One component through its API, including the collaborators it needs internally, such as a parser, schema, or temporary file tree. |
| `integration` | Cooperation between components or an external adapter, such as Git capture, compilation, Python/OPA evaluation, or HTTP delivery. |
| `e2e` | A supported user journey through the assembled application, such as a public validation command, browser navigation, or an installed application. |

The [shared test directory](../../tests/README.md) groups modules by their default
layer, then by owning component or end-to-end journey. Application suites stay
with their applications. The [suite inventory](suites.yaml) owns component source paths,
consumer dependencies, and each test file's default layer. Shared directory layers
and inventory layers MUST agree. Explicit markers in shared suites MUST agree
with their directory; move a case when it belongs at another layer. A mixed,
colocated application module may declare one explicit layer marker to replace
its inventory default. The collection hook applies these classifications before
pytest evaluates `-m`. Conflicting declarations and unclassified files fail
validation; repeated declarations of the same layer agree. Discovery uses
pytest's configured file patterns, so removing a pattern cannot silently hide
an inventoried suite.

`pytest.mark.contract` identifies tests whose subject is a declared exchange,
record, vocabulary, or compatibility rule. Apply it to the module when that
subject is shared throughout, or to the relevant class or function in a mixed
suite. For example, a payload schema can be tested at unit scope, while checking
that two implementations accept the same paths exercises their integration.

`serial` identifies process and concurrency cases that need an uncontended
pytest session. `journey` identifies the long end-to-end lifecycle workflow that
has its own hosted job. It remains parallel-safe locally and MUST NOT also be
serial. `smoke` identifies a bounded representative journey. These execution
markers do not replace the test's layer. Component markers such as `scope_graph_access`
allow explicit investigation without maintaining additional test lists.
Inventory `serial` and `journey` entries name whole files; `smoke` entries name functions or
class methods without parameter suffixes. Collection rejects stale smoke entries
when their file is collected in full, before marker or shard filtering. Explicit
node selection can omit other smoke cases in that file.

The optional pre-commit and hosted PR selections use `changed_test` to retain
every case in a modified test file. Local pre-PR selects that file's unit and
component cases. The marker records selection input and adds no test layer.

The JavaScript behavior suite is classified as a unit check in the inventory;
its Python/browser consumers retain their own layers. Colocated Rego tests
verify policy units, while their Python launchers qualify the OPA integration.
The inventory retains these launchers so policy rules remain reachable through
the complete suite.

## Mechanical Selection

The optional pre-commit selection compares the current working tree with `HEAD`, including
staged, unstaged, and non-ignored untracked files. Pre-PR and PR selection compare
with the merge base of `HEAD` and `origin/main`; `--base REF` supplies another
base. Renames contribute both paths, and deleted paths remain inputs. The runner
neither fetches nor stages files. Missing comparison history MUST widen selection
to every component within the stage's test layers and explain the fallback.

The inventory's consumer graph MUST drive expansion. A source path may reach more
than one component. Some core groups consume shared types and validators from
one another; the selector expands these mutually dependent groups together until
the affected set stops growing. Unknown component references fail validation.
Changes to shared setup, dependencies, selection machinery,
and shared fixtures select every component. Unmapped paths also select every component
and explain the fallback. The PR exceptions below cover documentation and an
isolated Ruff release update. Source ownership takes precedence over documentation
patterns, including the architecture Markdown that supplies the universal compiler registry.

Test ownership includes the components exercised by a suite, even when its file
is located elsewhere. Packaging checks have a shared `packaging` owner that
consumes the installed applications. The `diagnostics` owner covers the catalog
checks across core code and policies. A regression audit checks explicit Python
imports against the declared consumer graph; subprocess and runtime-file seams
have focused selection regressions. These checks do not infer selection at runtime.
The inventory lists documentation trees and adjacent design documents that can
take the documentation path. Scope implementation directories to the code and
resources a component uses and declare its explanatory documents explicitly.
Unmapped Markdown and Mermaid files select every component. Register
Markdown that supplies runtime definitions, agent instructions, fixtures, or
packaged resources with its consumers. Those owners and shared-input rules
take precedence over documentation patterns. The same precedence applies to
PNG, JPEG, GIF, SVG, WebP, AVIF, BMP, ICO, and TIFF images in any directory.
Image suffixes match regardless of case. Other structured and executable
inputs require ownership or select every component.

The `skills` component owns Design Proposal, Explore Design, Trace Modeling,
the shared consumer guidance, and the installer. The `modeling-skills` component
consumes these packages to qualify the complete four-skill release bundle.
Standalone package checks validate the instructions and resources; integration
checks exercise installation and replacement in temporary user directories. Those
instruction and resource paths select the component even when their suffix is
Markdown or YAML. The installer tests use temporary skill directories.

Semantic Area impact comes from the existing manifests, including transitive
consumers. A missing manifest, missing dependency, or cycle widens selection.
Current area tests share fixtures across area releases, so any area change runs
the shared area suites and their component consumers. There is no second authored
area dependency graph or attempt to infer dependencies from Python imports.

Hosted software checkpoints validate the [supported-version guide](../../VERSIONS.md).
Its component owns the generator, template, and generated Markdown,
so a guide-only change still selects validation. The check validates release
declarations and compares the rendered guide without rewriting it.

The local pre-PR checkpoint includes the JavaScript unit check when its
component is affected. Every hosted software matrix runs the schema,
supported-version, and JavaScript checks.
Ruff and mypy run in each software matrix and local software checkpoint regardless of the
affected component. The inventory marks these checks with
`layer: static` and `checkpoints: true`; static analysis is separate from pytest's
test layers. Component investigations retain their selected runtime checks,
while an explicit full selection also includes static analysis.

### Documentation Changes

A nonempty change set is documentation-only when every path matches the
inventory's documentation rules and none selects a component or triggers a
fallback. Explicit component or `--all` requests override this classification.
Mixed changes retain the software checks selected by all changed inputs.

For documentation-only changes, pre-commit, pre-PR, and PR checkpoints MUST run
`git diff --check` against their comparison revision, including separate checks
of untracked documents, without collecting or running Python tests or native
software checks. Plans and evidence identify this classification and record the
executed documentation checks; they do not claim software qualification.
Every push to `main` runs all test layers on Linux, including after a
documentation-only change. A manual `main` checkpoint uses the same selection.

Path classification does not establish that a change preserves meaning. Authors
review wording and qualifications, verify affected links and anchors, and render
diagrams whose definitions change. When an instruction, requirement, command,
or example changes software behavior, authors MUST register its path under the
owning component's `sources` in the suite inventory. This mapping selects the
component in both local and hosted checkpoints; a local `--component` option
does not persist selection for hosted CI. Machine-consumed documents remain
registered software inputs; their ownership takes precedence over documentation
patterns.

## Checkpoint Selection

An isolated update to the development Ruff release qualifies with a locked
installation, repository lint and the existing Ruff rejection probe in the
hosted PR planning job. The probe confirms that the configured version reports
F821 on a known invalid file. Only `pyproject.toml` and `uv.lock` may change.
The old and new declarations and
resolutions must agree outside Ruff's development pin, locked version and
release archives. A second dependency on Ruff, an unrecognized lock layout,
or additional changes retain ordinary selection. Explicit component or full
selection also retains the software checks.

Except for these lightweight checkpoints, each stage MUST select the
following Python tests after impact expansion. Missing or shared inputs and an
explicit `--all` select every component. Local pre-PR always applies its layer
limit, including to edited test files and cases marked for the hosted baseline.

| Stage | Python selection |
| --- | --- |
| `pre-commit` (optional) | Baseline tests of affected components and their consumers, integration tests of directly changed components, and every changed test file. |
| `pre-pr` | Unit and component tests of directly changed components and their transitive consumers. |
| `pr` | All baseline tests, smoke cases and changed test files. Run integration tests of affected components and consumers, and end-to-end cases of directly changed components and the affected packaging consumer. |
| `main` | Every active test. |
| `component` | All layers of explicitly named components, without expanding their consumers. |
| `routine` / `sequential` | All parallel-safe Python cases / all serial Python cases, without the native schema or JavaScript commands. |

The baseline includes every unit and component test. A broader case marked
`pytest.mark.checkpoint_baseline` also runs at that cadence. This keeps checks
such as agreement between diagnostic producers and the catalog in routine
qualification when only a consumer changes.

The suite inventory's `wheel_inputs` covers package code and resources, build
and installation tools, and fixtures used by native verifiers. On a software
PR, a change to any owned wheel input, a full software selection, or an explicit
component request selects one Linux x64 wheel job. The job builds and installs
the wheel with its locked runtime, then validates a model with the bundled OPA.
Other owned changes run their selected software tests without a wheel job.
Documentation contributes a wheel requirement when it has software ownership
and supplies a wheel input.

The packaging consumer's end-to-end tests verify installed resources and HTTP
delivery before merge. Linux CI runs the full software suite on each push to
`main`. The manual `coverage` checkpoint also measures Python line and branch
coverage across that suite.

The **Test platforms and dependencies nightly** workflow builds wheels for all five supported targets and
verifies them on matching hosts. The daily run checks the latest revision on
`main` without making each PR or merge wait for every platform. Maintainers
can also dispatch it on a candidate revision. The workflow runs the wheel
matrix alongside the [Windows source tests](windows-source.yaml) on Server
2025 x64. Its NTFS results qualify the same source tests for Windows 11 x64.
The job retains these results independently of installed-wheel smoke and Linux
coverage.

Nightly dependency checks use the verified Linux and Windows x64 wheels to
exercise a fresh pip resolution alongside the locked platform checks. Windows
includes platform-specific requirements. Each installation starts outside the
checkout in an empty environment. The job checks dependency consistency and CLI
startup and audits the installed third-party versions, including transitive
dependencies. A failed startup must still allow the audit to run. On Linux,
the Markdown, layout and stdio MCP suites exercise the same versions even if
the audit reports an advisory. Adding test tools must preserve the resolution
and keep those tools out of the audit. The job retains the versions and pip
report for [failure investigation](../../DEVELOPMENT.md#investigating-fresh-python-dependencies).

Software PR checks collect the selected pytest IDs, including their parameter
names, so a renamed or removed case is reported before merge.
Every selected ID needs a pytest result. A spelling test may be inapplicable
when its reported prerequisite matches an observed lack of filesystem aliases
on the test volume. Missing, duplicate, or unexpected results and other skips
fail the job.

An explicit component adds to a checkpoint's changed-path selection. The
component stage requires at least one component unless full selection is
requested. Unknown components MUST fail instead of producing an empty pass.

The runner MUST reject `PYTEST_ARGS` on checkpoints and clear inherited
`PYTEST_ADDOPTS`, so an interactive filter cannot
silently narrow delivery evidence. Pre-commit and pre-PR also reject sharding or
partial execution lanes, including inherited `TEST_SHARD` or `TEST_LANE` values;
each local checkpoint must cover its complete
selection. Plans expose the lane, shard, worker count, and coverage mode. Component,
routine, and sequential investigations may use name filters and reporting
options, but MUST reject marker replacement and path exclusions that could
override an execution lane. Direct pytest investigation remains unrestricted.

Plan and base overrides MUST be explicit command arguments. Ambient `PLAN`,
`BASE`, and `PYTEST` values cannot alter a checkpoint. The runner starts pytest
with its own Python interpreter so another executable cannot replace validation.

Performance objectives are two minutes for focused local work, five minutes for
PR checks, and ten minutes on main. These are tuning objectives, not enforced
timeouts or measured guarantees. Shared changes deliberately require broader
checks. Cadence changes must use retained measurements; a browser or subprocess
boundary alone is not a reason to remove a scenario from main qualification.

## Execution Evidence

Local checkpoints MUST execute their complete selected parallel-safe cases before
serial cases and run serial cases without workers. Collection starts the long
journey first so its work overlaps other local workers. Hosted checkpoints select
one explicit lane per job. Zero workers supports in-process debugging for
the parallel lane. Check failures do not suppress independent checks; invalid
inventory or Git repository input stops execution before launching tests.
An empty filtered lane is recorded separately from a passed test session.

Each execution creates a new directory under `.validation-reports/`, containing
the selection, commands, exit statuses, wall times, console logs, and per-session
JUnit reports. Each Python report contains setup, call, and teardown durations.
The runner updates its result after each command, preserving completed evidence
when a later command fails. An interrupted report cannot establish completion.
The reported `revision` identifies `HEAD`, while `changed` identifies paths whose
current bytes differ from the comparison. It is not an immutable receipt for
dirty content. Evidence reuse follows the
[shared validation rules](../../guidance/foundations/core/repository-invariants.md#deterministic-and-semantic-validation).

Coverage uses a fresh data file for each invocation and combines its parallel
and serial sessions. It never appends results from a previous run or revision.

Hosted execution uses six parallel shards, one serial job, and one journey job.
The parallel lane excludes serial and journey cases and divides its remaining
cases by a stable hash of their pytest node IDs. Parallel shard zero also runs
static analysis, schema, and JavaScript checks. The serial and journey jobs each
run without pytest workers. This classification determines placement; retained
timings do not reassign cases between shards.

The union of these jobs MUST cover the same checkpoint selection without overlap.
When an operator requests coverage, each job reports its own data. The combined
report requires successful results and coverage data from every parallel shard
and both dedicated lanes in the same workflow run and revision. Local coverage
combines both local sessions, including the journey within the parallel session.

Hosted software validation MUST preserve independent job evidence after
failure. The required check succeeds only when all selected jobs succeed,
including the job that combines coverage when an operator requests it. A newer
PR commit may cancel a superseded run for that PR.

PR CI MUST classify the change before preparing software test dependencies.
Documentation-only PRs execute their checkpoint in that planning job and retain
its result without starting software test shards or installing Node, browser,
OPA, or service dependencies. The required check accepts this route only when
planning and documentation validation succeed. The lint-only route likewise
requires a successful planning job and skips the software shards. Software PRs
require successful planning, software validation and any selected wheel checks.
CI calls the wheel workflow inside the same PR run so superseding a revision
cancels both suites. Only PRs require a planning job.

Failed-job reruns may reuse earlier successful jobs from the same revision and
workflow run. Coverage uses the latest available attempt for each lane or parallel shard and
rejects duplicate evidence within an attempt, future attempts, missing data, or
a failed latest attempt. Attempt-specific artifact names preserve prior evidence.

Coverage's standard path aliases map other checkouts and the subprocess fixtures'
unchanged runtime copies to repository sources. This includes the wheel unpacked
by packaging tests. Fixtures that change Python source must not use these copy
locations: their execution would no longer represent the repository's code.
Unknown missing sources remain report errors, so disappearing files cannot
silently reduce the coverage denominator.

Coverage includes supported Python packages, tools, subprocesses, and unexecuted
modules, with package scope declared in `pyproject.toml`. There is no percentage
threshold: the reports identify
missing accepted behavior and rejection paths. Python coverage does not measure
JavaScript coverage or the semantic correctness of modeled knowledge.
