# Row converter

## role-and-scope

### role

The row converter builds ordered rows, invokes the supplied receiver, and returns the row count.

### classifications

- internal

### scope

This participant is internal to the selected library. The receiving application has not been assigned a retained architectural participant identity.

### implementation-mapping

`convert` prepares and delivers the rows. Its caller supplies the production receiving implementation.

### qualifications

- No domain-participant correspondence is established. The external receiving application also has no retained architectural identity in this selected scope.

### evidence

- [convert](corpus:converter:convert)

## relationships

| Key | Source | Predicate | Target | Context | Conditions | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| allocates-capability-required-capabilities | [Source](corpus:/architecture/architectural-participants/example.md#role-and-scope) | architecture:allocates-capability | [Target](corpus:/domain/required-capabilities/example.md#capability-description) | The row converter performs preparation and callback invocation; it does not own production receiving behavior. | None. | [convert](corpus:converter:convert) |
