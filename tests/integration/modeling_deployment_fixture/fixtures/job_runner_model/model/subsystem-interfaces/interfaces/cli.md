# Job Runner command boundary

## interface-definition

### interface-kind

command line

### process-locality

- cross-process

### purpose-and-boundary

A caller supplies `--store` and submit, run, or show arguments to the Python CLI.
The CLI returns one JSON job or error object and a process exit status.

### providers-and-consumers

The caller consumes the command interface; the CLI provides parsing, dispatch,
and formatting. These roles describe the inspected local process boundary.

### qualifications

- The interface is a local command invocation, with no network endpoint or authentication protocol. Architectural role bindings remain a reconciliation task.

### evidence

- [CLI](corpus:job-runner:cli)
- [command assertions](corpus:job-runner:checks)
