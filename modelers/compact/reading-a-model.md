# Read a system model

A compact model describes one software system from six perspectives. Start with the question you
have. A request about an outage may begin with state or an interface. A request about the
purpose of a service may begin in Domain.

| Perspective | What to look for |
| --- | --- |
| Domain | The system's purpose, participants, capabilities, and rules. |
| Architecture | The participants responsible for that work, the surrounding systems, and the processes in which they run. |
| Subsystem Design | Components, the work they perform, and the settings that affect their behavior. |
| Subsystem Interfaces | Who provides and uses an interface, and what crosses it. |
| State Management | What information is retained, where it is represented, and who reads or changes it. |
| Verification | Which tests target a subject and where to inspect their assertions. |

Run `ca browse` from the modeled source directory to open its selected model in Design Explorer.
In the design graph, select a subject, open its article, and follow a named relationship to
another subject. The [area definitions](semantic-areas/README.md) explain the kinds of subjects
and relationships you encounter.

An assistant connected through the
[Corpus MCP Server](../../contracts/continuous-assurance/corpus-mcp.md) can use
`corpus_snapshot` to identify the available perspectives and `corpus_status` to inspect model
progress and source currency. Search for the user's own terms, read a matching Facet or Aspect,
and follow the claims that help answer the question. Keep the returned snapshot identity with
paged queries and check any reported limits.

For example, to find what happens when a job fails, start with its stored state. Follow the
claim to the component that writes it and inspect the cited code for the failure condition.
Verification may lead to a relevant test. Read its assertions before saying what it checks. If
the model is incomplete or the checkout has moved, identify which conclusions came from the
saved model and which you verified in source.
