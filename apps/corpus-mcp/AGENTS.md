# AGENTS.md - apps/corpus-mcp/

Read [design/main.md](design/main.md) and the affected exchange contracts before
changing the server. Read [stdio-operations.md](stdio-operations.md) for workspace
client usage and [operations.md](operations.md) for querying behavior.

## Validation

- `make validate-corpus-mcp` selects runtime and MCP tests across their
  layers, including real compiler/Rego fixtures and stdio process checks.
  Prepare OPA and the installed Python dependencies through the
  [development guide](../../DEVELOPMENT.md#prepare-the-environment).
- `make validate-corpus-mcp-integration` runs the stdio process checks:
  recorded lifecycle preparation, retained queries, startup rejection, EOF,
  process isolation, and snapshot and cursor ownership.
- Existing compiler, runtime lifecycle, and Design Explorer adapter suites retain
  their coverage. Installed-package checks reuse the existing wheel build;
  fresh-process packaging checks qualify import boundaries.

Complete the [repository checkpoints](../../DEVELOPMENT.md#validation-checkpoints)
for delivery; their consumer selection includes affected application and
packaging checks beyond the component target.
