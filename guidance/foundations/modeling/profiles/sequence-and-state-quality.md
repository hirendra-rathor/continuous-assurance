# Sequence And State Quality

Use this profile with `representation-quality` after selecting a sequence,
timeline, ordered list, or state machine. Apply only the subsection for each
independently reviewed representation kind carried by the artifact.

## Sequences And Timelines

A sequence or timeline `SHOULD` satisfy these checks:

- chronology, causality, dependency, and lifecycle transition are distinguished
  rather than treated as interchangeable forms of order;
- starting state, actor, action, trigger, condition, transition, outcome, and
  resulting state are explicit whenever omitting one could change the claim;
- the contract states whether ordering is observed, inferred, required,
  recommended, or presentation-only; and
- branches, loops, optional steps, and invalid transitions remain visible when
  they change the answer.

Do not flatten conditional behavior into a single linear path. If the artifact
is an unordered inventory or checklist, use a list or register instead of
assigning artificial sequence semantics. If parent/child classification or
controlled vocabulary is central, use a hierarchy or taxonomy. If intervention
and counterfactual reasoning carry the primary meaning, rerun representation fit
for a causal graph.

Do not encode an asynchronous event as a second ordinary successor of an
action in a control-flow view; that edge pattern makes an event look like an
alternative step. When actor interaction or event timing and a nontrivial
decision decomposition are independently load-bearing, use linked views: a
sequence or timeline for chronology and asynchronous events, and a decision
graph for classification and branch outcomes. A compact conditional block may
remain in a sequence when chronology is still the primary review surface and
the branch does not make event, action, and decision semantics ambiguous.

## State Machines

A state machine `SHOULD` satisfy these checks:

- every state has an observable or contract-defined membership criterion and is
  named from the modeled system rather than the documenting workflow;
- states intended to be exclusive do not overlap; when overlap is valid, the
  representation models the independent state dimensions explicitly;
- each transition identifies the trigger, actor or mechanism, guard, and
  resulting state whenever one of those distinctions can change validity or
  action;
- invalid or blocked transitions are explicit when they are part of a control
  or safety claim; and
- terminal, retry, error, and unknown states remain distinct when they have
  different review or routing consequences.

Do not model a simple chronology as a state machine merely because its events
have an order. If valid and invalid transitions are not part of the consumer's
decision surface, use a sequence or timeline.
