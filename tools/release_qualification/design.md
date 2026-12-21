# Published release installation, smoke and journey qualification

## Scope and acceptance

The driver qualifies a selected wheel's installation and runtime smoke
behavior from PyPI or TestPyPI. It MUST identify the candidate, required environments,
acquired bytes, and observed result. Runtime smoke includes assistant setup and an
MCP lifecycle; optional reference-host journeys cover documented installation and
upgrade behavior. Package publication and real assistant-host sessions remain
separate capabilities. No individual scope may claim complete release qualification.
The aggregate report may qualify the plan's selected distribution scope only
after all required smoke cases and journeys pass with valid retained evidence.

Live qualification MUST require an explicit command. It remains outside pytest
discovery and automatic CI runs. Offline tests of this
tool belong to the ordinary suite inventory; existing packaging checks keep their
cadence. The [manual release workflow](../../.github/workflows/release-qualification.yml)
uses the same case runner as local qualification.

## Candidate and required environments

The operator supplies one package version and one candidate index. A version range,
local version, repository URL, or automatic latest selection is invalid. The optional
upgrade baseline identifies an older version and its own index; retaining it does
not execute or qualify an upgrade. Source distributions are outside this contract.
A missing wheel MUST fail without falling back to a source build.

Python coverage lists contiguous CPython minors beginning at 3.11. Native cases
assign versions cyclically across the selected Linux and macOS targets. Selecting
Windows adds a native x64 case on 3.11 and preserves those assignments. A
Windows-only request exercises every selected minor on Windows. The
operator reviews the selected upper Python bound for each release. The package's
Requires-Python metadata still determines whether it can install in each case.

The OPA release manifest owns the current wheel platform claims. The planner adds
one case for each selected target's advertised macOS, glibc, or musl minimum, using
that target's first assigned Python minor. A compatibility case MUST observe that
minimum major/minor environment; a newer host cannot establish the minimum claim.
Patch releases within that OS/libc minor are accepted and recorded. Native cases
record the actual host without claiming minimum compatibility. Unrecognized wheel
tag families fail planning until their compatibility check is defined.

Omitted targets select Windows x64 and the four Linux/macOS targets. Explicit
subsets retain exclusions and qualify only that selected scope.
A requested target without wheel support stays in the plan and cannot
install successfully.

Publisher filenames and SHA-256 values, when supplied, are the complete allowed
artifact set for the candidate. Every filename must identify that package/version.
An acquired wheel MUST match one entry. Without this input, the driver records an
observed hash without claiming comparison with publishing evidence. The
hosted execution adapter expects the reviewed build’s filenames and digests
for every hosted qualification dispatch.

## Plan and evidence identity

The planner hashes canonical JSON of the complete plan except its `plan_id` to
identify the request, cases, exclusions, and captured packaging declarations.
Consumers validate shape and regenerate the plan against the current driver and
OPA manifest; drift requires a new plan. This digest detects disagreement, not
maliciously forged evidence. It is not a compatibility version or release number.

The coverage evaluator consumes results with matching plan and complete case
identity. Duplicate, foreign, or changed case results are errors. Missing results
mean incomplete coverage; a running or failed attempt cannot satisfy its case.
The installation coverage evaluator accepts only installation-scope results.
Only installed results for every required case establish complete installation
coverage; runtime-smoke results require separate interpretation. Exclusions and
installation scope still apply. A deliberate rerun gets
a new run identity; the operator selects one result per case rather than silently
letting a later file replace an earlier result.

Input validation is fail-fast: invalid shape stops semantic checks, and invalid
semantics stop acquisition. Each rejection has a `release-qualification.*` code.
Schemas define exchange shape; focused tests cover semantic and failure rules.

## Qualification reports

Follow the [reporting flow](reporting.mmd) for local runs and GitHub Actions.

