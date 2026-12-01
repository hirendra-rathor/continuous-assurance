<!--
Describe the subsystem identified by this title.
-->
# Queue subsystem

<!--
The responsibilities inside and outside one subsystem.

Required: true
-->
## Boundary

<!--
Work included within the subsystem's responsibility boundary.

Type: string
Required: true
Minimum: 1
-->
### Scope

Admit work into the queue and make admitted work available to workers.

<!--
Work outside that boundary; an empty collection states no exclusions.

Type: strings
Required: true
-->
### Excludes

- Executing the work
- Persisting work across process restarts

<!--
Responsibilities and required outcomes assigned to the containing subsystem.

Required: true
-->
## Responsibility Allocation

<!--
Responsibilities assigned to the subsystem and their required outcomes.

Type: records
Required: true
Minimum: 1
Column.responsibility.Type: string
Column.responsibility.Minimum: 1
Column.required-outcome.Type: string
Column.required-outcome.Minimum: 1
Column.selected-or-required-by.Type: reference
Column.selected-or-required-by.Target: architecture:decision:choice
Column.source-support.Type: reference
Column.source-support.Target: source-reference
-->
### Responsibilities

| Responsibility | Required Outcome | Selected or Required By | Source Support |
| --- | --- | --- | --- |
| Admit incoming work. | Accept work when capacity is available. | [Capacity choice](corpus:/architecture/decision/queue-capacity.md#choice) | [Fictional design assumption](corpus:demo:evidence/design) |
| Report overload. | Reject work when capacity is exhausted. | [Capacity choice](corpus:/architecture/decision/queue-capacity.md#choice) | [Fictional design assumption](corpus:demo:evidence/design) |
