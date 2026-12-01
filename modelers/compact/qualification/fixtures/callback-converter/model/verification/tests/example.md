# Test callback row delivery

## verification-approach

### test-kind

component

### test-description

The test calls conversion with a collector callback in place of the receiving application.

### intended-focus

The callback-row scenario intends to test conversion and row delivery for two input lines with the default separator. Its convert invocation and local collector identify the sending-side callback boundary.

### evidence

- [check_callback_rows](corpus:converter:check)
- [convert](corpus:converter:convert)

## relationships

| Key | Source | Predicate | Target | Context | Conditions | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| targets-exchanges | [Source](corpus:/verification/tests/example.md#verification-approach) | verification:targets-for-testing | [Row delivery](corpus:/subsystem-interfaces/exchanges/example.md#exchange-behavior) | The callback-row scenario supplies a collector to convert and targets sending converted rows through that callback. | None. | [check_callback_rows](corpus:converter:check) [convert](corpus:converter:convert) |
| targets-local-capabilities | [Source](corpus:/verification/tests/example.md#verification-approach) | verification:targets-for-testing | [Conversion](corpus:/subsystem-design/local-capabilities/example.md#capability-description) | The scenario directly invokes conversion with two input lines and a collector callback. | None. | [check_callback_rows](corpus:converter:check) [convert](corpus:converter:convert) |
