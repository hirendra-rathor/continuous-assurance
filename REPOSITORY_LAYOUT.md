# Repository Layout

This repository separates reusable Continuous Assurance product foundations
from assurance data produced for a particular source repository. The engine
repository owns reusable instructions, contracts, workflows, and supporting
tooling. Operators keep generated or curated assurance results in storage
whose access controls are appropriate for the analyzed source.

## Ownership

Place workflow-development methods and reusable instructions for building modelers under
[Modeler Factory](modeler-factory/README.md). A modeler package owns the methods, area
definitions and workflows that create or maintain models. Shared representation and exchange
contracts belong under `contracts/`. Keep source-specific model data in the
selected model directory and evaluation runs in their owning evidence store.

## Modeler Package Boundary

The released engine layout is:

```text
modelers/
  shared/                          # Runtime rules shared across packages.
  compact/                         # Available modeler package.
    modeler.yaml
    main.md
    AGENTS.md
    methodology/
    semantic-areas/
    workflows/
    reading-a-model.md
    qualification/
  detailed/                        # Future modeler reservation.
    README.md
```

An implemented package owns its entrypoint and routing instructions, methodology, Semantic
Area releases, modeling workflows, bounded examples, and qualification material.
Area-local models, profiles, templates, methods, explanations, and policies stay
together inside their area package. Package metadata follows the
[modeler package contract](contracts/continuous-assurance/modeler-package.md).

The detailed reservation has no package manifest, Semantic Areas, or executable
workflow. Recognizing its identity does not make a package available.

Each modeler distribution includes the shared resources required for independent
use. Repository-level routing must allow each package to load on its own.

## Directory guide

| Path | Ownership |
| --- | --- |
| `.claude-plugin/marketplace.json` | The public GitHub marketplace used by Claude Code and Codex. It lists the skills-only Continuous Assurance plugin. |
| `plugins/continuous-assurance/` | The plugin manifests, README, license, and the Design Proposal and Explore Design skills. See the [public installation guide](README.md#install-and-update-the-skills). |
| `distribution/` | The [Python package description](distribution/python-package-description.md), build constraints and pinned OPA release used to build toolkit wheels. |
| `plugins/continuous-assurance-mcp/skills/` | The four graph-enabled skills shipped with the Python distribution and exported by the CLI for Codex and Claude Code. See the [installation guides](docs/README.md#11-set-up-the-toolkit). |
| `.codex/` | Locked cloud-environment setup for the retained Python, Node, Mermaid, and browser tooling. |
| `guidance/` | Shared workflow foundations, preferences, representation-quality profiles, and repository context guidance. |
| `contracts/continuous-assurance/` | Corpus Markdown and exchange contracts, Semantic Area manifests and illustrative packages, diagnostics, and browser reading-response contracts. |
| `contracts/workflows/` | Reusable Workflow representation Contracts retained for future consumers. |
| `modelers/shared/` | Completion rules, [modeling vocabulary](modelers/shared/vocabulary/main.md), and other runtime instructions deliberately shared by modeler packages. |
| `modelers/compact/` | Compact area contracts, construction, reconciliation, maintenance, and review workflows, local methods, and a guide to reading the model. |
| `modelers/detailed/` | README describing future detailed modeling and community-guided development. |
| `modeler-factory/` | Modeler development procedures, factory guidance, and the reusable instruction-capture workflow. |
| `evaluations/` | Shared workflow evaluation procedures and evidence conventions. Source-specific run evidence remains outside this repository. |
| `docs/` | The [task index](docs/README.md) links to operator guides in `user/`, programming interfaces in `api/` and application procedures beside their services. Development and release guides live in `maintainers/`. |
| `src/continuous_assurance/` | Shared corpus services, including source capture, compilation, integrity, and contract validation. |
| `apps/` | Applications built on the shared core, each with its own source package, assets, tests, and application documentation. |
| `apps/agent-tools/` | Agent-facing file operations and workflow-specific command adapters, packaged as `agent_tools`; reusable operations are independent of CLI or future service transports. |
| `src/continuous_assurance/yaml_loader.py`, `tools/repository_paths.py` | The shared runtime owns YAML loading. Repository tools own checkout-specific path operations. |
| `src/continuous_assurance/_tools/` | Runtime prerequisite checks, skill package operations, and shared `visualizers/core/`, `graph/`, and `mermaid/` foundations. Checkout bootstrap and skill command adapters remain under `tools/`. |
| `apps/design-explorer/` | Design Explorer, packaged as `continuous_assurance_design_explorer`, with Model definitions and a browser over one selected model. |
| `apps/corpus-mcp/` | Corpus MCP Server, packaged as `corpus_mcp`, serving workspace captures over the assistant’s stdio connection. |
| `product/` | Product philosophy, personas, and requirements for reconstructing a software system's design from source. Domain and architecture specifications are in `product/design/`. |
| [`tests/`](tests/README.md) | Shared-service and repository tests grouped by test kind. Each application owns its suite under `apps/<application>/tests/`. |
| `.github/workflows/` | [Linux CI](.github/workflows/validate-changes.yml) validates pull requests and pushes to `main`. [Platform checks](.github/workflows/test-platforms-nightly.yml) run nightly and on demand. Maintainers can [release the skills-only plugin](docs/maintainers/test-and-release-standalone-plugin.md#review-and-publish-a-github-release), [build and release the Python package](distribution/python-release.md), and [qualify published wheels](tools/release_qualification/operations.md#run-the-manual-github-workflow). |

The [context and impact procedure](guidance/context-and-impact.md)
uses existing area manifests for whole-area dependency navigation and ordinary
code and contract discovery for other consumers.

## Assurance data boundary

This repository does not own populated source corpora, system-specific semantic
models, studies, cases, run records, or generated assurance publications for
the repositories that Continuous Assurance analyzes. The
[selected model workspace contract](contracts/continuous-assurance/model-workspace.md)
places personal models in the user's CA home and shared models in a separately
prepared repository. Operators decide how to publish models and other evidence.

## Application boundary

Design Explorer reads one selected model. Its Model definitions section displays the
installed Semantic Area definitions independently of a model. The wheel contains the supported
application.

The Workflow schemas under `contracts/workflows/` depend on knowledge-metadata schemas outside this repository. The [schema validation guide](DEVELOPMENT.md#focused-development-checks) identifies the locally validated contracts.
