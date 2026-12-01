# I want the original destination preserved

## intended-outcome

### desired-outcome

The requester should be able to rely on the originally accepted destination when the same ID is submitted again to the same request book.

### evidence

- [RequestBook.put](corpus:parcel-desk:put)

## relationships

| Key | Source | Predicate | Target | Context | Conditions | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| preserved-request | [Source](corpus:/domain/intentions/example.md#intended-outcome) | domain:concerns-concept | [Target](corpus:/domain/domain-concepts/example.md#concept-definition) | The inferred preservation effect concerns the existing request and its destination within one book. | None. | [Duplicate guard](corpus:parcel-desk:put) |