1. **Bind the execution.** Check the manifest and plan before reading
   evidence. Bind receipts to driver revision, plan and execution. Require
   actual planning and qualification conclusions on GitHub. Use a fresh
   `local-` UUID and attempt 1 locally, without Actions conclusions.
2. **Collect independent faults.** Use the same case and journey acceptance
   rules for both origins. Check receipts and retained files even after
   invalid job conclusions. Link rejected evidence to identifiable jobs
   and list unassigned receipts separately.
3. **Confine evidence.** Keep inputs fixed. Capture regular files outside
   disposable `workspace` directories. Reject symlinks and unsafe references.
   Resolve installed package and search paths before cleanup. Compare recorded
   paths with the recorded environment and base interpreter, independently
   of the reporting host.
4. **Verify observations.** Check receipt, result and plan agreement, logs,
   command references, journey evidence and wheel and installer hashes.
   Commands cited as passing must succeed without timeout or forced termination.
   Conflicting hashes for one index and filename invalidate the report.
   Include only schema-valid artifact observations in the inventory. Preserve
   malformed observations as raw evidence with diagnostics in an invalid bundle.
5. **Publish together.** Derive JSON and Markdown from one capture. Include
   the plan, manifest, raw records, wheels, logs, available dependency
   observations and operator procedure. Write a SHA-256 inventory covering
   every other file before publishing a fresh directory. Hashes detect
   corruption and disagreement without authenticating evidence.
6. **Keep summaries readable.** Link relatively to complete records. Keep full
   arguments in `commands.json` and abbreviate long arrays in Markdown.
   Omit probe scripts from the Actions overview in `summary.md`.

A report is `complete` only when every selected case and required journey is
complete, no placement is blocked, Actions conclusions succeed where applicable,
and evidence is valid. Missing jobs or pending public routes remain `incomplete`;
execution failures remain `failed`; invalid evidence yields `invalid` even if
recorded checks claim success. The report retains exclusions, first-release
upgrade applicability, observed-versus-publisher-verified hashes, and limitations
on Python stripes and assistant-host behavior. Exit codes are 0 for qualified
selected scope, 1 for valid failed/incomplete execution, and 2 for invalid input
or evidence. Report success neither authorizes publication nor qualifies excluded
environments.

## Isolated installation and evidence

Follow the [installation flow](installation.mmd). Keep the driver in its
development environment. Each candidate MUST install in a fresh virtual
environment with its working directory outside the checkout.
Isolate home, cache, temporary files and assistant profiles. Ambient pip and
Python configuration and user packages MUST NOT influence installation.
Preserve host launch settings and network proxy and TLS trust settings.

Acquisition MUST download exactly one wheel from the selected index with
`--no-deps` and no source fallback. Filename, metadata, Python compatibility,
platform claims, and any supplied publisher hash are checked before installation.
Installing the verified local wheel with dependencies from PyPI keeps TestPyPI
and PyPI from competing to select the candidate. The local wheel URI carries
its verified SHA-256 so pip also rejects bytes changed after identification.
The post-installation probe
checks the version and package locations inside the new environment; it does
not exercise application commands or claim runtime compatibility.

Every child command MUST have a deadline, captured stdout/stderr, and a durable
command record. A failure stops dependent stages and retains the workspace for
diagnosis. Successful runs remove their workspace unless retention was requested;
plan, result, wheel, logs, and available pip installation evidence remain outside
that disposable directory. A retry creates a new directory and environment.
The coverage evaluator checks observed host and candidate-index identity as well
as the plan and artifact fields, and carries the plan's exclusions into its result.

## Package and bundled OPA checks

Reuse `install` acquisition and installation for `smoke`. After verifying
identity and before cleanup, probe through the isolated candidate interpreter
without importing driver modules. Run native OPA under the same command limits.

