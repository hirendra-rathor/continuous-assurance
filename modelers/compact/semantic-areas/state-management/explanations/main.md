# State Management Explanations

Follow state definitions to their domain concepts and state implementations to
the participants that maintain or use them. Incoming connections identify
components that maintain the state, capabilities that use it, and exchanges
that carry it.

## Reading the Views

Use the [shared arrow legend](../../facet-traceability.md#reading-the-arrows) to
distinguish Aspect claims from Facet navigation and incoming connections. Each
view below cites the models that own its predicates.

| View | Question | Markdown basis |
| --- | --- | --- |
| [Artifact topology](../../artifact-topology.mmd) | How do reusable definitions govern corpus subjects? | [Topology](../../artifact-topology.md) |
| [Shared Facet traceability](../../facet-traceability.mmd) | Which retained subject kinds connect across Perspectives? | [Definition basis](../../facet-traceability.md#definition-basis) |
| [Facet traceability](facet-traceability.mmd) | Which Facet kinds connect through registered Aspect endpoints? | [State Management relationships](../semantic-model.md#relationships), [Subsystem Design relationships](../../subsystem-design/semantic-model.md#relationships), [Subsystem Interfaces relationships](../../subsystem-interfaces/semantic-model.md#relationships) |
| [Aspect traceability](aspect-traceability.mmd) | Which Aspects are the authored endpoints, including local Aspects without an edge? | [State Management relationships](../semantic-model.md#relationships), [Subsystem Design relationships](../../subsystem-design/semantic-model.md#relationships), [Subsystem Interfaces relationships](../../subsystem-interfaces/semantic-model.md#relationships) |
| [State elements](state-elements.mmd) | Which registered connections involve state elements? | [State Management relationships](../semantic-model.md#relationships), [Subsystem Design relationships](../../subsystem-design/semantic-model.md#relationships), [Subsystem Interfaces relationships](../../subsystem-interfaces/semantic-model.md#relationships) |
