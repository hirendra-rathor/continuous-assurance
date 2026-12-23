# Graph Access Design

Use these views to review how a captured snapshot becomes bounded consumer
answers and which tests establish the boundary.

| Review lens | Why it matters | Diagrams |
| --- | --- | --- |
| Component flow | Locate snapshot indexing, file evidence uses, prepared Markdown extents, query reuse, and pagination. | [Query execution](query-execution.mmd) |
| Verification | Check capture fidelity, Unicode paging, scope isolation, and shared/MCP agreement at their owning layers. | [Verification](verification.mmd) |

These diagrams depict the current implementation under the
[component requirements](main.md) and
[query exchange](../../../../contracts/continuous-assurance/corpus-interfaces.md#graph-query-exchange).
The [operating guide](../../../../docs/api/query-a-design-graph.md) shows consumer calls.
