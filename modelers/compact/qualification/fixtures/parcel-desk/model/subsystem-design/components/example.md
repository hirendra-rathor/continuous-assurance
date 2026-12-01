# Request book

## role-and-implementation

### role-kind

internal

### role

The request book retains accepted requests for the request handler and rejects duplicate or excess entries.

### implementation-mapping

`RequestBook` holds the in-memory collection; its `put` method admits and retains requests.

### evidence

- [RequestBook construction and put](corpus:parcel-desk:book)
- [make_desk composition](corpus:parcel-desk:construct)

## relationships

| Key | Source | Predicate | Target | Context | Conditions | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| belongs-to-participant-architectural-participants | [Source](corpus:/subsystem-design/components/example.md#role-and-implementation) | subsystem-design:belongs-to-participant | [Target](corpus:/architecture/architectural-participants/example.md#role-and-scope) | The request book supplies the retention part of the request handler within the inspected composition. | None. | [RequestBook construction and put](corpus:parcel-desk:book) [make_desk composition](corpus:parcel-desk:construct) |
| offers-local-capability | [Source](corpus:/subsystem-design/components/example.md#role-and-implementation) | subsystem-design:offers-capability | [Target](corpus:/subsystem-design/local-capabilities/example.md#capability-description) | The request book offers retention under the duplicate and capacity conditions described. | None. | [RequestBook.put](corpus:parcel-desk:put) |
| retains-request-map | [Source](corpus:/subsystem-design/components/example.md#role-and-implementation) | subsystem-design:maintains-state | [Target](corpus:/state-management/state-elements/example.md#state-definition) | RequestBook constructs the map and inserts accepted associations under the duplicate and capacity conditions; this is not an exclusive-authority claim. | None. | [Book](corpus:parcel-desk:book) [Put](corpus:parcel-desk:put) |
