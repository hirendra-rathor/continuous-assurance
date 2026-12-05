# Submit a dispatch request

## capability-description

### capability

The desk accepts a request ID and destination for intake from a requester.

### expected-result

The desk records the destination under the supplied ID and returns that ID to the requester when it accepts the request.

### evidence

- [SubmissionService.submit](corpus:evidence:submit)
- [RequestBook.put](corpus:evidence:put)

## relationships

| Key | Source | Predicate | Target | Context | Conditions | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| contributes-to-intent-intentions | [Source](corpus:/domain/required-capabilities/example.md#capability-description) | domain:contributes-to-intent | [Target](corpus:/domain/intentions/example.md#intended-outcome) | The duplicate rejection in the inspected intake path contributes to preserving an existing destination; no cross-process guarantee follows. | None. | [SubmissionService.submit](corpus:evidence:submit) [RequestBook.put](corpus:evidence:put) |
| concerns-concept-domain-concepts | [Source](corpus:/domain/required-capabilities/example.md#capability-description) | domain:concerns-concept | [Target](corpus:/domain/domain-concepts/example.md#concept-definition) | Submission creates a dispatch request identified within the selected request book. | None. | [SubmissionService.submit](corpus:evidence:submit) [RequestBook.put](corpus:evidence:put) |
