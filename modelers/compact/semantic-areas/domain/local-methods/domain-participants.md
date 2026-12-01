# Participants

Use this method to answer: Who participates in the activity and what does
each participant contribute?

## Information Needed

- **Prior accounts of responsibilities and supported use.**
  Completed Architecture accounts of responsibilities and system boundaries,
  together with the State and Subsystem evidence of supported use, operations,
  implementation choices and controls.
- **Evidence for a participant’s stake.**
  A concrete property a person or agent would want from this system and the
  interaction or responsibility that supports that inference. A replaceable
  storage interface can support an architect's interest in changing
  persistence independently of request handling.
- **Domain subjects for the participant’s claims.**
  Related Domain intentions, capabilities and concepts for the participant's
  stake, contribution and concern claims.

## Criteria for Identifying and Recording the Subject

- **Choosing the role for the activity.**
  Select one [participant role](../semantic-model.md#domainparticipant-role)
  for `role-kind` according to the activity and system boundary. An application
  author building on a framework is an End user. The same person acts as a
  System implementer when changing the framework itself, or as an Operator
  when provisioning its operating environment.

- **Overall responsibility and specific contribution.**
  Open `role` with the participant’s overall responsibility toward the modeled
  system. A particular trust decision or other mechanism may support that
  inference. In `contribution`, name the specific work, information or
  outcome the participant supplies, uses, changes or expects to preserve.
  Several people or agents can enact the same role. A supported
  stake establishes neither a job title nor authority over the outcome.

- **The role behind an intermediary.**
  Follow intermediaries back to the role whose purpose explains the activity.
  A library, adapter or framework performing its assigned work supplies
  Architecture evidence. The system's own useful work belongs in its capabilities.

- **Stakes, concept interactions, and capability needs.**
  Connect each supported stake to its intention with `has-stake-in-intention`.
  Use `is-concerned-with-concept` for a meaningful interaction with a concept
  and `requires-capability` when the role needs an ability from the system.
  Identify the goal that depends on the ability. Supplying information to
  an operation alone does not establish that the participant needs it.

- **Supported roles and unresolved distinctions.**
  Retain roles for which the evidence supports a specific stake. If none of
  the declared kinds fits a material contribution, record that distinction in
  the handoff for method review. Keep an unresolved origin or correspondence
  qualified at the subject it affects.

## Subject Naming

1. **A name for the responsibility.** Give the Facet a system-specific name that
   identifies the responsibility. A claimant and an approver can be distinct End
   users when their actions or authority differ.

2. **When the role kind suffices.** Use the role kind as the title when it
   identifies the participant without further qualification.
