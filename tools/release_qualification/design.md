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
cadence. The [manual verification workflow](../../.github/workflows/verify-python-release.yml)
uses the same case runner as local qualification. The
[publication check](../../distribution/python-release.md#check-the-result)
reuses the isolated download, installation and CLI checks for one Linux wheel.
It does not produce a qualification report.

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
that target's first assigned Python minor. For macOS 11 and later, wheel tags
identify a major release series. A macOS compatibility case MUST run on that
major release and record the full OS version. A later major release cannot
establish minimum coverage. Linux compatibility cases MUST match the libc
family, major and minor version and record the full observed version. Native cases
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

`reporting.py` derives one report from a plan, its execution manifest, and retained
job artifacts. The existing completion evaluator remains the owner of case and
journey acceptance. GitHub manifests require the actual planning and qualification
job conclusions; local manifests use a fresh `local-` UUID and attempt 1 without
fabricating Actions conclusions. Both origins bind receipts to the selected driver
revision, plan and execution identity.

The report rejects an invalid manifest or mismatched plan before reading evidence.
After those prerequisites pass, it accumulates independent evidence diagnostics.
The completion module validates receipt meaning separately from Actions
conclusions, so invalid conclusions cannot suppress retained-file checks. Rejected
receipts remain linked to identifiable jobs as invalid evidence; receipts that
cannot be assigned to a job receive separate links without guessing their identity.
`report_evidence.py` captures regular files outside disposable `workspace`
directories, checks receipt/result/plan agreement, validates command references and
retained logs, and compares wheel and installer bytes with their observed hashes.
Commands cited by passed checks must succeed without timeout or forced termination.
Passed journeys must locate their retained evidence. Conflicting observed hashes for the
same index and filename invalidate the report. The installed interpreter resolves
package and search paths while its symlinks exist. The reporter checks those
recorded locations against the recorded environment and base interpreter paths
without consulting its own filesystem. Symlinks and unsafe relative
references invalidate evidence rather than escaping the artifact tree.
Acquired-artifact observations must satisfy the existing artifact schema before
entering the report's inventory. Malformed observations remain in the raw evidence
and contribute diagnostics to an invalid bundle instead of preventing publication.

`report_rendering.py` writes JSON and Markdown from that same captured result, with
relative evidence links and a SHA-256 inventory of every bundled file except the
inventory itself. It publishes the fresh output directory only after every file
and checksum is written; a failed write cannot expose a partial success report.
The bundle includes the plan, manifest, raw
retained records, wheels, logs, available dependency observations and the operator
procedure. These hashes detect later corruption and disagreement; they do not
authenticate forged records. Inputs must remain fixed during capture.

The Markdown report summarizes observations and links to their complete retained
records. It abbreviates long process argument arrays while preserving full argv
in `commands.json`. A separate concise `summary.md` serves the Actions overview
without copying probe scripts into that surface. The [reporting flow](reporting.mmd)
shows prerequisite rejection, independent evidence diagnostics and publication.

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

`install.py` coordinates one case; `sandbox.py` owns disposable paths, child
processes, and their deadlines; `acquisition.py` owns index selection and wheel
identity. The [installation flow](installation.mmd) shows their boundaries.
The driver runs in the development environment, but each candidate MUST install
in a fresh virtual environment with its working directory outside the checkout.
Child processes receive isolated home, cache, temporary, and assistant profile
paths. Ambient pip/Python configuration and user packages MUST NOT influence the
candidate environment. OS launch settings and network proxy/TLS trust settings
remain available because they describe the host's execution facilities.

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

The `smoke` operation uses the same acquisition and installation path as `install`.
After installation identity succeeds and before cleanup, `package_smoke.py`
coordinates independent checks. `installed_probe.py` observes the candidate through
its isolated interpreter, importing no driver modules. `binary_smoke.py` evaluates
the selected native OPA through the sandbox's existing bounded command runner.
This keeps acquisition, process lifetime and evidence ownership in the shared harness.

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

`skills_smoke.py` and the journey driver run installed `ca setup --format json`
in fresh explicit profiles so their observations use the structured result
without depending on the default human-facing messages. Codex is
required for every planned case. To establish Claude-format readiness, a plan
must include a native Linux x64 or Windows x64 case that passes Claude's checks
in a second disposable profile.

The driver compares every installed skill file with a candidate-owned inventory
from `installed_probe.py`. All four public skills MUST carry the candidate release
and an interpreter in the same environment. When the candidate uses unprefixed
names, the driver also checks that the four former `ca-` paths are absent from
the active plugin. The driver independently reads its `.mcp.json` and requires the
selected interpreter, isolated module invocation and candidate release.
`ca modeler doctor --assistant HOST --format json` MUST pass every readiness check required by the selected release in the
same temporary profile. A doctor failure does not suppress a usable registration's
MCP check. Failed setup blocks content and registration checks; invalid registration
blocks launching that server. Independent host and package checks still run.

`mcp_smoke.py` supplies the driver's SDK client while the saved registration starts
the candidate interpreter. The shared sandbox owns the process, environment,
stdout/stderr logs, deadline and emergency cleanup. Initialization MUST identify
`corpus-mcp` at the candidate version. Tool listing MUST expose the seven supported
tools with valid input/output schemas. The fixture supplies an unborn Git worktree and its model registration in a private disposable home. Assistant and exported-plugin checks add the installed Git directory to the candidate's `PATH`. Doctor must pass its Git check for the public runtime. The driver also accepts retained reports from earlier wheels that predate that check.
The registered workspace must open without a roots or elicitation request. For
0.10.0rc1 and 0.10.0rc2 the driver places the model in the source's `.assurance/model`
directory and requires the server to request the one advertised client root.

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

`journey_observations.py` supplies report predicates shared by execution and retained
evidence validation. Coverage MUST recheck setup and activation reports, bind saved
registrations and Doctor reports to the verified runtime and profile, and compare
preservation results with the seeded profiles and earlier export inventories.
These comparisons remain usable after successful workspace cleanup; they detect
missing or contradictory evidence without authenticating deliberately forged records.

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

`journeys.py` owns ordered execution and evidence publication; `journey_steps.py`
owns documented commands and their observations, and `preservation.py` owns profile
snapshots. Existing package, OPA, assistant and MCP checks remain shared. Within a
route, a failed stage blocks dependent stages; independent routes continue.
Interruption stops the attempt and records failure. The driver writes observations
before rejecting them where available, retains command logs, and removes only
successful workspaces unless retention is requested. Fresh retries have distinct
identities. The coverage evaluator fails fast on invalid evidence, requires every
declared route and stage exactly once, and never converts pending requirements
into success. Its scope remains journeys with `release_qualified: false`.

The [journey collaboration diagram](journeys.mmd) shows these responsibilities
and the state retained across an upgrade.

## Hosted execution adapter

`hosted.py` places each shared plan case on a configured runner or records an
explicit blocker. It MUST retain the plan unchanged. Native Linux x64 and ARM64
use Ubuntu 24.04. Each macOS architecture runs separate native and minimum
cases on its pinned runner. The adapter MUST block the minimum case if the
runner label does not identify the wheel's required major release and architecture.
Linux minimum-libc cases use digest-pinned PyPA manylinux2014 or musllinux 1.2
images on matching architectures. A missing runner or image cannot remove a
requirement. Windows x64 uses `windows-2025` for the published `win_amd64` wheel.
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

Component tests use real schemas and platform declarations to check planning,
evidence consistency, and wheel identity. Integration tests use real virtual
environments, pip, and local HTTP indexes with tiny substitute wheels. Their
negative cases cover unavailable artifacts and dependencies, conflicting ambient
configuration, incorrect identity, unsupported hosts, command failure, timeout,
interruption, and cleanup failure. Smoke fixtures exercise real scripts, resource
lookup and the production OPA selector, using small application substitutes and
explicitly identified evaluator substitutes for fault cases. One test copies and
executes the prepared, checksum-pinned native OPA inside the fixture wheel. These
fixtures establish checker behavior, not readiness of an unpublished candidate.
Component cases cover skill-content differences, runtime bindings, saved host
registrations and schema completeness. Controlled stdio servers inject handshake,
tool, timeout, crash, stdout and EOF faults across real pipes. The existing shared
packaging journey reuses its wheel build, installs it and cached dependencies in a
fresh virtual environment offline, and exercises both host formats with the real
setup, doctor and MCP server. Ordinary CI runs these offline tests.
Qualification of actual published artifacts requires executing the planned cases
on matching hosts after a candidate becomes available.
