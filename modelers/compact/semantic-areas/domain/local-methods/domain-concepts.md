# Concepts

Use this method to answer: What does this concept mean, and which other
concepts help define it?

## Information Needed

- **Prior accounts that suggest concepts.**
  Completed Architecture accounts of the system boundary and responsibilities,
  together with State and Subsystem accounts of state meanings, exchanges, and
  local work that expose candidate domain meanings.
- **Use at a domain boundary.**
  The candidate's use at a domain boundary. Names and data structures locate
  possible concepts.
- **Evidence for distinctions and required connections.**
  Representations or references relevant to distinguishing meanings or
  establishing a required connection.

## Criteria for Identifying and Recording the Subject

- **Terms needed to explain the domain.**
  Look for terms needed to explain participants' intentions, system
  capabilities and the rules that constrain them. For example, a reservation
  is the subject an applicant seeks and an approval rule constrains. A
  representation matters here when changing it would change what a
  participant can do or rely on.

- **When a concept merits its own account.**
  A concept has meaning or relationships independently useful to the domain
  account. Objects, resources, events, values, and compositions can qualify
  without persistence or object-oriented source.

- **When an attribute stays with its subject.**
  An attribute stays with its subject unless it has independently useful
  identity or relationships.

- **Defining the term in use.**
  Open `definition` with the kind of thing the term denotes. Name the system
  or role that uses it and explain how, when that resolves an ambiguity. A
  representative use can distinguish a named operation, an invocation of it,
  its arguments, and its result.

- **Meanings tied to an execution.**
  For a meaning tied to an execution, identify a concrete operation and the
  instance or resource involved. Distinguish the program code from the
  configured instance it uses when that matters. Explain a value's availability
  or lifetime only when it helps define the concept. Describe another form
  when it changes that meaning.

- **How one concept helps define another.**
  After identifying the concepts, examine which independently useful concepts
  directly help define each one. For each supported connection, author
  `builds-upon` from the higher-level Concept definition to its foundation's
  Concept definition. In Context, explain what the foundation contributes
  and identify any form of the higher-level concept in which it applies.
  Cite source for the connection itself.

- **Limits on inferring a dependency.**
  Co-occurrence, execution order, a suggested reading order, or a path through
  a third concept alone leaves the pair unconnected. Several foundations can
  define one concept, and independent peers can stand on their own. If
  proposed claims form a cycle, revisit the definitions and the evidence for
  each direction. Record unresolved dependencies in the construction record.

- **Resolving ambiguous aliases.**
  Compare uses when an alias introduces ambiguity. Equal values or matching
  labels alone cannot join subjects, and distinct representations may share a
  concept when use supports the same meaning. A requested job and an execution
  attempt remain distinct even when both are called “job.”

- **When the concept inquiry can close.**
  The inquiry can close when meaning and required correspondence are supported.
  An unresolved mapping that prevents a required connection remains a specific
  gap. Occurrence identity, uniquely identifying fields, comparison and key
  construction, namespaces, and temporal correlation mechanics need no routine
  investigation.

## Subject Naming

Use a noun phrase that identifies the concept, with a modifier when it clarifies
the concept’s meaning or distinguishes adjacent concepts. “Read-only report snapshot”
makes the object's use clearer than “Reading snapshot.” Concepts may describe
events or values as well as objects; their names need not imply storage or
persistence.
