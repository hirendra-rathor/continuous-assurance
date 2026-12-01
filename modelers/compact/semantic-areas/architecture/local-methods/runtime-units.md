# Runtime units

Use this method to answer: Where does an execution unit run, and which
participant responsibilities does it host?

## Information Needed

- **Prior accounts that help locate execution and placement evidence.**
  Completed State and Subsystem accounts of component execution, scheduled work,
  and configuration bindings that help locate execution and placement evidence.
- **Evidence of a candidate unit's launch, scheduling, creation, or embedding.**
  Source or executable configuration that launches, schedules, creates, or
  embeds a candidate unit. A function or worker name alone only locates a
  candidate.
- **Evidence connecting a unit to participant work for a hosting claim.**
  Creation, dispatch, or binding evidence connecting the unit to the participant
  work identified within the Architecture group, when a hosting claim is at issue.
- **Evidence of placement.**
  Launch, embedding, or deployment evidence for placement. Local creation can be
  observed even when deployment evidence is unavailable.

## Criteria for Identifying and Recording the Subject

- **Recognizing the unit that runs participant work.**
  Retain an execution unit when it identifies where participant work runs.
  A library entry point can warrant a unit when its caller supplies the
  execution. An inline callback shares that unit. If the library dispatches
  the callback to a worker, follow the dispatch to identify its execution unit.

- **When executions can share a subject or warrant separate units.**
  Occurrences can share one subject when a common execution and placement
  statement preserves their scope. Material differences in hosting or placement
  warrant separate units even for identical code. A family account can omit
  runtime occurrence identity.

- **Choosing the runtime kind, including for direct calls.**
  Select the [runtime kind](../semantic-model.md#architectureruntime-kind) from
  evidence of launch, scheduling or embedding. For direct calls, identify the
  existing unit that runs the work and who supplies it. An embedding Python
  process can host synchronous library calls from an application, command or
  test. Use a single family when the same description fits those occurrences.
  Record a gap when the caller’s kind cannot be established.

- **Locating the execution unit for timed work.**
  A timer indicates when work starts. Locate its execution unit separately.

- **Execution form, placement, and hosted work in the account.**
  The account identifies execution form, relevant placement or embedding, and
  hosted work. Describe supported container or host placement in
  `execution-environment`.

- **Connecting a runtime unit to participant work.**
  A hosting claim needs a binding between the unit and the hosted work.

- **What establishes runtime nesting.**
  `nested-in-runtime` needs evidence of execution containment beyond lexical
  nesting, a call, or shared source.

- **Evidence for placement in a system context.**
  Each `occurs-in-context` claim needs launch, embedding, or placement evidence
  for that setting. Hosted participants, runtime nesting, or a single available
  context cannot supply this evidence on their own.

- **Delegated placement and limits on placement claims.**
  When inspected source delegates placement to a caller or operator, the
  selection rule and its scope are a supported placement account, even without a
  fixed host. Unexamined or unavailable deployment evidence instead limits the
  claim. Absence or inapplicability warrants a prose account only when
  inspection or an applicability rule supports it.

- **When the runtime unit inquiry can close.**
  The inquiry can close when execution, placement, and retained hosting claims
  are supported. Further launch or binding detail matters only to an open
  hosting, placement, or identity question. Nearby supervision, shutdown,
  failure isolation, and recovery logic lie outside that scope.

## Subject Naming

Name the supported execution form, such as “Report worker process,” “Browser page
execution context,” or “Nightly reconciliation jobs.” Include the host or placement
when it distinguishes the unit. A static artifact name alone leaves its execution
role unclear.
