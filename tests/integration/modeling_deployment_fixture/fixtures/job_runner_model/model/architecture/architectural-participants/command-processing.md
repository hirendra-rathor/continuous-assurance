# Command processing

## role-and-scope

### role

Command processing translates caller requests into admission, inspection, or
execution and returns a structured response.

### classifications

- internal

### scope

The CLI delegates to the job service, which uses storage and operation functions
inside the same process. The invoking caller owns when each command runs.

### implementation-mapping

main dispatches once, the service loads a store, and run calls its selected
operation before saving the terminal record. No background task is created.

### qualifications

- This is a logical responsibility grouping, not a claim of independent deployment or exclusive filesystem access.
- External programs can still modify the selected path.

### evidence

- [CLI](corpus:job-runner:cli)
- [service](corpus:job-runner:service)
- [store](corpus:job-runner:store)
