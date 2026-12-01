# Caller adapter

## role-and-scope

### role

The caller adapter translates an input body into a submission and presents the accepted ID to the caller.

### classifications

- internal

### scope

This internal participant owns `Adapter.post` and its caller-facing body representation. The request handler owns retention and rejection; sharing a process does not merge those responsibilities.

### implementation-mapping

`Adapter.post` translates the caller’s body into a submission and returns the acceptance representation.

### qualifications

- The adapter mediates Requester input; it does not enact that domain role. No domain-participant correspondence is asserted.

### evidence

- [Adapter.post](corpus:parcel-desk:adapter)

## relationships

| Key | Source | Predicate | Target | Context | Conditions | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| desk-setting | [Source](corpus:/architecture/architectural-participants/adapter.md#role-and-scope) | architecture:participates-in-context | [Target](corpus:/architecture/system-context/example.md#system-boundary-and-context) | This participant operates inside the composed desk boundary in the inspected command-line setting. | None. | [Composition](corpus:parcel-desk:construct) [Launch](corpus:parcel-desk:launch) |
