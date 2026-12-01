# Components

Use this method to answer: Who performs this local job, who supplies its
implementation, and where can it be examined?

## Information Needed

- **Source units performing a coherent local job**, including modules, generated
  code, closures, or procedural routines that share its implementation.
- **Evidence of how the component works with others.**
  Composition, dispatch, or shared state showing how the component works with
  others, as far as needed to explain the job, its realization, and its
  collaborations.
- **Subjects whose connections help explain the component's work.**
  Local capabilities, state, exchanges, and controls identified within State and
  Subsystem.

## Criteria for Identifying and Recording the Subject

- **When a responsibility merits its own component.**
  A component is a participant with a cohesive implementation
  responsibility worth referencing independently. Several units may implement
  one job, and one unit may contain separable jobs. A split needs a material
  difference in responsibility, scope, or reference needs. A helper alone needs
  no component.

- **Classifying a component's role and recognizing a dependency.**
  Classify the [component role](../semantic-model.md#subsystem-designcomponent-role)
  from source in the modeled system. Retain a dependency when an implementer
  needs to locate its particular contribution independently. An import or a
  possible caller alone supplies too little evidence. An application-owned
  wrapper can have an internal role while delegating work outside the system.

- **The local job, its result, and its implementation.**
  Explain what calls for this work, what the component does, and what result
  becomes available. Identify the local responsibility and principal implementation
  units. Distinguish the job from the architectural participant's broader
  responsibility and from a capability's offered work. Aliases or exclusions
  need explanation only to distinguish the responsibility.

- **`belongs-to-participant` needs evidence of architectural assignment.**
  Being called by a participant does not transfer a separate collaborator's
  responsibility to it. An unresolved owner stays explicit where it affects the
  local role.

- **The component owns `offers-capability`** for each local capability it offers.

- **When a component maintains a named state.**
  The component owns `maintains-state` for supported creation, update,
  retention, or derivation of a named state, including conditions on that
  connection. Reading state or calling another maintainer is insufficient.
  Architectural maintenance requires separate evidence at its coarser scope.

- **The account describes collaborations encountered in the bounded inquiry**,
  including work requested or offered, state changed or observed, and
  participation in exchanges. References to examined collaborators explain their
  roles. Apply the [local capability method](local-capabilities.md#criteria-for-identifying-and-recording-the-subject)
  to `uses-state` and `participates-in-exchange` for that work.

- **Examine direct containment, specialization, and delegation between
  independently useful components.** Record the supported
  [relationship](../semantic-model.md#relationships) at the abstraction where
  it holds. For composition, record `part-of` from the part to the whole
  and identify the construction or binding that establishes membership. If a
  class forms just one part of a broader component, describe its override
  in the implementation mapping.

- **When the component inquiry can close.**
  The inquiry can close when role, implementation mapping, collaborations, and
  required relationships are supported. Connection discovery continues for
  outstanding claims. A collaborator's internals warrant inspection only for a
  specific identity or relationship question. Lifecycle, mechanism, and failure
  accounts exceed what is needed to explain the role.

## Subject Naming

Use a noun phrase that identifies who or what performs the job, such as “Report
formatter” or “Snapshot store.” A familiar implementation name can serve as
the title when it conveys that responsibility at the component's scope. If
the title only describes an activity, rename the component and preserve its
identity. The activity itself can name a local capability.
