# Test command admission and execution

## verification-approach

### test-kind

integration

### test-description

The tests invoke the Python CLI in subprocesses against temporary JSON files and exercise the real command and persistence code.

### intended-focus

The scenarios target job admission, uppercase and integer execution, inspection, duplicate submissions, rejected inputs and execution states, and invalid or unavailable stores through the command-line interface.

### evidence

- [Command test scenarios](corpus:job-runner:checks)

## relationships

| Key | Source | Predicate | Target | Context | Conditions | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| targets-constraints | [Testing](corpus:/verification/tests/command-tests.md#verification-approach) | verification:targets-for-testing | [Constraints](corpus:/domain/domain-rules/admission-execution.md#rule-definition) | Admission and execution scenarios invoke the commands with duplicate jobs, invalid inputs, and disallowed execution states, identifying those constraints as intended targets. | None. | [Command test scenarios](corpus:job-runner:checks) |
| targets-preservation | [Testing](corpus:/verification/tests/command-tests.md#verification-approach) | verification:targets-for-testing | [Preserve the job and its outcome](corpus:/domain/intentions/preserve-outcome.md#intended-outcome) | The preservation scenario uses a duplicate submission and later commands on the same job and store. | None. | [Preservation scenario](corpus:job-runner:checks) |
| targets-job-management | [Testing](corpus:/verification/tests/command-tests.md#verification-approach) | verification:targets-for-testing | [Manage a job](corpus:/domain/required-capabilities/manage-job.md#capability-description) | The submit, execute, and inspect scenario follows a caller's job from admission through a later request for its outcome. | None. | [Command test scenarios](corpus:job-runner:checks) |
| targets-command-interface | [Testing](corpus:/verification/tests/command-tests.md#verification-approach) | verification:targets-for-testing | [Command boundary](corpus:/subsystem-interfaces/interfaces/cli.md#interface-definition) | The test module names the public CLI as its scope and invokes it with store and command arguments in a subprocess. | None. | [CLI test driver](corpus:job-runner:checks) [Command boundary](corpus:job-runner:cli) |
| targets-command-result | [Testing](corpus:/verification/tests/command-tests.md#verification-approach) | verification:targets-for-testing | [Command and result](corpus:/subsystem-interfaces/exchanges/command-result.md#exchange-behavior) | The diagnostic scenarios issue commands and the driver collects the process status and decoded JSON response. | None. | [CLI test driver and scenarios](corpus:job-runner:checks) [Command response](corpus:job-runner:cli) |
| targets-operations | [Testing](corpus:/verification/tests/command-tests.md#verification-approach) | verification:targets-for-testing | [Admit, inspect, and execute](corpus:/subsystem-design/local-capabilities/operations.md#capability-description) | The scenarios invoke submit, run, and show for uppercase and integer operations through the CLI. | None. | [Command scenarios](corpus:job-runner:checks) [Service operations](corpus:job-runner:service) |
| targets-storage | [Testing](corpus:/verification/tests/command-tests.md#verification-approach) | verification:targets-for-testing | [Job service and storage](corpus:/subsystem-design/components/job-service.md#role-and-implementation) | The invalid-store and I/O diagnostic scenarios deliberately exercise the component's storage responsibility using malformed files and unavailable paths. | None. | [Store scenarios](corpus:job-runner:checks) [Store implementation](corpus:job-runner:store) |
