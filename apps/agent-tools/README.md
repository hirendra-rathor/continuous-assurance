# Agent Tools

Modeling agents use the `agent_tools` Python package and CLI to read source
files and Git changes, retrieve workflow guidance, and manage construction
and validation records.

| Source | Purpose |
| --- | --- |
| [src/agent_tools/cli.py](src/agent_tools/cli.py) | Shared command parser and JSON results for `ca modeler` and `agent-tools`. |
| [src/agent_tools/files.py](src/agent_tools/files.py) | Bounded text reads and shared inventory traversal. |
| [src/agent_tools/git_changes.py](src/agent_tools/git_changes.py) | Committed endpoint changes and explicitly requested history. |
| [src/agent_tools/git_before.py](src/agent_tools/git_before.py) | Batched baseline blob reads and explicit reasons text is unavailable. |
| [src/agent_tools/git_process.py](src/agent_tools/git_process.py) | Git subprocess controls and shared byte/time limits. |
| [src/agent_tools/paths.py](src/agent_tools/paths.py) | Rooted file access and record writing. |
| [src/agent_tools/construction/](src/agent_tools/construction/) | Workflow input, inventory, and record adapters. |
| [Inventory proposals](inventory-proposals.md) | Draft a source policy for review before inventory refresh. |
| [Workspace operations](workspace-operations.md) | Select source coverage, prepare a workspace and interpret its paths. |
| [Model lifecycle operations](model-lifecycle-operations.md) | Maintain source inventory, checkpoints, validation and completion records. |
| [tests/](tests/) | Operation, CLI, and contract checks. |

Use the [exchange requirements](../../contracts/agent-tools/design.md) for required
behavior, [operations.md](operations.md) for commands, and [AGENTS.md](AGENTS.md)
for development instructions. Use [guidance delivery](guidance-operations.md) to
resolve phase requirements and request missing context.
The [operation flow](operation-flow.mmd) shows how these commands support
source reads and construction records. The modeling agent makes the semantic
decisions in the workflow.

For committed source updates, use the [Git operations](operations.md#examine-committed-changes)
to compare endpoints and request bounded history or old text when needed. The
[change-evidence flow](../../contracts/agent-tools/git-change-flow.mmd) shows these
choices; ordinary target reads continue through the file reader.
