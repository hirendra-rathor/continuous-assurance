# Converter function

## role-and-implementation

### role-kind

internal

### role

The converter implements row preparation and synchronous callback dispatch within the row converter.

### implementation-mapping

`convert` implements row preparation and delivery to the supplied callback.


### evidence

- [convert](corpus:converter:convert)

## relationships

| Key | Source | Predicate | Target | Context | Conditions | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| belongs-to-participant-architectural-participants | [Source](corpus:/subsystem-design/components/example.md#role-and-implementation) | subsystem-design:belongs-to-participant | [Target](corpus:/architecture/architectural-participants/example.md#role-and-scope) | The converter function realizes the examined internal conversion responsibility. | None. | [convert](corpus:converter:convert) |
| offers-local-capability | [Source](corpus:/subsystem-design/components/example.md#role-and-implementation) | subsystem-design:offers-capability | [Target](corpus:/subsystem-design/local-capabilities/example.md#capability-description) | The converter function offers this bounded normal-path behavior. | None. | [convert](corpus:converter:convert) |