The package checks MUST establish agreement among distribution metadata, the
runtime release, `ca --version`, and the selected candidate. The five shipped
namespaces must import from files recorded by that wheel. The published
0.10.0rc1 and 0.10.0rc2 wheels carry the Workbench namespace and assets. The
driver matches these releases by PEP 440 version and requires Design Explorer
for other candidates. For these two releases and 0.11.0, the driver checks the
original `ca-` skill names in the historical wheel inventories. Native-plugin journeys require a baseline with the wheel-supplied marketplace.
`pip check` must succeed. Windows additionally
loads `win32api` and records the `pywin32` version. Installed `ca`, `agent-tools`, and `corpus-mcp`
commands must report help; `ca version` must load the modeler and Semantic Area
declarations. Resource lookup must resolve to the wheel's resource package, with
readable, recorded schema, modeler, workflow, skill and Design Explorer files. These are
representative packaged resources, not a complete content-validation pass.

Package and OPA smoke checks receive only the candidate scripts directory on `PATH`, with
`OPA` and every `OPA_*` variable removed. The probe calls the installed production
OPA selector without an override. It MUST return a recorded file inside the
wheel's binary directory. Before executing it, the driver compares its SHA-256
with the native target entry in the candidate's bundled manifest. The candidate
manifest also supplies the expected OPA version; the checkout's release does not.
The executable must report that version and Rego v1, then evaluate a local Rego v1
rule that reads input 41 and returns the single integer 42. Missing or malformed
results, an undefined result, a wrong value, process failure or timeout fail the check.

Checks aggregate independent failures. Unusable installation blocks all smoke
checks; invalid OPA selection or hash blocks version and evaluation, and a failed
OPA version check blocks evaluation. Each check retains its identifier, expectation,
observation when available, outcome, and command indexes into `commands.json`.
Comparisons retain actual and expected values even when they disagree. Resource
file checks and `ca version` run independently within their shared check, retaining
both diagnostics when both fail; a missing skill or Design Explorer asset does not
prevent the CLI from loading its declarations.
The command record carries arguments, exit/timeout information, and log paths.
The driver writes `smoke-checks.json` and the case result after each check. Fatal
installation failures still retain all required checks as blocked in `result.json`.
An interruption retains completed observations and prevents a passing result.

Runtime results have `scope: runtime-smoke` and `release_qualified: false`.
Only a complete set of passed checks permits `outcome: passed` and success cleanup.
Failures or blocked checks retain the workspace. The schema rejects missing or
duplicate checks and a passed result containing any non-passing check. The existing
installation operation and coverage meaning remain unchanged.

## Assistant setup and MCP lifecycle

1. **Isolate setup.** Use installed `ca setup --format json` in fresh,
   explicit profiles for smoke checks and journeys. Evaluate structured
   results independently of human-facing messages.
2. **Cover both hosts.** Require Codex for every case. Claude-format readiness
   requires passing checks in a second disposable profile on native Linux x64
   or Windows x64.

Compare every installed skill file against the candidate-owned inventory.
All four skills MUST carry the candidate release and an interpreter in that
environment. With unprefixed names, reject any of the four former `ca-` paths
in the active plugin. Independently verify the interpreter, isolated invocation
and release in `.mcp.json`. Run `ca modeler doctor --assistant HOST --format json`
in that profile. It MUST pass the selected release's readiness checks.
Failed setup blocks content and registration checks. Invalid registration
blocks launch. Continue independent checks, including MCP for a usable
registration even after doctor failure.

Launch the saved registration under sandbox limits, logging both streams
and retaining emergency cleanup. Through the SDK, initialization MUST identify
`corpus-mcp` at the candidate version. Tool listing MUST expose all seven tools
with valid input and output schemas.

1. **Current registration.** Use an unborn Git worktree and a registered
   model in a private disposable home. Open without roots or elicitation.
   Include installed Git on `PATH` for assistant and export checks. Require
   the public runtime's doctor Git check, accepting retained reports from
   before that check.
