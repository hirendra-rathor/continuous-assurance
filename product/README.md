# Continuous Assurance Product Definition

Design Graph is the Continuous Assurance tool for exploring a software
system’s design through its assurance model. In the corpus contracts,
**Corpus Graph** names the modeled content and its relationships. This
directory defines what the toolkit must represent and what its users must
be able to learn from a repository.

## Decision Ownership

The [Domain and Architecture Map](design/domain-and-architecture-map.mmd) shows which
architectural capabilities support the product's intended outcomes. Read the governing
specifications in this order for a first introduction.

1. The [Product Requirements](product-requirements.md) define what users must be able to do with a source-backed model and how to judge a completed result.
2. The [Corpus Domain Specification](design/domain-specification.md) defines the vocabulary, claim ownership, authoring permissions, and integrity rules.
3. The [Corpus Architecture Specification](design/architecture-specification.md) assigns those responsibilities to the components that capture, compile, validate, and serve a model.

| When you need to understand | Governing document |
| --- | --- |
| The perspectives used to describe a software system and how claims refine one another | [Product philosophy](product-philosophy.md) |
| Who models, reviews, or implements a system and which decisions each role can make | [Personas](personas.md) |
| How modelers develop reusable methods, discover knowledge, and reconcile source evidence | [Modeling approach](design/modeling-approach-specification.md) |
| What a modeler must examine and record before reporting completion | [System model completion](../modelers/shared/system-model-completion.md) |
| Which releases govern a saved model and how to identify a publication | [Versioning specification](design/versioning-specification.md) |

Contributors use [AGENTS.md](AGENTS.md) for the required context when changing a decision.

## Artifact Placement

Product-wide domain and architecture specifications belong here. For component
requirements and operating procedures, follow the
[product documentation placement rules](../guidance/product-documentation.md#separate-navigation-development-instructions-and-operation).

Reusable engineering exchanges belong under [contracts/](../contracts/README.md).
Authored Assurance Corpus instances and operational projections belong outside
this product-definition directory. Development and decision-alignment rules
are in [AGENTS.md](AGENTS.md#keeping-design-and-implementation-aligned).

The compact modeler is available, while [detailed modeling](../modelers/detailed/README.md)
is reserved for future work informed by community feedback. Implemented modeler
packaging follows the approved
[package boundary](../REPOSITORY_LAYOUT.md#modeler-package-boundary)
and [package revision rules](design/versioning-specification.md#modeler-package-revisions).

## Component And Contract Navigation

| Concern | Detailed requirements |
| --- | --- |
| Personal and shared model storage, clone lookup, and private receipts | [Selected model workspace](../contracts/continuous-assurance/model-workspace.md) |
| Corpus and area capture | [Source capture](../src/continuous_assurance/corpus_sources/design.md) |
| Directory and Markdown layout interpretation | [Source layout reader](../src/continuous_assurance/source_layouts/design.md) |
| Metadata, graph, snapshot, and policy exchanges | [Corpus interfaces](../contracts/continuous-assurance/corpus-interfaces.md) |
| Modeler manifest and corpus package reference | [Modeler package contract](../contracts/continuous-assurance/modeler-package.md) |
| Descriptive software terminology | [Shared modeling vocabulary and usage](../modelers/shared/vocabulary/main.md) |
| Authored instance syntax | [Markdown convention](../contracts/continuous-assurance/corpus-markdown-convention.md) |
