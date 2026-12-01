# Rows of one invocation

## state-definition

### state-description

Converted rows hold the information supplied to the receiver during one conversion.

### evidence

- [convert](corpus:converter:convert)

## state-implementation

### structure-and-representation

Each invocation holds an ordered collection of converted rows in the local Python tuple `rows`. Each row is a tuple of fields.

### state-operations

`convert` builds rows, reads them for callback delivery, and returns their count.

### evidence

- [convert](corpus:converter:convert)

## relationships

| Key | Source | Predicate | Target | Context | Conditions | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| represents-concept-domain-concepts | [Source](corpus:/state-management/state-elements/example.md#state-definition) | state-management:represents-concept | [Target](corpus:/domain/domain-concepts/example.md#concept-definition) | The tuple represents the ordered collection of converted rows for one invocation. | None. | [convert](corpus:converter:convert) |
| maintained-by-architectural-participants | [Source](corpus:/state-management/state-elements/example.md#state-implementation) | state-management:maintained-by | [Target](corpus:/architecture/architectural-participants/example.md#role-and-scope) | The row converter constructs the local tuple. This does not give it authority over copies retained by the receiver. | None. | [convert](corpus:converter:convert) |
