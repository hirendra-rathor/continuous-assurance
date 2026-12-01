# Emit ordered rows

## capability-description

### capability

The row converter lets callers process text one row at a time through their callback. The callback receives each row’s position and fields. The caller receives the row count once every callback returns.

### implementation-mapping

`convert` prepares and delivers the rows; the supplied callback performs the receiving work.

### qualifications

- The production callback provider is unresolved; this capability identifies the sending work.

### evidence

- [convert](corpus:converter:convert)

## relationships

| Key | Source | Predicate | Target | Context | Conditions | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| contributes-to-required-capability-required-capabilities | [Source](corpus:/subsystem-design/local-capabilities/example.md#capability-description) | subsystem-design:contributes-to-required-capability | [Target](corpus:/domain/required-capabilities/example.md#capability-description) | The local preparation and callback sequence contributes row supply without establishing the receiver result. | None. | [convert](corpus:converter:convert) |
| uses-state-state-elements | [Source](corpus:/subsystem-design/local-capabilities/example.md#capability-description) | subsystem-design:uses-state | [Target](corpus:/state-management/state-elements/example.md#state-definition) | Emission reads rows and positions from this invocation-local tuple. | None. | [convert](corpus:converter:convert) |
| participates-in-exchange-exchanges | [Source](corpus:/subsystem-design/local-capabilities/example.md#capability-description) | subsystem-design:participates-in-exchange | [Target](corpus:/subsystem-interfaces/exchanges/example.md#exchange-behavior) | The `on_item` call implements the examined sending side; the production receiving side remains unresolved. | None. | [convert](corpus:converter:convert) |
