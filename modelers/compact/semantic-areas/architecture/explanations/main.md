# Architecture Explanations

Follow the system boundary, responsibility allocation, and runtime hosting
connections. Incoming connections show how state, interfaces, and components
relate to architectural participants and which tests target architectural subjects.

## Reading the Views

Use the [shared arrow legend](../../facet-traceability.md#reading-the-arrows) to
distinguish Aspect claims from Facet navigation and incoming connections. Each
view below cites the models that own its predicates.

| View | Question | Markdown basis |
| --- | --- | --- |
| [Artifact topology](../../artifact-topology.mmd) | How do reusable definitions govern corpus subjects? | [Topology](../../artifact-topology.md) |
| [Shared Facet traceability](../../facet-traceability.mmd) | Which retained subject kinds connect across Perspectives? | [Definition basis](../../facet-traceability.md#definition-basis) |
| [Facet traceability](facet-traceability.mmd) | Which Facet kinds connect through registered Aspect endpoints? | [Architecture relationships](../semantic-model.md#relationships), [State Management relationships](../../state-management/semantic-model.md#relationships), [Subsystem Design relationships](../../subsystem-design/semantic-model.md#relationships), [Subsystem Interfaces relationships](../../subsystem-interfaces/semantic-model.md#relationships), [Verification relationships](../../verification/semantic-model.md#relationships) |
| [Aspect traceability](aspect-traceability.mmd) | Which Aspects are the authored endpoints, including local Aspects without an edge? | [Architecture relationships](../semantic-model.md#relationships), [State Management relationships](../../state-management/semantic-model.md#relationships), [Subsystem Design relationships](../../subsystem-design/semantic-model.md#relationships), [Subsystem Interfaces relationships](../../subsystem-interfaces/semantic-model.md#relationships), [Verification relationships](../../verification/semantic-model.md#relationships) |
| [System context](system-context.mmd) | Which registered connections involve system context? | [Architecture relationships](../semantic-model.md#relationships), [Verification relationships](../../verification/semantic-model.md#relationships) |
| [Architectural participants](architectural-participants.mmd) | Which registered connections involve architectural participants? | [Architecture relationships](../semantic-model.md#relationships), [State Management relationships](../../state-management/semantic-model.md#relationships), [Subsystem Design relationships](../../subsystem-design/semantic-model.md#relationships), [Subsystem Interfaces relationships](../../subsystem-interfaces/semantic-model.md#relationships), [Verification relationships](../../verification/semantic-model.md#relationships) |
| [Runtime units](runtime-units.mmd) | Which registered connections involve runtime units? | [Architecture relationships](../semantic-model.md#relationships), [Verification relationships](../../verification/semantic-model.md#relationships) |
