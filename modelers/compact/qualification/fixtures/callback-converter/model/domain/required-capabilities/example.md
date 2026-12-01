# Supply converted rows

## capability-description

### capability

A caller gives the converter delimited text and a receiver function. The converter splits each input line into a row of fields and passes its position and fields to that receiver.

### expected-result

The receiver gets the rows in input order. After every receiver call returns, the converter returns the row count to its caller.


### evidence

- [convert](corpus:converter:convert)

## relationships

| Key | Source | Predicate | Target | Context | Conditions | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| concerns-concept-domain-concepts | [Supply converted rows](corpus:/domain/required-capabilities/example.md#capability-description) | domain:concerns-concept | [Input row](corpus:/domain/domain-concepts/example.md#concept-definition) | The receiver obtains each input row's fields and position from the converter. | None. | [convert](corpus:converter:convert) |
