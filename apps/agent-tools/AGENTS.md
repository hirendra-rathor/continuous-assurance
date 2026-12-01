# AGENTS.md - apps/agent-tools/

Read the affected [exchange requirements](../../contracts/agent-tools/design.md)
and [operation](operations.md) before changing commands or result handling.
Construction adapters must preserve the owning workflow's eligibility and
semantic-coverage rules; deterministic tools do not make those judgments.

Run `make validate-agent-tools` for operation, CLI, and contract checks, then
complete the [repository delivery checkpoint](../../DEVELOPMENT.md#validation-checkpoints).
Tests use prepared temporary roots and must not modify the operator's records.
