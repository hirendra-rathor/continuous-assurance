# Rules

Use this method to answer: What rule holds or is inferred, for which subjects
and conditions?

## Information Needed

- **Prior accounts relevant to a constraint.**
  Completed Architecture accounts of responsibilities and boundaries, together
  with State and Subsystem accounts of behavior, state use, exchanges, and
  controls relevant to a candidate constraint.
- **Behavior that exhibits the constraint.**
  The validation, calculation, selection, or mutation that exhibits a bounded
  constraint, its premises, and the subjects involved. A validator name or
  unexplained constant alone is insufficient.
- **When additional paths matter.**
  Additional paths needed to settle that proposition or a required connection,
  including any contradiction or bypass encountered.
- **Domain subjects for protection and applicability claims.**
  Intentions and applicable subjects identified within the Domain group for
  supported protection and applicability claims.

## Criteria for Identifying and Recording the Subject

- **What constitutes a domain constraint.**
  A rule states a bounded constraint on meaningful domain subjects, results, or
  applicability. Its account identifies the subject, applicability, and any
  inferred obligation. An implementation mechanism and the intention a rule
  protects have separate meanings. A consequence belongs in the account only
  when it is part of the constraint. An operation can enforce a rule by
  constructing only permitted results, even without a rejection branch.

- **Source-supported obligations and prohibitions.**
  Start from behavior related to an inferred intention. Identify the
  condition that limits which results the system will accept, preserve or
  produce. In both the title and `rule-statement`, use **MUST** for an obligation
  and **MUST NOT** for a prohibition. State the conditions that support
  that strength. Keep a recommendation in explanatory prose. For example, a desk
  that rejects a duplicate submission before changing the stored destination
  supports “Within one request book, the desk MUST reject a duplicate ID
  without changing its original destination.” The observed rejection is evidence
  for the rule. The modal states the expected behavior without conferring Human
  approval. Use the scope field for known conditions and exceptions.

- **When a default determines a domain outcome.**
  “By default” qualifies a domain constraint when the absence of an override
  determines a domain outcome. For example, an invoice uses the account's
  currency unless the customer selects another. The setting's default value
  and override order belong with its configuration control.

- **When to split or combine rules.**
  Constraints on independently meaningful subjects or behavior warrant separate
  rules even within one branch. Branch or threshold variants alone need no
  split. Several enforcement points may support one rule, and shared code can
  implement separate rules.

- **Exceptions, contradictions, and missing premises.**
  A known exception stays beside its claim. A contradiction or observed bypass
  calls for narrowing, qualifying, or revising the proposition. If the evidence
  shows one operation rejecting an input, the statement names the operation
  and input. A broader restriction needs its own evidence. A missing premise
  that prevents a conclusion remains a gap.

- **Protection and applicability claims.**
  `protects-intent` identifies the specific desired effect a rule protects. An
  `applies-to` claim about a purpose needs a distinct applicability meaning,
  such as a restriction that applies throughout the activity in scope. Having one purpose
  neither replaces specific intention links nor justifies duplicating them.

- **When the rule inquiry can close.**
  The inquiry can close after the premises of the bounded rule have been checked
  and required correspondences accounted for. A search for every exception or
  enforcement path, a risk analysis, and reconstruction of unrelated detail or a
  complete policy system exceed that scope.

## Subject Naming

1. **Eligibility that depends on a participant.** When eligibility depends on a
   participant, name what the system requires of that role. For example, “The
   desk MUST require the submitter’s authorization before withdrawing a pending
   request.”

2. **What the title's proposition needs.** Retain the subject and any condition
   or exception needed for the title's proposition to hold. A topic such as
   “Withdrawal policy” leaves the proposition unstated; supporting detail and
   enforcement limits remain in the account.
