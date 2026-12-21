# Agent Tools Contracts

These contracts cover bounded file reads, evidence from Git commits, shared
inventory, and fixed lifecycle records. The application is under
[apps/agent-tools/](../../apps/agent-tools/README.md).

| Entry | Purpose |
| --- | --- |
| [Design](design.md) | Guidance retrieval, file operations, inventory, and lifecycle behavior. |
| [Schemas](schemas/) | Machine-readable exchanges and retained record formats. |
| [Committed changes](design.md#committed-changes) | Compare Git revisions, inspect history, and read files from the baseline commit. |
| [Shared inventory](design.md#shared-inventory) | Shared eligibility, directory/glob selectors, and bounded membership queries. |
| [Model lifecycle](design.md#model-lifecycle-and-maintenance) | Fixed records, completion authority, and maintenance obligations. |
| [Validation diagnostics](design.md#validation-diagnostics) | Bounded reading of retained diagnostic evidence. |

The [lifecycle contract](../continuous-assurance/model-lifecycle.md) owns
the meaning of the shared records and the checks their readers perform.
Use [validation diagnostics](design.md#validation-diagnostics) to read a
historical report without rerunning checks or changing the saved evidence.
