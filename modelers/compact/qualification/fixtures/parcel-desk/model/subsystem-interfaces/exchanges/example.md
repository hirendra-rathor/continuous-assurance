# Submission request and acceptance

## exchange-behavior

### exchange-description

A dispatch request identifies a parcel request and its destination. The acceptance reply carries the ID under which the request handler recorded it.

### sender-and-receiver

The adapter sends the request ID and destination to the request handler. After recording the request, the handler returns the accepted ID to the adapter.

### implementation-mapping

`Adapter.post` calls `SubmissionService.submit` and presents its returned ID as acceptance.

### evidence

- [Adapter.post](corpus:parcel-desk:adapter)
- [SubmissionService.submit](corpus:parcel-desk:submit)
- [RequestBook.put](corpus:parcel-desk:put)

## relationships

| Key | Source | Predicate | Target | Context | Conditions | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| uses-interface-interfaces | [Source](corpus:/subsystem-interfaces/exchanges/example.md#exchange-behavior) | subsystem-interfaces:uses-interface | [Target](corpus:/subsystem-interfaces/interfaces/example.md#interface-definition) | The synchronous submission request and acceptance use the request submission API and its named roles. | None. | [Adapter.post](corpus:parcel-desk:adapter) [SubmissionService.submit](corpus:parcel-desk:submit) [RequestBook.put](corpus:parcel-desk:put) |
| carries-concept-domain-concepts | [Source](corpus:/subsystem-interfaces/exchanges/example.md#exchange-behavior) | subsystem-interfaces:carries-concept | [Target](corpus:/domain/domain-concepts/example.md#concept-definition) | The request leg communicates the ID and destination that define the dispatch request within one book. | None. | [Adapter.post](corpus:parcel-desk:adapter) [SubmissionService.submit](corpus:parcel-desk:submit) [RequestBook.put](corpus:parcel-desk:put) |
| carries-state-state-elements | [Source](corpus:/subsystem-interfaces/exchanges/example.md#exchange-behavior) | subsystem-interfaces:carries-state | [Target](corpus:/state-management/state-elements/example.md#state-definition) | The accepted-ID result identifies the retained entry in this book; it does not expose the whole map or prove later delivery. | None. | [Adapter.post](corpus:parcel-desk:adapter) [SubmissionService.submit](corpus:parcel-desk:submit) [RequestBook.put](corpus:parcel-desk:put) |
