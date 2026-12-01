<!--
Describe the decision identified by this title.
-->
# Queue capacity choice

<!--
One choice that can be justified and replaced independently.

Required: true
-->
## Choice

<!--
The architectural choice made for the modeled system.

Type: string
Required: true
Minimum: 1
-->
### Choice

Use a bounded queue and report overload to callers.

<!--
Adoption status of the choice.

Type: string
Required: true
Values: architecture:decision-disposition
Minimum: 1
-->
### Disposition

adopted

<!--
Explain why the choice addresses its drivers and record operational considerations.

Type: object
Required: true
Content: records
Column.operational-consideration.Type: string
Column.explanation.Type: string
-->
### Rationale

The capacity limit makes overload observable before the process exhausts memory.
This is an intended choice supported only by the fictional example evidence.

| Operational consideration | Explanation |
| --- | --- |
| Overload | Callers receive a visible rejection when capacity is exhausted. |

<!--
Record directed Relationship Claims using the shared convention.
-->
## Relationships

| Key | Source | Predicate | Target | Conditions | Evidence |
| --- | --- | --- | --- | --- | --- |
| governs-admission | [Capacity choice](#choice) | architecture:governs | [Admission](corpus:/architecture/subsystem/queue.md#responsibility-allocation) | None. | [Fictional design assumption](corpus:demo:evidence/design) |
