# Release qualification

This repository tool plans and qualifies installation, package startup and bundled
OPA execution, assistant integration, and installation/upgrade journeys for published Continuous Assurance wheels. The driver and its dependencies stay separate from the candidate.
Live qualification is explicitly invoked; offline regression tests run in ordinary CI.

- [Design and acceptance](design.md)
- [Planning and operating a run](operations.md)
- [Installation flow and evidence boundaries](installation.mmd)
- [Journey collaboration and upgrade state](journeys.mmd)
- [Hosted execution and report delivery](hosted.mmd)
- [Report derivation and archival evidence](reporting.mmd)
- [Request, plan, and result contracts](../../contracts/release-qualification/README.md)
- [Example request](example-request.yaml)

`plan.py` owns matrix and coverage decisions. `contracts.py` handles serialized
inputs and stable diagnostics. `install.py` coordinates a case, `sandbox.py` owns
disposable environments and bounded processes, and `acquisition.py` selects and
verifies candidate bytes. `package_smoke.py` aggregates package checks,
`installed_probe.py` observes candidate-owned files through its isolated interpreter,
and `binary_smoke.py` checks the selected OPA. `__main__.py` is the command adapter.

`journeys.py` coordinates reference-host routes; `journey_steps.py` executes their
commands, `preservation.py` compares profile state, and `journey_contracts.py`
plans routes and evaluates retained evidence. `journey_observations.py` shares
report checks between execution and retained-evidence validation.

`hosted.py` binds placements to an execution identity, and `completion.py` evaluates
its coverage. `reporting.py` combines that decision with retained-file checks from
`report_evidence.py`. `report_rendering.py` publishes the portable bundle;
`report_cli.py` exposes local attempts and the report command shared with Actions.
