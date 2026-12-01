# Test duplicate-request intake

## verification-approach

### test-kind

unit

### test-description

The test calls intake twice on one in-memory request book.

### intended-focus

The duplicate-request scenario intends to test preservation of the first destination when a second submission uses the same identifier in one request book.

### evidence

- [check_duplicate_preserves_destination](corpus:parcel-desk:check)
- [RequestBook.put](corpus:parcel-desk:put)

## relationships

| Key | Source | Predicate | Target | Context | Conditions | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| targets-intention | [Source](corpus:/verification/tests/example.md#verification-approach) | verification:targets-for-testing | [Destination preservation](corpus:/domain/intentions/example.md#intended-outcome) | The named duplicate-preservation scenario and repeated identifier target preservation of the existing destination during intake within one book. | None. | [check_duplicate_preserves_destination](corpus:parcel-desk:check) [RequestBook.put](corpus:parcel-desk:put) |
| targets-domain-rules | [Source](corpus:/verification/tests/example.md#verification-approach) | verification:targets-for-testing | [Duplicate rule](corpus:/domain/domain-rules/example.md#rule-definition) | The scenario targets the preservation part of the duplicate rule by submitting two destinations for the same identifier within one book. | None. | [check_duplicate_preserves_destination](corpus:parcel-desk:check) [RequestBook.put](corpus:parcel-desk:put) |
| targets-component | [Source](corpus:/verification/tests/example.md#verification-approach) | verification:targets-for-testing | [Request book](corpus:/subsystem-design/components/example.md#role-and-implementation) | The scenario constructs and directly exercises RequestBook as its subject. | None. | [check_duplicate_preserves_destination](corpus:parcel-desk:check) [RequestBook.put](corpus:parcel-desk:put) |
| targets-local-capabilities | [Source](corpus:/verification/tests/example.md#verification-approach) | verification:targets-for-testing | [Request intake](corpus:/subsystem-design/local-capabilities/example.md#capability-description) | Repeated calls to put identify request intake under a duplicate identifier as the intended capability. | None. | [check_duplicate_preserves_destination](corpus:parcel-desk:check) [RequestBook.put](corpus:parcel-desk:put) |
