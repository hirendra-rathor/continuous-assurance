# Request handler

## role-and-scope

### role

The request handler accepts request data and retains it through the request book, returning the accepted ID or a rejection.

### classifications

- internal

### scope

This internal logical participant includes `SubmissionService` and its `RequestBook`. `Adapter` owns the caller-facing representation boundary.

### implementation-mapping

`SubmissionService` coordinates intake and `RequestBook` retains accepted requests.

### qualifications

- No correspondence to a retained domain participant is established. The only domain participant is the external Requester, so the request handler receives no corresponds-to-domain-participant claim.

### evidence

- [SubmissionService.submit](corpus:parcel-desk:submit)
- [RequestBook.put](corpus:parcel-desk:put)
- [make_desk composition](corpus:parcel-desk:construct)

## relationships

| Key | Source | Predicate | Target | Context | Conditions | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| allocates-capability-required-capabilities | [Source](corpus:/architecture/architectural-participants/example.md#role-and-scope) | architecture:allocates-capability | [Target](corpus:/domain/required-capabilities/example.md#capability-description) | The request handler performs the retention and rejection portion of submission; the caller supplies data through the adapter. | None. | [SubmissionService.submit](corpus:parcel-desk:submit) [RequestBook.put](corpus:parcel-desk:put) [make_desk composition](corpus:parcel-desk:construct) |
| desk-setting | [Source](corpus:/architecture/architectural-participants/example.md#role-and-scope) | architecture:participates-in-context | [Target](corpus:/architecture/system-context/example.md#system-boundary-and-context) | This participant operates inside the composed desk boundary in the inspected command-line setting. | None. | [Composition](corpus:parcel-desk:construct) [Launch](corpus:parcel-desk:launch) |
