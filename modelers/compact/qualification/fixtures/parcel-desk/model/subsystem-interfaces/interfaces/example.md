# Request submission API

## interface-definition

### interface-kind

API

### process-locality

- in-process

### purpose-and-boundary

The submission interface crosses from `Adapter` to `SubmissionService` to request intake. It exposes an accepted request ID or a raised rejection in the inspected synchronous call.

### providers-and-consumers

The request handler provides submission. The API adapter consumes submission by passing the caller-supplied ID and destination. Both roles are bound to their separate architectural participants.

### evidence

- [Adapter.post](corpus:parcel-desk:adapter)
- [SubmissionService.submit](corpus:parcel-desk:submit)

## relationships

| Key | Source | Predicate | Target | Context | Conditions | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| binds-provider-architectural-participants | [Source](corpus:/subsystem-interfaces/interfaces/example.md#interface-definition) | subsystem-interfaces:binds-provider | [Target](corpus:/architecture/architectural-participants/example.md#role-and-scope) | The request handler provides submission within the inspected desk instance. | None. | [Adapter.post](corpus:parcel-desk:adapter) [SubmissionService.submit](corpus:parcel-desk:submit) |
| binds-consumer-adapter | [Source](corpus:/subsystem-interfaces/interfaces/example.md#interface-definition) | subsystem-interfaces:binds-consumer | [Adapter](corpus:/architecture/architectural-participants/adapter.md#role-and-scope) | The caller adapter consumes submission by passing id and destination to the request handler in the inspected call. This is a local synchronous boundary, not an HTTP service contract. | None. | [Adapter.post](corpus:parcel-desk:adapter) [SubmissionService.submit](corpus:parcel-desk:submit) |
