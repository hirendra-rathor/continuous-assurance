<!--
One execution unit or repeatable unit family with a common placement meaning. Different logical participants may share it.
-->
# {{subject_title}}

<!--
The execution unit and its observed placement identify where work runs without claiming full lifecycle, isolation, or recovery behavior.

Required: true
-->
## execution-context

<!--
Identify the process, thread or independently scheduled task that runs the work, including a unit supplied by a caller.

Type: string
Required: true
Values: architecture:runtime-kind
Minimum: 1
-->
### runtime-kind

{{choose a value}}

<!--
Identify the execution unit or family and the participant work it runs.

Type: string
Required: true
Minimum: 1
-->
### execution-unit

{{execution_unit_account}}

<!--
Explain who supplies the execution environment. Identify an enclosing execution unit, container, or host when the source or deployment configuration establishes where the work runs.

Type: string
Required: true
Minimum: 1
-->
### execution-environment

{{execution_environment_account}}
