# Dispatch request intake

## purpose-and-context

### purpose

The parcel desk is a command-line tool for recording parcel dispatch requests. A requester supplies a request ID and destination. On acceptance the desk records the destination under that ID and returns the ID to the requester.

### scope-and-exclusions

The desk records accepted requests in the book used for that intake. Delivery of the parcel and retention across restarts fall outside this intake.

### evidence

- [Adapter.post](corpus:parcel-desk:adapter)
- [RequestBook.put](corpus:parcel-desk:put)
- [Command-line entry](corpus:parcel-desk:launch)

## relationships

| Key | Source | Predicate | Target | Context | Conditions | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| refined-by-intention | [Source](corpus:/domain/purpose-and-scope/example.md#purpose-and-context) | domain:is-refined-by-intention | [Target](corpus:/domain/intentions/example.md#intended-outcome) | Intake supplies the organizing situation and book scope for the specific inferred effect of preserving an existing request destination. | None. | [Adapter.post](corpus:parcel-desk:adapter) [RequestBook.put](corpus:parcel-desk:put) |
