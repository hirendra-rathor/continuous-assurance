# Subsystem Design Local Methods

Retain the local component responsibilities, offered work, and controls needed to understand a
participant's implementation.

## Working Basis

1. **Vocabulary for component contributions.** Read the
   [shared Subsystem Design glossary](../../../../shared/vocabulary/subsystem-design.md)
   and apply [Vocabulary Use](../../../../shared/vocabulary/main.md) before
   recognizing, describing, or reviewing component contributions. Use a role to
   clarify the component's local job. Distinguish name lookup from dependency
   solving even when the source names both a resolver.

2. **Subject boundaries across implementation locations.** Follow responsibility
   and useful results across implementation locations rather than creating a
   subject for each file or function.

## Granularity and Investigation

Use the table below to select the method for the subject's Facet kind. Apply the
[discovery basis](../../discovery-and-review.md#subjects-and-occurrences) to
distinguish construction inputs from relationship targets. The invoking workflow
owns prerequisites, sequencing, and completion.

| Facet method | Apply the subject boundary | Bound the inquiry |
| --- | --- | --- |
| [Components](components.md) | Separate local jobs when responsibility, scope, or reference needs differ materially; do not promote every helper. | Establish the local job, implementation mapping, and examined collaborations without reconstructing the full class or package structure. |
| [Local capabilities](local-capabilities.md) | Group by useful work and basic result; split only when a subject or relationship endpoint needs independent reference. | Describe the result and implementation correspondence without reconstructing algorithms or complete exchange realization. |
| [Configuration controls](configuration-controls.md) | Identify the choice that affects the work. Keep equivalent bindings together and group distinct values only when they express one choice. | Identify the consumers and the effect. Investigate defaults, precedence, conversion, or validation only to settle identity or a connection. |
