# Row callback arguments

## exchange-behavior

### exchange-description

The row converter reports each converted row to the supplied callback with its position in the input.

### sender-and-receiver

The row converter sends the position and fields to the supplied callback. The converter ignores the callback’s return value.

### implementation-mapping

The `on_item` call in `convert` sends the row; the check uses a collector substitute to observe the arguments.

### qualifications

- The production receiver is unresolved. The collector exposes arguments for checking and does not establish that receiver’s behavior.

### evidence

- [convert](corpus:converter:convert)
- [check_callback_rows](corpus:converter:check)

## relationships

| Key | Source | Predicate | Target | Context | Conditions | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| uses-interface-interfaces | [Source](corpus:/subsystem-interfaces/exchanges/example.md#exchange-behavior) | subsystem-interfaces:uses-interface | [Target](corpus:/subsystem-interfaces/interfaces/example.md#interface-definition) | The row invocation uses the `on_item` boundary, with conversion as sender and service consumer. | None. | [convert](corpus:converter:convert) [check_callback_rows](corpus:converter:check) |
| carries-concept-domain-concepts | [Source](corpus:/subsystem-interfaces/exchanges/example.md#exchange-behavior) | subsystem-interfaces:carries-concept | [Target](corpus:/domain/domain-concepts/example.md#concept-definition) | The callback communicates a converted row and its position within the current conversion. | None. | [convert](corpus:converter:convert) [check_callback_rows](corpus:converter:check) |
| carries-state-state-elements | [Source](corpus:/subsystem-interfaces/exchanges/example.md#exchange-behavior) | subsystem-interfaces:carries-state | [Target](corpus:/state-management/state-elements/example.md#state-definition) | One call communicates one row from the invocation-local tuple, not the entire state or a persistence guarantee. | None. | [convert](corpus:converter:convert) [check_callback_rows](corpus:converter:check) |
