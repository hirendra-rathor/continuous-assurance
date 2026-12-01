# The desk MUST keep the stored destination for duplicate IDs within one book

## rule-definition

### rule-statement

When the receiving request book already contains the submitted ID, the parcel desk MUST reject the submission without changing the stored destination.

### scope-and-conditions

The constraint applies within the request book receiving that submission.

### evidence

- [RequestBook.put](corpus:parcel-desk:put)

## relationships

| Key | Source | Predicate | Target | Context | Conditions | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| protects-intent-intentions | [Source](corpus:/domain/domain-rules/example.md#rule-definition) | domain:protects-intent | [Target](corpus:/domain/intentions/example.md#intended-outcome) | Rejecting a duplicate before the assignment protects the existing destination in this path; it does not prove universal enforcement. | None. | [RequestBook.put](corpus:parcel-desk:put) |
| applies-to-domain-concepts | [Source](corpus:/domain/domain-rules/example.md#rule-definition) | domain:applies-to | [Target](corpus:/domain/domain-concepts/example.md#concept-definition) | The duplicate rule applies to the request ID within one request book. | None. | [RequestBook.put](corpus:parcel-desk:put) |
