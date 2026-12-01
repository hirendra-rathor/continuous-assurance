# Explaining Compact Subjects

Use these examples with
[Semantic Modeling Language](../../../guidance/semantic-modeling-language.md).
They show how to explain a purpose, useful work, and necessary evidence limits
inside Compact’s fields. Match their clarity at the navigational depth selected
by the area contracts. A short account is complete when the subject and its
connections are understandable; examples do not add an investigation obligation.

The parcel desk and text converter below are fictional teaching examples.
The populated Markdown blocks for the parcel desk show complete Facet
layouts; they are not a standalone Corpus or a coverage target. The illustrative
Source References `book`, `put`, and `submit` denote the corresponding source
below; `book` includes the class docstring and constructor. A real Corpus
declares its own inspected Source References and authors
every supported relationship under its selected Semantic Model. Empty
relationship tables here do not establish examined absence in a real model.

```python
class RequestBook:
    """Retain parcel dispatch requests at one desk."""

    def __init__(self, capacity):
        self.requests = {}
        self.capacity = capacity

    def put(self, request_id, destination):
        if request_id in self.requests:
            raise ValueError("duplicate request")
        if len(self.requests) >= self.capacity:
            raise ValueError("capacity exhausted")
        self.requests[request_id] = destination


def submit(book, request_id, destination):
    """Accept a parcel dispatch request for later handling."""
    book.put(request_id, destination)
    return request_id
```

## Purpose Through Useful Work

A compressed purpose account might read: “The pursuit connects caller-supplied
request identity and destination with bounded intake retention.” A reader must
translate those abstractions before recognizing the work. The account below
names the requester and useful result, keeps implementation details outside
Domain, and separates the stated purpose from the behavior actually shown.
For the worked examples, its Facet path is
`domain/purpose-and-scope/parcel-dispatch-intake.md`.

```markdown
# Intake of parcel dispatch requests

## purpose-and-context

### purpose

A requester submits the ID and destination of a parcel dispatch request to the parcel desk. When the desk accepts the request, it records the destination under that ID and returns the ID to the requester as confirmation.

### scope-and-exclusions

Intake at one desk covers the requests it accepts and records. The desk's stated purpose for collecting them is later handling. Transporting the parcel and confirming delivery fall outside this operation.

### evidence

- [Desk purpose and request book](corpus:prose-examples:book)
- [Submission](corpus:prose-examples:submit)
- [Request retention](corpus:prose-examples:put)

## relationships

| Key | Source | Predicate | Target | Context | Conditions | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
```

The submission docstring explains why the desk accepts requests. The code
shows what the requester can observe at intake. A returned ID confirms that
the desk accepted the request, which is all the evidence establishes about
its progress toward delivery.

## Capability Description And Its Source Correspondence

A compressed work account might read: “Instance-bound intake retention via
put/submit.” Name the useful work and explain the implementation’s contribution.
The capability needs no separate `scope-and-conditions` field or rejection-path narrative.
A condition belongs beside the meaning or relationship it is needed to qualify.

```markdown
# Retain a parcel dispatch request

## capability-description

### capability

When the request book accepts a parcel dispatch request, it records the request’s destination under the supplied ID in that book instance.

### implementation-mapping

`submit` calls `put` on the supplied book and returns the request ID after the call returns. The `RequestBook.put` implementation records the destination.

### references

- [Why the desk accepts parcel dispatch requests](corpus:/domain/purpose-and-scope/parcel-dispatch-intake.md#purpose-and-context)

### qualifications

- The source does not show which callers share a book. Connections to a particular caller’s retained state remain unresolved.

### evidence

- [Book construction](corpus:prose-examples:book)
- [Request retention](corpus:prose-examples:put)
- [Submission](corpus:prose-examples:submit)

## relationships

| Key | Source | Predicate | Target | Context | Conditions | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
```

The title names the parcel dispatch request. The opening sentence of
`capability` also names it, so a reader who retrieves just this Aspect can
identify which request the book records. Within the Facet, “the request”
can refer to that same subject. The content reference leads to the Domain
account for the purpose that record serves.

The implementation mapping explains the entry point’s role and the recording
work that `RequestBook.put` performs. Identifying the implementation reached
by a particular call to `submit` would require evidence of which book the
caller supplies. Error messages, the order of rejection checks, and individual
control-flow steps are unnecessary for this navigation account. A later
investigation can examine those details for a specific change. If a retained
rule or relationship depends on a condition, explain that condition and its
supported consequence there.

A string field permits several paragraphs when its meaning needs them; it does
not permit a numbered list. Neither a placeholder nor this short example sets
a sentence limit, and extra paragraphs must still serve the selected question.

## A Capability With Two Recipients

A text conversion library offers a different example. Its caller supplies
delimited text and a receiver function.

```python
def convert(source, on_item, *, separator=","):
    rows = tuple(tuple(line.split(separator)) for line in source.splitlines())
    for index, row in enumerate(rows):
        on_item(index, row)
    return len(rows)
```

“The converter supplies conversion information and returns a result” leaves
both recipients and values implicit. The following account identifies each.

> The converter splits each input line into a row of fields. It passes each
> row's position and fields to the caller-supplied receiver, `on_item`.
> After delivering all the rows, it returns their count to the caller.

A Relationship Claim about an input row can use the same names to explain
that the receiver obtains that row’s fields and position.

## Qualifications That Explain A Limit

An opaque qualification might read: “Instance-selection correspondence remains
unestablished.” The qualification on **Retain a parcel dispatch request**
names the missing connection. The source leaves open which callers use the
same book's state. Inspecting their binding is necessary when that relationship belongs to
the declared scope. The qualification preserves the unfinished obligation; it
does not permit the modeler to skip required relationship discovery.

“This operation stores requests in the selected book” states applicability and
belongs in the capability account. The missing caller binding is a specific evidence
gap. It neither requires a survey of every unexamined behavior nor implies that
concurrent calls fail or that the information cannot be retained elsewhere.

Use the selected profile's treatment of qualifications. Compact permits this
field only where the template declares it, and an optional qualification should
be omitted when it adds nothing. Do not inventory unrelated behavior that was
not examined or repeat the model's source basis. Keep each qualification with
the claim it limits and make its consequence clear. Clearer wording must
preserve the distinction between an unknown relationship and an observed restriction.
