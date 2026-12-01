# Command and result

## exchange-behavior

### exchange-description

Submit sends ID, operation, and input and receives the queued job. Run sends an ID
and receives a terminal job or command error. Show sends an ID and receives the
stored job, including a failed record, without executing it.

### sender-and-receiver

Arguments flow from caller to CLI and service; JSON flows back to the caller.
Caught JobErrors produce error JSON and exit one. A failed run returns job JSON
with exit one; showing that same failed job returns exit zero.

### implementation-mapping

Argument parsing selects a service function; main serializes its record under
`job`, or catches JobError and serializes its code/message under `error`.

### qualifications

- JSON diagnostics cover JobError paths; arbitrary exceptions are outside this structured-error contract. Exit zero does not mean a shown job succeeded.
- One synchronous request/result is modeled. No notification or retry exchange is implemented by the inspected source.

### evidence

- [Command results](corpus:job-runner:cli)
- [failed-job assertions](corpus:job-runner:checks)
- [JobError payload](corpus:job-runner:errors)
