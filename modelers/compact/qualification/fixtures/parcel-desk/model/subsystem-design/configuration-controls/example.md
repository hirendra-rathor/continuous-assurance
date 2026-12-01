# Book capacity

## configuration-description

### configuration

Book capacity limits the number of retained requests.

### usage-and-effect

`make_desk` supplies capacity to `RequestBook`; `put` uses it to decide whether another request can be retained.

### evidence

- [make_desk composition](corpus:parcel-desk:construct)
- [RequestBook construction and put](corpus:parcel-desk:book)

## relationships

| Key | Source | Predicate | Target | Context | Conditions | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| used-by-component-components | [Source](corpus:/subsystem-design/configuration-controls/example.md#configuration-description) | subsystem-design:used-by-component | [Target](corpus:/subsystem-design/components/example.md#role-and-implementation) | The request book reads capacity to decide whether it can add an entry. | None. | [make_desk composition](corpus:parcel-desk:construct) [RequestBook construction and put](corpus:parcel-desk:book) |
| qualifies-capability-local-capabilities | [Source](corpus:/subsystem-design/configuration-controls/example.md#configuration-description) | subsystem-design:qualifies-capability | [Target](corpus:/subsystem-design/local-capabilities/example.md#capability-description) | Capacity changes the threshold at which retention rejects a new request in the examined path. | None. | [make_desk composition](corpus:parcel-desk:construct) [RequestBook construction and put](corpus:parcel-desk:book) |
