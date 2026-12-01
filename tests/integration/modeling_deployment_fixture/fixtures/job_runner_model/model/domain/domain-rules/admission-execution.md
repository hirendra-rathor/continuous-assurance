# The service MUST admit only valid jobs and execute only queued jobs

## rule-definition

### rule-statement

The service MUST admit only a nonblank, unused ID with a supported operation
and 1–200 characters of input. It MUST execute only a queued job and preserve
existing records when admission or the execution-state guard rejects a request.

### scope-and-conditions

These constraints apply to the inspected service paths and one selected store.
Loading permits an older operation name; running it fails if that operation is
no longer registered.

### qualifications

- No concurrent transaction, authorization rule, or retry policy is established.

### evidence

- [Service](corpus:job-runner:service)
- [store validation](corpus:job-runner:store)
- [checks](corpus:job-runner:checks)
