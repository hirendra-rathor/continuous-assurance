# Submit, execute, and inspect work

## capability-description

### capability

The caller can admit a new job, execute it once from queued state, and inspect
its retained outcome through later commands.

### expected-result

Successful admission retains queued work. Successful execution stores a result;
a caught operation error stores failure. Inspection returns either form without
performing the operation again.

### qualifications

- The capability does not guarantee successful execution, safe concurrency, or recovery of an interrupted running job.

### evidence

- [Service behavior](corpus:job-runner:service)
- [command assertions](corpus:job-runner:checks)
