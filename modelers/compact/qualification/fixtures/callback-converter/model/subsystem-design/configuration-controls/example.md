# Field separator

## configuration-description

### configuration

The field separator selects the delimiter used to divide a line into fields.

### usage-and-effect

`convert` passes the supplied separator to `line.split` while constructing rows.

### evidence

- [convert](corpus:converter:convert)
- [check_callback_rows](corpus:converter:check)

## relationships

| Key | Source | Predicate | Target | Context | Conditions | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| used-by-component-components | [Source](corpus:/subsystem-design/configuration-controls/example.md#configuration-description) | subsystem-design:used-by-component | [Target](corpus:/subsystem-design/components/example.md#role-and-implementation) | The converter passes the separator argument to `line.split` during row construction. | None. | [convert](corpus:converter:convert) [check_callback_rows](corpus:converter:check) |
| qualifies-capability-local-capabilities | [Source](corpus:/subsystem-design/configuration-controls/example.md#configuration-description) | subsystem-design:qualifies-capability | [Target](corpus:/subsystem-design/local-capabilities/example.md#capability-description) | The separator controls field splitting before emission; only the default comma case is retained here. | None. | [convert](corpus:converter:convert) [check_callback_rows](corpus:converter:check) |
