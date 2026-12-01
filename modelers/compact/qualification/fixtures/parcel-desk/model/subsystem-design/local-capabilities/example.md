# Retain a parcel dispatch request

## capability-description

### capability

The request book lets the intake service record a new request ID with its destination. The service can then identify the accepted request to its caller.

### implementation-mapping

`RequestBook.put` implements retention. `SubmissionService.submit` delegates that work to it.

### evidence

- [RequestBook.put](corpus:parcel-desk:put)
- [SubmissionService.submit](corpus:parcel-desk:submit)

## relationships

| Key | Source | Predicate | Target | Context | Conditions | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| contributes-to-required-capability-required-capabilities | [Source](corpus:/subsystem-design/local-capabilities/example.md#capability-description) | subsystem-design:contributes-to-required-capability | [Target](corpus:/domain/required-capabilities/example.md#capability-description) | Retention contributes the stored association to submission; it does not establish delivery. | None. | [RequestBook.put](corpus:parcel-desk:put) |
| uses-state-state-elements | [Source](corpus:/subsystem-design/local-capabilities/example.md#capability-description) | subsystem-design:uses-state | [Target](corpus:/state-management/state-elements/example.md#state-definition) | Retention reads membership and length and changes one map entry in the inspected path. | None. | [RequestBook.put](corpus:parcel-desk:put) |
| participates-in-exchange-exchanges | [Source](corpus:/subsystem-design/local-capabilities/example.md#capability-description) | subsystem-design:participates-in-exchange | [Target](corpus:/subsystem-interfaces/exchanges/example.md#exchange-behavior) | `RequestBook.put` contributes retention to the request leg through `SubmissionService.submit`. It does not implement the adapter representation or every exchange obligation. | None. | [SubmissionService.submit](corpus:parcel-desk:submit) [RequestBook.put](corpus:parcel-desk:put) |