2. **Historical registration.** For 0.10.0rc1 and 0.10.0rc2, use the source's
   `.assurance/model` directory and require a request for the one advertised
   client root.

The fixture has static, valid selection metadata but deliberately omits perspective
content. Its modeler revision and domain version come from the candidate's recorded
resources. `open_workspace` MUST return a workspace handle and unavailable-content
status with the missing-perspective diagnostic and no snapshot; `corpus_status`
MUST retain that status. A tool error is a failure, not an acceptable unavailable
model. The client closes the workspace and then stdin. Only natural process exit
with code zero passes; timeout, forced cleanup, crash, and non-protocol stdout fail.
The fixture's file inventory MUST remain unchanged. This exchange performs no
model construction, preparation or producer-validation command.

The result uses `scope: runtime-smoke`. Its ordered checks include five entries
per selected host after the ten package/binary checks. The result schema requires
Codex everywhere and additionally Claude on native Linux and Windows x64, so an omitted host
or check cannot pass. Failed comparisons retain observed values, and raw command
logs remain available after successful workspace cleanup.

## Installation and upgrade journeys

Journey selection adds broader user behavior only to the native Linux x64
Python 3.11 reference case. It MUST NOT widen the striped smoke matrix. The
immutable plan declares five independent routes: manual installation, shell
installation with default and custom destinations, manual upgrade and automatic
upgrade. An explicitly selected sixth route checks the unpinned latest-stable
installer. Pre-release candidates cannot make that claim.

Each route MUST own a fresh sandbox. Repeat operations and upgrades reuse its
runtime and profiles, while acquisition uses a separate environment so the shell
installer creates its own runtime. The driver records both requested wheels and
compares installed payload bytes with the selected wheel. It MUST probe the actual
runtime's Python, OS and architecture separately from the acquisition environment.
Automatic upgrade MUST
start from an index-by-name installation: production `ca upgrade` rejects local
wheel origins. Index installation results must have no direct-URL origin; manual
wheel installations must retain the downloaded artifact's hash. The activated
shell must select that runtime's Python, `ca`, and candidate version. The activation
check starts without that runtime on `PATH` or in `VIRTUAL_ENV`, so inherited
configuration cannot conceal an ineffective activation script.

Coverage MUST recheck setup and activation, bind registrations and doctor
reports to the verified runtime and profile, and compare preservation with
seeded profiles and earlier export inventories. Use the same checks during
execution and after cleanup. They detect missing or contradictory evidence
without authenticating records.

The installer routes use the public shell installer to install wheels from
production PyPI. The automatic-upgrade route uses the same installer for the
predecessor, then runs its installed CLI to upgrade to the candidate. TestPyPI
therefore supports manual wheel routes with dependencies resolved from PyPI;
public routes remain pending. A selected but unavailable predecessor fails the
route. Only an explicit first-release selection makes upgrades not applicable.
No local fixture or TestPyPI manual success can establish public route readiness.

The driver seeds both assistant profiles with unrelated settings, an unrelated
MCP server and a personal skill. After initial setup it adds user-owned timeout
options to that unrelated server. These values MUST survive
repeat setup and upgrade. Manual update explicitly runs `ca setup --refresh`;
automatic update relies on `ca upgrade` to refresh registered profiles. Subsequent
smoke checks MUST observe existing profiles without running setup. They compare
all bundled skill files and runtime bindings, run doctor, launch the saved MCP
registration, and require natural shutdown before the next mutation. The observer
may not repair the state whose correctness it is measuring.

Portable exports belong to their export directory and do not auto-refresh. The
driver MUST verify an older export remains unchanged through update and create
each later export in a new directory, as required by the export command. Doctor
must accept the new export against the selected runtime. The complete inventory
of every export remains in evidence for preservation comparisons.

1. **Isolate failures.** Reuse package, OPA, assistant and MCP checks across
   [journeys](journeys.mmd). Block dependent stages only. Continue independent
   routes unless interrupted, then stop the attempt and record failure.
