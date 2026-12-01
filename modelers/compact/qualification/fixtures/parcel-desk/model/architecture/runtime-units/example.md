# Desk process

## execution-context

### runtime-kind

process

### execution-unit

The command-line process creates a desk and handles one input body.

### execution-environment

The invoking command-line environment hosts the desk’s adapter and request handler.

### evidence

- [Command-line entry](corpus:parcel-desk:launch)
- [make_desk composition](corpus:parcel-desk:construct)

## relationships

| Key | Source | Predicate | Target | Context | Conditions | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| hosts-participant-architectural-participants | [Source](corpus:/architecture/runtime-units/example.md#execution-context) | architecture:hosts-participant | [Target](corpus:/architecture/architectural-participants/example.md#role-and-scope) | The inspected command-line process hosts the request handler for one input; no deployed service topology is asserted. | None. | [Command-line entry](corpus:parcel-desk:launch) [make_desk composition](corpus:parcel-desk:construct) |
| hosts-adapter | [Source](corpus:/architecture/runtime-units/example.md#execution-context) | architecture:hosts-participant | [Adapter](corpus:/architecture/architectural-participants/adapter.md#role-and-scope) | The same command-line process hosts the caller adapter and the request handler; this does not merge their responsibility boundaries. | None. | [Launch](corpus:parcel-desk:launch) [Composition](corpus:parcel-desk:construct) |
| desk-setting | [Source](corpus:/architecture/runtime-units/example.md#execution-context) | architecture:occurs-in-context | [Target](corpus:/architecture/system-context/example.md#system-boundary-and-context) | The invoking process hosts the composed desk in the command-line setting; this establishes no production placement. | None. | [Launch](corpus:parcel-desk:launch) |
