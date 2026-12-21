# Corpus MCP Server

The Corpus MCP Server lets an assistant open registered models over one
stdio connection. The `corpus_mcp` package uses the shared workspace
reader and Graph Access to serve readable content and report source and coverage
limits, including for an incomplete or stale model.

## Source Layout

Paths below are relative to the repository root. The application uses the
shared distribution and lockfile.

```text
src/continuous_assurance/corpus_runtime/      # workspace reader and retained handles
apps/corpus-mcp/
├── AGENTS.md, stdio-operations.md, operations.md
├── design/{main.md,packages.mmd,stdio-lifecycle.mmd,mcp-projection.mmd}
├── src/corpus_mcp/
│   ├── stdio.py, session_mcp.py, sessions.py # connection and workspace selection
│   ├── workspace.py, queries.py              # retained capture and queries
│   ├── mcp.py, mcp_contracts.py               # MCP dispatch and schemas
│   ├── mcp_guidance.py                       # live graph tool description
│   ├── mcp_projection.py, mcp_knowledge.py
│   └── registry_presentation.py, search_presentation.py
└── tests/                                   # adapter and stdio qualification
tests/integration/runtime/                        # shared reader and lifecycle tests
contracts/continuous-assurance/              # MCP and snapshot exchanges
```

## Review And Operation

| Review concern | Reference |
| --- | --- |
| Responsibilities and snapshot requirements | [Normative design](design/main.md) |
| Python dependencies and process boundary | [Package diagram](design/packages.mmd) |
| Startup, rejection, and shutdown | [Stdio lifecycle](design/stdio-lifecycle.mmd) |
| Snapshot metadata and response projection | [MCP projection diagram](design/mcp-projection.mmd) |
| MCP payloads | [Exchange contract](../../contracts/continuous-assurance/corpus-mcp.md) |
| Setup for Codex and Claude Code | [Workspace operating procedure](stdio-operations.md) |
| Discovery, reading, and evidence | [Querying guide](operations.md) |

The package diagram uses solid arrows for code dependencies and a dotted arrow
for the client's process launch and MCP exchange. Development checks are routed
through [AGENTS.md](AGENTS.md).
