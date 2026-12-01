# Architecture Glossary

Use these terms to describe logical responsibilities and collaborations. A role
does not prescribe a process, package, service, or separate participant. Several
roles can apply to one participant when each explains supported behavior.

For a participant that checks constraints, use Validator from the
[component vocabulary](subsystem-design.md).

Apply [Vocabulary Use](main.md) when discovering, describing, or reviewing
these subjects. The entries supply open descriptive vocabulary; the selected
Semantic Model and Representation Profile govern the retained account.

| Term | Meaning and recognition |
| --- | --- |
| Adapter | Translates representations or calling conventions between participants. A call that forwards compatible arguments without translation is insufficient. |
| Facade | Offers a cohesive entry point over collaborating capabilities. Simplifying access is its defining purpose; translation is a separate possible role. |
| Proxy | Intermediates access to a target while forwarding its interactions. Optional rewriting can add an adapter role; proxying alone does not establish caching or access control. |
| Router or dispatcher | Selects the recipient or operation for incoming work using a routing rule. Selection differs from performing the selected operation. |
| Request handler | Performs the operation assigned to an incoming request and supplies its result or continuation. Its responsibilities can include calling other participants. |
| Coordinator | Arranges collaborating contributions and their order or completion. Coordination alone grants neither decision authority nor ownership of collaborators' resources or delegated mechanisms. |
| Reconciler | Examines desired and observed conditions and initiates work to reduce a relevant difference. The label does not establish convergence under every failure condition. |
| Scheduler | Selects eligible work or a placement according to ordering, capacity, or suitability rules. Dispatch and successful execution remain separate. |
| Plugin host | Invokes externally supplied extensions through defined hooks and controls their ordering, context, or lifecycle. Merely loading a module is insufficient. |
| Worker | Performs assigned work within an execution arrangement, often under a coordinator. A thread is evidence of placement, not by itself a worker responsibility. |
| Execution engine | Carries out a supplied program or executable representation according to its semantics. Interpreters are a more specific form. |
