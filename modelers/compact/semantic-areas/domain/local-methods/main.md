# Domain Local Methods

Recover the domain meaning that implemented work serves without assigning
implementation responsibilities.

## Working Basis

1. **Vocabulary for concepts and participant roles.** Read the
   [shared Domain glossary](../../../../shared/vocabulary/domain.md) and apply
   [Vocabulary Use](../../../../shared/vocabulary/main.md) before recognizing,
   describing, or reviewing concept forms and participant roles. Use the
   glossary to describe concepts and contributions. The Domain Semantic Model
   owns the closed participant roles.

2. **Participants and their intended outcomes.** Start with what State and
   Subsystem established about behavior and what Architecture assigned to the
   system and its collaborators. Given the kind of system and the setting in
   which it is used, infer who would use, maintain, operate, test or secure it
   and what each participant would want to accomplish or preserve. Keep the
   evidence for each interpretation. A supported deployment interface may
   establish that a host can be chosen while leaving the actual deployment
   unknown.

3. **Domain distinctions and level of abstraction.** Infer capabilities from the
   useful work the system makes possible and rules from behavior that constrains
   an intended outcome. Identify the concepts needed to express those
   distinctions. To check the level of abstraction, consider which part of a
   participant's expectation would change if the system used a different
   implementation. Keep a technology-specific distinction when it affects what
   that participant can do or rely on.

   For example, a service accepts a signed session using either its current key
   or a configured previous key, and discards values with an invalid signature.
   An Operator can rotate keys while preserving valid sessions. An AppSec
   engineer can rely on the integrity of the restored values. Removing support
   for previous keys affects the first intention even if every restored value
   still passes validation.

4. **How participants and rules relate to intentions.** Connect each participant
   to the outcome it needs and each supported rule to the intention it protects.
   The number of subjects and connections depends on what the evidence explains.

5. **Examples during construction and reconciliation.** During construction,
   form the initial Domain account from production evidence and supported
   prerequisite claims. Then skim the examples included by the
   [source eligibility policy](../../../methodology/main.md#source-eligibility-and-coverage-evidence)
   to see how the software is used. Use that pass to confirm the interpretation,
   revise it where usage reveals a mismatch, or add useful meanings and
   connections that were overlooked. The skim can discover questions; it does
   not require a named question before reading each example. Follow up in
   eligible production source when needed to establish an addition or resolve a
   discrepancy. Interpret application-specific example behavior as a use of the
   software without assigning that application's responsibilities to the
   production system. Reconciliation consults eligible examples only for its
   scoped consistency questions.

## Granularity and Investigation

Use the table below to select the method for the subject's Facet kind. Apply the
[discovery basis](../../discovery-and-review.md#subjects-and-occurrences) to
distinguish construction inputs from relationship targets. The invoking workflow
owns prerequisites, sequencing, and completion.

| Facet method | Apply the subject boundary | Bound the inquiry |
| --- | --- | --- |
| [Purpose and Scope](purpose-and-scope.md) | Separate purposes when a different beneficiary or outcome changes the scope. | Retain the organizing situation and boundary and connect its specific intentions; stop before reconstructing the full domain activity. |
| [Intentions](intentions.md) | Separate effects that need independent reference; neither a rule nor a successful execution is itself an intention. | State the useful effect and necessary scope; retain evidence without an inferential narrative or a failure survey. |
| [Concepts](domain-concepts.md) | Separate independently useful meanings even when their names coincide. Group different representations of the same meaning. | Explain the meaning and its direct foundations. Trace an instance or its lifetime only far enough to settle a defining distinction. |
| [Participants](domain-participants.md) | Group participants by their distinct contributions to the activity. | Retain the role, contribution, supported stakes in intentions, and relevant concepts without inferring authority. |
| [Required capabilities](required-capabilities.md) | Group local capabilities and entry points by domain outcome across paths; split outcomes that can vary independently. | Explain the useful ability and bounded result without reconstructing its full activity or algorithm. |
| [Rules](domain-rules.md) | Separate independently useful constraints, not every branch or threshold variant. | Support a bounded constraint and known exceptions without auditing enforcement or seeking bypasses. |
