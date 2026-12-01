# Row receiver callback

## interface-definition

### interface-kind

callback

### process-locality

- in-process

### purpose-and-boundary

The `on_item` callback boundary lets conversion supply a row and its position to caller-provided behavior within a synchronous call.

### providers-and-consumers

The row converter consumes the receiving behavior and sends each row. The caller supplies the provider role, but its architectural identity and production implementation are unresolved. Provider does not mean the sender of this exchange.

### qualifications

- The production provider identity is unresolved, so only the consumer binding is authored. Sending arguments does not make conversion the provider of callback work.

### evidence

- [convert](corpus:converter:convert)

## relationships

| Key | Source | Predicate | Target | Context | Conditions | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| binds-consumer-architectural-participants | [Source](corpus:/subsystem-interfaces/interfaces/example.md#interface-definition) | subsystem-interfaces:binds-consumer | [Target](corpus:/architecture/architectural-participants/example.md#role-and-scope) | The row converter consumes callback work while sending row arguments. The unresolved provider identity is left unbound. | None. | [convert](corpus:converter:convert) |
