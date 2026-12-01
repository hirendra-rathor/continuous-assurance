# Job service and storage

## role-and-implementation

### role-kind

internal

### role

The service validates admission and owns execution transitions. The store module
checks serialized records and replaces the selected JSON file. The CLI owns
argument parsing and external result formatting.

### implementation-mapping

`service.submit`, `service.show`, and `service.run` call `store.load` and
`store.save`. Operation functions perform uppercase conversion or integer summing;
JobError carries the stable code and message used at the command boundary.

### qualifications

- These module responsibilities follow the inspected calls. They do not imply separate processes or exclusive access to the file from other programs.

### evidence

- [Service calls](corpus:job-runner:service)
- [store implementation](corpus:job-runner:store)

## relationships

| Key | Source | Predicate | Target | Context | Conditions | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| offers-local-capability | [Service](corpus:/subsystem-design/components/job-service.md#role-and-implementation) | subsystem-design:offers-capability | [Work](corpus:/subsystem-design/local-capabilities/operations.md#capability-description) | The service performs admission and execution while storage supplies persistence.. Single-writer use. | None. | [Service](corpus:job-runner:service) |
