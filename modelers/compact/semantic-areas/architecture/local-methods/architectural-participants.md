# Architectural participants

Use this method to answer: Which logical participant performs the
responsibility, and where can its realization be investigated?

## Information Needed

- **Prior accounts that support a logical responsibility.**
  Completed State and Subsystem accounts of components, offered work, state
  responsibilities, and interface roles that support a logical responsibility.
- **Work assignment and responsibility boundary.** The assignment of work and
  the independently meaningful boundary through which that responsibility is
  exposed.
- **The source units that realize the responsibility.** Composition roots,
  registrations, calls, and handlers may each supply part of the evidence.
- **Evidence for an external collaborator whose implementation is unavailable.**
  Inspected interactions or bindings for that external collaborator.

## Criteria for Identifying and Recording the Subject

- **When a responsibility warrants its own participant.**
  A participant has a coherent logical responsibility that consumers need to
  identify independently. Separately assigned responsibilities warrant separate
  subjects when combining them would hide their scope or correspondence. Modules
  and runtime units can realize several participants or jointly realize one. The
  presence of a helper, storage object, or shared host alone is insufficient.

- **When components realize one participant.**
  Collaborating components form one participant when their work, state, or
  exchanges support one independently meaningful responsibility. Its account
  explains what they accomplish together. A single component may carry such an
  assignment. Calling a separately responsible service leaves its responsibility
  with that service.

- **Forming and checking proposed responsibility boundaries.**
  Start by grouping examined components and their local capabilities around
  the responsibility they fulfill together. Follow interfaces and exchanges
  crossing the proposed groups to check where one party's work ends and the
  other's begins. The existing endpoint bindings and exchanges can explain
  architectural collaboration.

- **Identifying external dependencies and consumers.**
  Follow interfaces and exchanges outward across the proposed responsibility
  boundaries to identify dependencies whose contributions explain a system
  capability. For consumers, look for who initiates use of an API, command,
  test facility or other entry point and for what independent
  purpose. An imported package or available entry point alone establishes
  neither a separate responsibility nor an actual caller identity.

- **Classifying the participant in each supported setting.**
  Record the supported [classifications](../semantic-model.md#architectureparticipant-classification).
  Ask whose purpose drives the work and what the system relies on the
  participant to supply. Name that contribution in the role description.

  A host that invokes an application to serve incoming requests supplies the
  serving environment. A command-line user choosing a command for an independent
  goal consumes the system. A rendering engine may call the system’s loader while
  providing the requested rendering service.
  Record both external values for one participant only when distinct
  interactions support both. Explain the setting for each classification in
  `scope` and the relevant context claim. Internal and external responsibilities
  require different boundaries to apply to the same participant.

- **Evidence for membership and gaps in component correspondence.**
  Use responsibility evidence to decide membership. A missing component link
  can reflect an external participant or incomplete coverage. Inspect the
  mapping of an internal participant and qualify missing correspondence. If
  membership itself remains unsupported, keep that question in the
  construction record until a classification can be justified.

- **Resolving ambiguous aliases.**
  Responsibility and scope resolve an ambiguous alias. Only spellings relevant
  to that ambiguity need comparison.

- **Unavailable upstream identities and deliberate exclusions.**
  An unavailable upstream identity leaves the supported local role and a
  mapping gap. A known identity deliberately outside subject scope receives an
  explained exclusion, and its unrepresented correspondence stays unauthored.

- **Context participation claims for each supported setting.**
  Each supported setting has a `participates-in-context` claim identifying the
  participant's internal or external role there. A single context still requires
  examination and membership evidence. Different settings may support different
  roles for one participant.

- **Evidence for capability allocation, role correspondence, and containment.**
  Capability allocation, domain-role correspondence, and participant containment
  each need evidence for the strength claimed. Source nesting or a call alone
  establishes neither logical containment nor transfer of responsibility to the
  caller.

- **When the participant inquiry can close.**
  The inquiry can close when the role, scope, principal source correspondence,
  and required connections are supported. A helper inventory, component
  internals, or authority paths add nothing unless they settle that inquiry.

## Subject Naming

Use a noun phrase naming the software participant or responsible role, such as
“Report assembler” rather than “Report assembly.” Choose role words such as
“client,” “coordinator,” “library,” or “toolset” to match the supported
responsibility without inventing a service or process boundary or adding a
generic “manager” suffix to every activity.
