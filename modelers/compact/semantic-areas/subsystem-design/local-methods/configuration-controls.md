# Configuration controls

Use this method to answer: Which setting changes behavior, where is it used, and
within what examined scope?

## Information Needed

- **Where the implementation gets a candidate value**, for example from a CLI
  option, a function argument, a file, an environment variable, or composition
  code. A setting may be fixed at startup or supplied for one invocation.
- **Evidence of binding and use.**
  The code that carries the value to a consumer and the decision the consumer
  makes with it. A declaration alone cannot establish use.
- **Subjects for supported use and qualification claims.**
  Components and local capabilities identified within State and Subsystem.

## Criteria for Identifying and Recording the Subject

- **When a choice about in-scope work qualifies as a control.**
  Start with an in-scope component or local capability. A control lets a
  caller, operator, or composition code choose whether or how the work runs.
  Retain a choice when it helps a reader explain the behavior or trace its
  effect to a consumer. For a fetch command, `--record-id` identifies the
  record to read, while `--timeout` controls how long the client waits. Treat
  an observation, a computed value, or a constant as a setting only when its
  use shows that it supplies such a choice.

- **Equivalent bindings in the same scope.**
  Reuse one subject for bindings that supply the same choice in the same
  scope. A CLI option and an environment variable can supply the same timeout,
  and several components can consume it.

- **When to group or split settings.**
  Group settings only when the consumer interprets them together as one
  choice. If the client combines a timeout value and its unit into one wait
  duration, model that duration as one subject. A retry limit controls the
  number of attempts and warrants a separate subject even if the same client
  reads all three. Split settings when a combined account would obscure which
  behavior or consumers each setting affects.

- **The setting's meaning, behavioral effect, and consumers.**
  The account states the setting's meaning, the behavior it selects or
  qualifies, and the components or capabilities using it.

- **Evidence for each use or qualification claim.**
  Each `used-by-component` or `qualifies-capability` claim needs evidence from
  binding and use, with any condition needed to interpret the claim.

- **When to investigate value handling and what observed use can establish.**
  A specific identity or connection question determines whether effective value,
  defaults, precedence, overrides, conversion, validation, guards, or restart
  behavior need investigation. Observed use alone cannot establish safety or
  validation of every supplied value.

- **When the control inquiry can close.**
  The inquiry can close when meaning, use, and required connections are
  supported. A known ambiguity preventing a connection remains an explicit gap.

## Subject Naming

Name the setting or choice that changes behavior, such as “Report retention
period” or “Service publication selection.” Include the controlled subject and
scope when needed. Prefer the setting's meaning over an environment-variable
spelling, configuration filename, or an action such as “Configure retention.”
