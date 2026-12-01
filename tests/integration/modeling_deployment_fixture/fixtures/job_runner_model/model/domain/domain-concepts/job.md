# Job

## concept-definition

### definition

A job is one retained request to apply a named operation to text, together with
its execution outcome when available.

A nonblank ID identifies the job inside one selected store. Reusing an existing
ID is rejected; an identical ID in another store is outside that identity scope.

### qualifications

- The concept does not establish global identity, a tenant boundary, or an authorization relationship.

### evidence

- [Service guards](corpus:job-runner:service)
- [stored identity checks](corpus:job-runner:store)
