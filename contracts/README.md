# Contracts

Each child directory is one reusable artifact or Workflow representation
Contract with its applicable schemas, controlled vocabularies, examples, and
rationale co-located. Use [AGENTS.md](AGENTS.md) for contract authoring and
maintenance instructions.

| Contract | Entry point |
| --- | --- |
| Corpus Markdown, Semantic Area packages, shared exchanges, and authoring guides | [Continuous Assurance](continuous-assurance/README.md) |
| Installed CLI prerequisite reports consumed by the modeling skill | [Modeler doctor](cli/schemas/modeler-doctor.schema.yaml) |
| Published-candidate requests, environment plans, and installation evidence | [Release qualification](release-qualification/README.md) |
| Bounded file operations and construction records | [Agent Tools](agent-tools/README.md) |
| Workflow source selectors and terminal authoring-run outcomes | [Workflow Contracts](workflows/README.md) |

The retained Workflow schemas depend on the knowledge-metadata contracts for
lifecycle statuses and source classification, which are absent from this
repository. Both schemas are outside the locally closed schema validation
surface described in the [development guide](../DEVELOPMENT.md). Their presence
does not establish an executable source-selection workflow.
