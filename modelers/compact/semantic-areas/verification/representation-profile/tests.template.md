<!--
One test or coherent family with the same kind and intended focus. Split families whose intended targets or test boundaries differ materially.
-->
# {{subject_title}}

<!--
The test kind and intended focus identify available tests. Evidence locates their source; relationships identify supported intended targets.

Required: true
-->
## verification-approach

<!--
Choose the kind from the boundary the scenario intends to exercise.

Type: string
Required: true
Values: verification:test-kind
Minimum: 1
-->
### test-kind

{{choose a value}}

<!--
Describe how the test exercises production behavior. Identify the entry, real or substituted collaborators, and any condition needed to understand the arrangement.

Type: string
Required: true
Minimum: 1
-->
### test-description

{{test_description}}

<!--
Summarize what the tests intend to test from their declarations, scenarios, setup, and invocations. Include conditions needed to identify the targets. Do not analyze assertions, enumerate expected outcomes, or assess depth or completeness. Retain every supported targets-for-testing relationship to an eligible subject.

Type: string
Required: true
Minimum: 1
-->
### intended-focus

{{intended_focus_account}}
