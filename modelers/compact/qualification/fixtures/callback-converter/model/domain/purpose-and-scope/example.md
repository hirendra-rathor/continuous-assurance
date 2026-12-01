# Row conversion

## purpose-and-context

### purpose

A caller supplies delimited text and a receiver that can consume its rows. The library converts the text into ordered row values for that receiver.

### scope-and-exclusions

This account covers conversion and callback invocation within `convert`. Reading files, retaining results after the call, and the receiving application are outside this source boundary.

### qualifications

- File input and receiving work remain outside the selected library boundary; a normal callback return does not establish those results.

### evidence

- [convert](corpus:converter:convert)

## relationships

| Key | Source | Predicate | Target | Context | Conditions | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
