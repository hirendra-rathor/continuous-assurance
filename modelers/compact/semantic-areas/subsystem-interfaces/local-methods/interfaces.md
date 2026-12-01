# Interfaces

Use this method to answer: Which boundary is crossed, and which participants
supply and use its service or information?

## Information Needed

- **Evidence of the boundary and its participants.**
  The boundary offering work or information and the source connecting its
  participants. Declarations, registrations, adapters, calls, and handlers can
  each establish part of the boundary.
- **Registration or composition evidence when a call site cannot establish roles.**
  Registration or composition evidence when a call site alone cannot establish
  roles. A signature or transport name alone cannot establish the interface's
  meaning.
- **Local work at the boundary and exchanges that clarify its roles.**
  Components and local capabilities identified within State and Subsystem that
  supply or use the boundary, with exchanges that clarify its endpoint roles.

## Criteria for Identifying and Recording the Subject

- **Recognizing a meaningful responsibility boundary.**
  An interface exposes meaningful work or information across a responsibility
  boundary through a local call, callback, message channel, or other examined
  mechanism. A private helper alone need not qualify. Shared process placement
  can still contain a meaningful responsibility boundary.

- **When to separate interfaces or share one.**
  Independently governed endpoint responsibilities or offered meanings warrant
  distinct interfaces. Compatible exchange families can share a single
  interface.

- **Interface kind and process locality at the crossing.**
  Identify the [interface kind](../semantic-model.md#subsystem-interfacesinterface-kind)
  at the actual crossing. A command can receive a parser in its constructor
  and request a parse through the parser's API. When the parser visits a
  syntax node, it invokes the handler the command supplied for that point.
  That invocation is a callback. Both interactions can take place in the same
  process. Establish locality from the observed calls or transport.

- **Binding participants by the work they supply or use.**
  The account describes what crosses the boundary and what each role supplies or
  uses. It names the examined component or external party holding each role at
  the supported scope. Service meaning determines the provider and consumer
  bindings to Architecture through the registered predicates. The exchange
  separately identifies who sends and receives each communication.

- **What to retain when a participant is unresolved.**
  An unresolved participant leaves a supported role, its evidence, and a
  specific missing correspondence. A binding requires support for the
  counterpart.

- **When the interface inquiry can close.**
  The inquiry can close when the boundary, roles, and required bindings are
  supported. Authority, transport guarantees, and protocol behavior lie outside
  the interface account.

## Subject Naming

Name the offered service or information and the interface form, adding the
provider when it helps identify the boundary: “Policy evaluation interface” or
“Report service HTTP API.” A transport name or “External evaluator boundary”
alone leaves the offered meaning unclear. Keep the interface distinct from the
participant supplying it and the exchanges it carries.