2. **Preserve evidence.** Save available observations before rejection and
   retain logs. Remove only successful workspaces unless retention was requested.
   Use distinct identities on retry.
3. **Check coverage.** Reject invalid evidence immediately. Require each
   declared route and stage exactly once. Keep pending requirements open.
   Journey results retain `release_qualified: false`.

## Hosted execution adapter

`hosted.py` places each shared plan case on a configured runner or records an
explicit blocker. It MUST retain the plan unchanged. Native Linux x64 and ARM64
use Ubuntu 24.04; native macOS Intel and ARM64 use macOS 15. Linux minimum-libc
cases use digest-pinned PyPA manylinux2014 or musllinux 1.2 images on matching
architectures. A missing runner or image cannot remove a requirement. The current
configuration cannot establish macOS 13 compatibility, so those cases remain
blocked. Windows x64 uses `windows-2025` for the published `win_amd64` wheel.
Reference journeys run independently on native Linux x64/Python 3.11.

A manual Windows-only rehearsal uses the same placement, candidate verification
and installed smoke checks. It retains a case result and command evidence. A complete report requires the full selected plan and its retained evidence.

The execution manifest binds the complete plan, placements and blockers to one
driver commit, GitHub run ID and attempt number. Its digest detects disagreement;
it does not authenticate hostile evidence. Consumers MUST regenerate placements
and compare the full manifest. `hosted_cli.py` invokes the shared smoke or journey
operation and wraps its unmodified result in a job receipt. Startup errors retain
a diagnostic when possible; a process killed before publication leaves a missing
receipt. Neither condition establishes success.

A journey job with all runnable routes passed and only declared public routes
pending exits successfully as an execution. Its receipt remains incomplete, so
the completion evaluator reports incomplete coverage without misclassifying an
unavailable public route as a failed command. Failed, blocked or running routes
and startup diagnostics still fail the job.

`completion.py` requires successful planning and qualification job conclusions,
one receipt for every runnable job, and no blocked plan cases. It rechecks smoke
shape, host and artifact identity, and delegates journey interpretation to the
shared journey evaluator. Missing, running or pending evidence remains incomplete;
failed evidence or unsuccessful Actions jobs fail the attempt. Invalid manifests,
foreign receipts and duplicates fail fast before dependent aggregation. Independent
job failures, missing receipts and unavailable cases are retained together.

Completion describes execution of the selected scope and always reports
`release_qualified: false`. The report layer combines this decision with file
validation to qualify the selected distribution scope; publication authorization
remains with the operator. A fresh dispatch or complete rerun MUST create a new manifest and fresh
candidate environments. Partial reruns cannot reuse the earlier attempt's plan
or receipts. The [hosted execution diagram](hosted.mmd) shows the job and evidence
boundaries. The workflow MUST run only through manual dispatch, keep independent
cases running after a sibling fails, bound job duration and parallelism, and
attempt evidence upload and report generation after failures. If prerequisites
prevent a report, the finish job retains available planning inputs and job
conclusions with an explicit failure summary.

## Verification boundaries

1. **Offline checks.** Use real schemas and platform declarations for
   planning, evidence, identity, skill files, bindings and registrations.
   Exercise failures and cleanup with real environments, pip, local HTTP
   indexes and substitute wheels. Include conflicting ambient configuration,
   unavailable packages, unsupported hosts, timeout and interruption.
2. **Runtime checks.** Use real scripts, resources and the production OPA
   selector. Identify substitutes used for faults. Exercise the checksum-pinned
   native OPA in a fixture wheel. Inject handshake, tool, timeout, crash,
   stdout and EOF faults through real stdio pipes.
3. **Installed behavior.** In ordinary CI, reuse the shared wheel build with
   cached dependencies offline. Run real setup, doctor and MCP for both host
   formats in a fresh environment. Only planned runs against published
   candidates on matching hosts establish readiness.
