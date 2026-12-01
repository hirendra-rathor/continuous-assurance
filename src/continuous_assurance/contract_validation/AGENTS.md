# AGENTS.md - src/continuous_assurance/contract_validation/

Read [design.md](design.md) and the affected exchange before changing schema
validation, repository checks, corpus checks, or policy execution.

## Check Placement

Place a check in `repository/` when it validates reusable definitions or
supporting assets maintained here. Place it in `corpus/` when it validates
modeled knowledge against those definitions and assets. The implementation
language and input format do not determine placement.

## Selecting Tests

Use the [shared test guide](../../../tests/README.md) to locate the layer and
owner that exercise the change. Run these selections from the repository root.

| Subject | Command |
| --- | --- |
| Shared schema engine, including resource reuse and diagnostic ordering | `uv run --locked pytest tests/component/schemas/test_schemas.py` |
| Declared exchanges, diagnostic catalogs, and compatibility rules | `uv run --locked pytest -m contract` |
| Area packages, maintained profiles, and policy bindings | `uv run --locked pytest -m scope_areas` |
| Corpus integrity checks and real Python/OPA cooperation | `uv run --locked pytest -m scope_integrity` |

Shared corpus and policy fixtures are registered in `tests/conftest.py`.
The compiler integration suite uses disposable Git repositories with maintained
schemas and example area resources.

Maintained area documents are discovered under `modelers/compact/semantic-areas/`.
Shared representation features that compact modeling does not use are exercised
by bounded contract examples and independent fixtures.

OPA is required for tests that compile or evaluate Rego. Use the prepared
environment and complete the [repository validation checkpoint](../../../DEVELOPMENT.md#validation-checkpoints)
before handoff. The focused contract target selects the components listed in the
[development guide](../../../DEVELOPMENT.md#focused-development-checks). Branch
validation includes affected consumers such as snapshot queries and public commands.
