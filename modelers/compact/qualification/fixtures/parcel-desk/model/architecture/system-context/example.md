# Parcel desk in a command-line process

## system-boundary-and-context

### system-boundary

The selected desk includes `Adapter`, `SubmissionService`, and `RequestBook`. The requester supplies the input body from outside the desk.

### external-context

The inspected launcher embeds the desk in one command-line process that reads one JSON body from standard input and prints its response.

### references

- [Requester role](corpus:/domain/domain-participants/example.md#role-and-contribution)

### evidence

- [Input accepted by Adapter.post](corpus:parcel-desk:adapter)
- [make_desk composition](corpus:parcel-desk:construct)
- [Command-line entry](corpus:parcel-desk:launch)

## relationships

| Key | Source | Predicate | Target | Context | Conditions | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| serves-pursuit-purpose-and-scope | [Parcel desk](corpus:/architecture/system-context/example.md#system-boundary-and-context) | architecture:serves-pursuit | [Dispatch request intake](corpus:/domain/purpose-and-scope/example.md#purpose-and-context) | The desk accepts and records parcel dispatch requests. Delivery falls outside its intake responsibility. | None. | [make_desk composition](corpus:parcel-desk:construct) [Command-line entry](corpus:parcel-desk:launch) |
