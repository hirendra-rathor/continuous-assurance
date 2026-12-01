# State elements

Use this method to answer: What does this state mean, what is its coarse shape,
and where is it represented and used?

## Information Needed

- **Operations on the information and how they establish its use.**
  Operations that create, change, derive, read, observe, or retain the
  information and establish how it is used.
- **Principal representations and the use that gives each its meaning.**
  These representations may be in memory, records, logs, messages, or
  external resources.
- **Related subjects and their interactions with the state.** Components, local
  capabilities, and exchanges identified within State and Subsystem, with
  evidence of how they change, observe, or communicate the state.

## Criteria for Identifying and Recording the Subject

- **The meaning and boundaries of a state subject.** A collection, record,
  resource, or condition warrants a state subject when its meaning and
  connections are useful at the level of subsystem responsibilities or
  interfaces. A field or variable warrants a split only when it needs
  independent reference at that level. Several representations can describe
  one state, and one record can hold several meaningful states. Explain what
  the state means and why it is needed in State definition.

- **How to interpret representations and when to resolve a mapping.**
  Interpretation and use distinguish current state, derived views,
  observations, and commands.
  Storage technology alone settles neither this distinction nor authority to
  change the meaning. A mapping needs resolution when subject identity or a
  connection depends on it. Equal field names alone are insufficient.

- **Recording state structures, representations, and operations.** In
  `structure-and-representation`, introduce each logical structure and
  immediately identify its concrete type or storage location. For a pending
  queue, name the collection or table that holds its entries when the source
  identifies it. In `state-operations`, name the work that creates, changes,
  derives or reads the state. Occurrence keys, detailed field schemas, every
  accessor, and every mutation sequence exceed this scope.

- **Ownership and meaning of domain and architectural claims.**
  State definition owns `represents-concept` for the examined domain
  correspondence. State implementation owns `maintained-by` and
  `used-by-participant` for the examined architectural responsibilities. A
  maintenance claim identifies who changes or maintains the state. A use claim
  identifies who reads it. Neither role establishes decision authority.

- **Evidence for local and architectural maintenance.** Use the
  [component method](../../subsystem-design/local-methods/components.md#criteria-for-identifying-and-recording-the-subject)
  for local `maintains-state` connections. Component membership alone cannot
  establish architectural `maintained-by`. Support the participant's maintenance
  independently.

- **Examining component and capability connections.** Readers and writers
  identify the component and capability connections that need completion.
  A claim about use or coordination retains any qualifying condition. Shared
  access alone cannot establish synchronization, and a missing necessary
  counterpart leaves relationship examination incomplete.

- **When the state description and the search for readers and writers can stop.**
  Elaboration of the state can stop when its meaning, coarse shape, and
  implementation are clear. The search for readers and writers continues until
  all required connections are covered. Transition, consistency, and recovery
  mechanisms need no separate narrative.

## Subject Naming

Use a noun phrase naming the information, resource, or condition held as state,
such as “Cached query results” rather than “Query evaluation.” Identify what is
selected, retained, or associated when a generic “selection” or “binding” would
hide the meaning. Include persistence or lifetime only when it is supported and
distinguishes the state subject.
