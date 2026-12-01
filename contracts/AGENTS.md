# AGENTS.md - contracts/

Read `README.md` first. Each child directory is one reusable artifact or
Workflow representation Contract with its applicable schemas, controlled
vocabularies, examples, and rationale co-located.

The taxonomy-specific placement rules below apply only when a task explicitly
introduces that subtree; it is not present in this repository.

- Keep executable JSON Schemas under `schemas/` and first-class controlled
  values under `vocabularies/`.
- Name a current consumer before expanding a Contract, and keep its vocabulary
  no broader than that consumer can exercise and review.
- Identify core schemas with
  `https://hirendra-rathor.github.io/continuous-assurance/schema/<resource>` and other
  packages with
  `https://hirendra-rathor.github.io/continuous-assurance/schema/<package>/<resource>`.
  Use those canonical IDs in cross-schema `$ref` values and YAML `schema`
  declarations. The core package name appears only once in its URI. These
  semantic, extensionless URIs omit the physical `contracts/`, `taxonomy/`,
  and `schemas/` directories and the `.schema.yaml` suffix.
- Keep each `<package>/<resource>` pair unique within Continuous Assurance.
  `src/continuous_assurance/contract_validation/schema_uris.py` supplies the core package for a single resource segment
  and resolves each pair against the generic Contract and Taxonomy candidate
  paths, requiring exactly one match. Do not add per-schema aliases or duplicate
  schemas under `taxonomy/`.
- Keep reusable domain classifications and their validating schemas under
  `taxonomy/domain/`; do not duplicate them inside a representation Contract.
- Keep source-backed FactGraph content, ScenarioGraph answers, and study-local
  Design instances outside this directory.
- Use the focused validator for the affected Contract during development and
  complete the [repository delivery checkpoint](../DEVELOPMENT.md#validation-checkpoints)
  before handoff. `make validate-schemas` checks schema documents and embedded
  examples. `make validate-contract` exercises the shared corpus contracts;
  `make validate-agent-tools` exercises the `contracts/agent-tools/` schemas
  through the tests in `apps/agent-tools/tests/`.
  Follow the shared validation rules for reusing results and overlapping checks.
