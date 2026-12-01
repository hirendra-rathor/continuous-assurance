# Retained requests

## state-definition

### state-description

Retained requests let the desk keep accepted destinations and recognize duplicate submissions.

### evidence

- [RequestBook construction and put](corpus:parcel-desk:book)
- [check_duplicate_preserves_destination](corpus:parcel-desk:check)

## state-implementation

### structure-and-representation

The request book keeps an in-memory mapping from each accepted request ID to its destination in the Python dictionary `RequestBook._requests`.

### state-operations

`RequestBook` creates the collection; `put` reads it to admit requests and adds accepted entries. The duplicate-preservation check reads the retained association.

### evidence

- [RequestBook construction and put](corpus:parcel-desk:book)
- [check_duplicate_preserves_destination](corpus:parcel-desk:check)

## relationships

| Key | Source | Predicate | Target | Context | Conditions | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| represents-concept-domain-concepts | [Source](corpus:/state-management/state-elements/example.md#state-definition) | state-management:represents-concept | [Target](corpus:/domain/domain-concepts/example.md#concept-definition) | The retained map represents the ID-to-destination association of a dispatch request within one book. | None. | [RequestBook construction and put](corpus:parcel-desk:book) [check_duplicate_preserves_destination](corpus:parcel-desk:check) |
| maintained-by-architectural-participants | [Source](corpus:/state-management/state-elements/example.md#state-implementation) | state-management:maintained-by | [Target](corpus:/architecture/architectural-participants/example.md#role-and-scope) | The request handler performs the examined put operation; this is not a claim of exclusive authority over all mutations. | None. | [RequestBook construction and put](corpus:parcel-desk:book) [check_duplicate_preserves_destination](corpus:parcel-desk:check) |
| used-by-participant-architectural-participants | [Source](corpus:/state-management/state-elements/example.md#state-implementation) | state-management:used-by-participant | [Target](corpus:/architecture/architectural-participants/example.md#role-and-scope) | The request handler uses map membership to reject a duplicate in this path. | None. | [RequestBook construction and put](corpus:parcel-desk:book) [check_duplicate_preserves_destination](corpus:parcel-desk:check) |
