# Required capabilities

Use this method to answer: Which domain ability supports an outcome, and what
does it contribute?

## Information Needed

- **Prior accounts of work that contributes to an outcome.**
  Completed Architecture accounts of responsibilities and boundaries, together
  with State and Subsystem accounts of local capabilities, interfaces, exchanges,
  and state use that contribute to a useful domain outcome.
- **Evidence of what the participant can do.**
  Entry points, delegation, and use of the result that establish what the
  participant can do. An entry point may only initiate work.
- **Supported connections to intentions and concepts.**
  Intentions and concepts identified within the Domain group with supported
  correspondences to the ability.

## Criteria for Identifying and Recording the Subject

- **The boundary of a domain ability.**
  Infer the capability from the useful work the modeled system offers in its
  domain. Identify what the participant supplies and the system's contribution
  to the result, including work delegated through a supported interface.
  Work across components or paths can form one ability. One entry may expose
  distinct abilities when
  their outcomes need independent reference. An applicability variant alone
  needs no separate subject.

- **When a participant uses the capability.**
  For a participant that uses this capability, identify the goal for which it
  needs the outcome. Record the need at the [participant](domain-participants.md).

- **When a storage operation or helper call qualifies.**
  A storage operation or helper call qualifies only when it is itself useful at
  domain level. Technical visibility alone cannot establish necessity.
  Comparison turns on subject, meaning, and basic outcome rather than signatures
  or shared callees.

- **The action and its expected result.**
  In `capability`, name the participant who requests or performs the action
  and the subject or input it acts on. In `expected-result`, describe what
  changes or becomes available and who receives it. Include different result
  forms or conditions when they change the outcome or a retained connection.
  Evidence locates implementation names. They belong in the account only when
  domain meaning depends on them.

- **What the observed result supports.**
  An observed available result and the inference that the activity needs it are
  distinct conclusions. When inspection establishes only initiation, the account
  ends there. A supported contribution to an intention or correspondence with a
  concept extends only to the examined scope. Contribution alone cannot
  guarantee the whole intention.

- **When the capability inquiry can close.**
  The inquiry can close when the ability, basic outcome, and required
  connections are supported. Enumerating rejection and precondition cases,
  synthesizing every missing upstream intention, and reconstructing a complete
  activity flow or algorithm exceed that scope.

## Subject Naming

1. **The action and its object.** Use a verb and its object to name useful
   domain work, such as “Read account history.”

2. **Details that distinguish the ability.** Include a result or condition when
   it distinguishes the ability. Avoid modifiers that merely restate the
   object's normal meaning, and leave the implementing component or checking
   mechanism to its owning account.
