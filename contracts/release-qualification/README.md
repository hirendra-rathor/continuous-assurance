# Release qualification exchanges

The repository's `tools.release_qualification` driver consumes an operator request,
derives an installation plan, and records one installation or runtime-smoke result
per planned environment, with a separate reference-host journey attempt. These exchanges let separate runner jobs retain
comparable evidence without importing the
candidate application into the driver.

| Exchange | Schema | Consumer |
| --- | --- | --- |
| Candidate, Python coverage, selected targets, and optional publisher evidence | [Request](schemas/request.schema.yaml) | Qualification planner |
| Immutable request and required native/compatibility cases | [Plan](schemas/plan.schema.yaml) | Installation driver and coverage evaluator |
| Installation and upgrade routes with ordered stage observations | [Journey result](schemas/journey-result.schema.yaml) | Journey coverage evaluator |
| Installation or smoke attempt, artifact identity, and per-check observations | [Result](schemas/result.schema.yaml) | Installation coverage evaluator and release evidence consumers |
| Shared plan, runner placements, unavailable cases, and workflow attempt identity | [Execution manifest](schemas/execution.schema.yaml) | Hosted job adapter and completion evaluator |
| One job's harness result or startup diagnostic bound to its execution | [Receipt](schemas/receipt.schema.yaml) | Hosted completion evaluator |
| Selected-scope outcome, evidence diagnostics, cases, artifact hashes, and exclusions | [Report](schemas/report.schema.yaml) | Local operators and the manual workflow |

Execution manifests distinguish GitHub attempts from local UUID-based attempts.
Local attempts have no Actions job conclusions. The report uses the shared
completion evaluator and checks retained files before declaring the selected
scope qualified; invalid evidence can only withhold that declaration.

See the [qualification design](../../tools/release_qualification/design.md) for
acceptance and identity rules, and the [operator procedure](../../tools/release_qualification/operations.md)
for planning a run. These contracts carry installation and smoke evidence, not corpus data
or permission to publish a release.
