# Requester

## role-and-contribution

### role-kind

End user

### role

The requester asks the parcel desk to record a dispatch request.

### contribution

The requester supplies the request ID and destination and receives the accepted ID from the desk.

### evidence

- [Adapter.post](corpus:parcel-desk:adapter)

## relationships

| Key | Source | Predicate | Target | Context | Conditions | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| requires-capability-required-capabilities | [Source](corpus:/domain/domain-participants/example.md#role-and-contribution) | domain:requires-capability | [Target](corpus:/domain/required-capabilities/example.md#capability-description) | The requester needs the desk to accept a dispatch request and retain its destination so it can be identified by the returned ID. | None. | [Adapter.post](corpus:parcel-desk:adapter) |
| preservation-interest | [Source](corpus:/domain/domain-participants/example.md#role-and-contribution) | domain:has-stake-in-intention | [Target](corpus:/domain/intentions/example.md#intended-outcome) | The input role is inferred to have an interest in retaining its originally supplied destination when a duplicate ID is rejected; this assigns no override authority. | None. | [Input](corpus:parcel-desk:adapter) [Preservation](corpus:parcel-desk:put) |
| request-concern | [Source](corpus:/domain/domain-participants/example.md#role-and-contribution) | domain:is-concerned-with-concept | [Target](corpus:/domain/domain-concepts/example.md#concept-definition) | The requester supplies the request identity and destination; the concern does not confer ownership of every retained request. | None. | [Input](corpus:parcel-desk:adapter) |
