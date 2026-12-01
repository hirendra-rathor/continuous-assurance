# Admit, inspect, and execute a job

## capability-description

### capability

Submit admits work to the store, show retrieves a job, and run executes a queued job synchronously and retains its outcome. Available operations uppercase text or sum integers.

### implementation-mapping

The CLI dispatches to the service, which uses persistence and selects an operation from its registry.

### evidence

- [Service](corpus:job-runner:service)
- [sum implementation](corpus:job-runner:sum)
- [Dispatch](corpus:job-runner:cli)

## relationships

| Key | Source | Predicate | Target | Context | Conditions | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| changes-job | [Work](corpus:/subsystem-design/local-capabilities/operations.md#capability-description) | subsystem-design:uses-state | [Job](corpus:/state-management/state-elements/job.md#state-definition) | Admission creates a queued record and execution changes its status and outcome.. The selected store scopes identity; run requires queued. | None. | [Transition implementation](corpus:job-runner:service-transition) |
