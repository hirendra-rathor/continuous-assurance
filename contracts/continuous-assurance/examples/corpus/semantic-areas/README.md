# Corpus Contract Examples

These bounded Semantic Area packages describe a fictional queue system.
They illustrate the [Corpus Markdown Convention](../../../corpus-markdown-convention.md)
using the [Domain profile](domain/representation-profile/main.md)
and [Architecture profile](architecture/representation-profile/main.md).
For populated files, use the convention's instance rules and these profiles.
For reusable-definition examples, read their models and templates with the
[Semantic Area authoring guide](../../../authoring/semantic-area/main.md).
The [exchange contract](../../../corpus-interfaces.md#profile-declaration-implementation)
describes how the software combines those definitions and decodes instances.

## Example Layout

Copy the three metadata files from the parent directory into a selected `model/`
directory alongside the populated Facets already supplied under
[`../model/`](../model/). Reusable templates declare local fields; the
[shared profile](example-fields.profile.md) declares the Evidence section that
populated Aspects append after those fields.

```text
<workspace>/model/
  corpus-context.yaml
  source.yaml
  source-references.yaml
  domain/lifecycle/work-retry.md
  architecture/subsystem/queue.md
  architecture/decision/queue-capacity.md
```

The `corpus:/` links start at this selected `model/` directory;
fragment-only links address Aspects in the same Facet file.
The lifecycle's retry Transition references the same waiting State as its
source and target. The queue's Responsibility Allocation contains a table of
records with responsibility, required outcome, requiring choice, and source
support fields. The capacity Choice governs that allocation and supplies its
rationale as an object with prose and scalar table columns.

## Example Context

The [context](../corpus-context.yaml), [source declarations](../source.yaml),
and [evidence catalogue](../source-references.yaml) use the current Corpus Layout.
The Semantic Area releases and their Perspectives use `version: 0.2.1`.
The context supplies a stable corpus identity and the complete Perspective
member set. Validation and rebuilding preserve that membership and its governing
area releases.

The evidence is fictional and establishes no real-world assurance. Integration
tests decode these populated files through the production front end and check the
normalized values against the declaration schema and example graph policies.
