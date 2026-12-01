# Local Job Runner

## system-boundary-and-context

### external-context

Job Runner accepts a named text operation, retains a job, executes it on request,
and exposes its result through a local command.

### system-boundary

The Python package, synchronous command process, and selected JSON store form the
examined system. The calling process and filesystem are external participants.

### qualifications

- There is no observed queue service, worker fleet, network deployment, or durability contract.

### evidence

- [CLI](corpus:job-runner:cli)
- [service](corpus:job-runner:service)
- [storage](corpus:job-runner:store)
