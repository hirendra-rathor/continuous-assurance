# Synchronous Python process

## execution-context

### runtime-kind

process

### execution-unit

`python -m job_runner` runs one command synchronously. Submit and show finish
without running the selected operation; run executes it before returning.

### execution-environment

The package runs in the invoked Python process and reads or replaces the selected
local JSON file. The source declares no deployed host topology or scheduler.

### qualifications

- Separate invocations may use the same file, but safe concurrent writers are not established. A process stopping after the running save can leave that state.

### evidence

- [CLI](corpus:job-runner:cli)
- [running save](corpus:job-runner:service)
- [replacement](corpus:job-runner:store)
