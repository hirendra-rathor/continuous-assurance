# Local capabilities

Use this method to answer: What work can a consumer request, and where is that
work implemented?

## Information Needed

- **The request and evidence for the proposed result.**
  The consumer's request and the operations, return values, emitted information,
  or visible changes supporting the proposed result.
- **Dispatch or delegation evidence when the entry alone cannot establish the
  result.** Unavailable implementation limits what can be said about realization
  even when the offered boundary is known.
- **Subjects for the proposed connections.**
  Components, state, exchanges, and controls identified within State and
  Subsystem, including the requesting component when its role has been examined.

## Criteria for Identifying and Recording the Subject

- **When offered work qualifies as a capability.**
  A capability offers independently useful work to a consumer through direct
  invocation, dispatch, or scheduling. Several entries can offer the same work.
  A helper warrants its own capability only when it offers independently useful
  work. A call alone cannot give the caller every capability of its callees.

- **When to split a capability and when to qualify it.**
  A split requires independently useful work or an endpoint a reader needs to
  distinguish. Conditions and configuration variants can share a capability. The
  modeler retains a short qualification when it distinguishes endpoints, changes
  meaning, or limits a connection. A later investigator selects the suitable
  path for their task without a catalogue of every setup, flag, and rejected
  input.

- **Describing the offered work and its supported result.**
  Open `capability` with what the offering component enables its caller to
  accomplish. Name the useful result or effect in terms the caller would
  recognize. Add a choice such as receiving completed text or consuming a
  stream when it changes how the caller can use the result.
  Ground the purpose in observed use while Domain correspondence is pending.
  State the scope needed to distinguish them. Acceptance or scheduling can be
  supported even when completion is unknown.

- **Implementation mapping and its limits.**
  Use `implementation-mapping` for the entry, internal calls and delegated
  responsibilities. Dispatch to an unexamined implementation leaves a partial
  mapping.

- **Known consumers and unresolved callers.**
  An identified consumer belongs in the account. A reference to an examined
  requesting component makes its collaboration visible. An unresolved caller
  stays a gap.

- **The local capability's supported domain contribution.**
  Capability description owns `contributes-to-required-capability` for that
  contribution.

- **Examined state use and any supported coordination.**
  Capability description owns `uses-state` for examined state use. When there
  is evidence of coordination, each capability's `uses-state` context
  identifies its change or observation and the conditions linking them. Shared
  access alone cannot establish coordination.

- **Which component offers the work.**
  Use the [component method](components.md#criteria-for-identifying-and-recording-the-subject)
  for `offers-capability`.

- **The capability's contribution to an exchange.**
  Capability description owns `participates-in-exchange` for its communication
  contribution. Forwarding, producing, and receiving information support
  different claims and do not by themselves establish full exchange
  implementation.

- **When capability elaboration can stop.**
  Elaboration can stop when offered work, basic result, and principal source
  correspondence are supported. All required relationships still need
  examination and completion. Algorithms, transition paths, and protocol
  realization exceed the scope needed to describe the capability.

## Subject Naming

Use a verb and its object to name the offered work, such as “Compile and check a
model.” Include the bounded result when it distinguishes the capability, as in
“Submit a report for processing.” Name what the operation can perform without
implying successful validation or eventual completion beyond its supported result.
