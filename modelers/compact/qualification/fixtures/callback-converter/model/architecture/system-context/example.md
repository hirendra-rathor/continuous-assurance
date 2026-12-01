# Conversion library and its caller

## system-boundary-and-context

### system-boundary

The selected system contains `convert`. Its caller and the callable supplied as `on_item` are external to this library boundary.

### external-context

The surrounding application invokes the library directly and supplies its receiving callback.

### qualifications

- The production caller and its deployment are not supplied, so no runtime placement is asserted.

### evidence

- [convert](corpus:converter:convert)

## relationships

| Key | Source | Predicate | Target | Context | Conditions | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| serves-pursuit-purpose-and-scope | [Source](corpus:/architecture/system-context/example.md#system-boundary-and-context) | architecture:serves-pursuit | [Target](corpus:/domain/purpose-and-scope/example.md#purpose-and-context) | The library supplies row conversion within the declared callable boundary; file I/O and receiving work remain outside. | None. | [convert](corpus:converter:convert) |
