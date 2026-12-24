# Corpus Toolchain Packages

These packages implement source capture, Markdown normalization, declaration
decoding, compilation, integrity validation, snapshot retention, and graph queries.

## Where to change behavior

| Contributor task | Start here |
| --- | --- |
| Change an installed command | [cli](cli/) parses arguments and presents results. Design Explorer, Corpus MCP and Agent Tools own their application operations under `apps/`. |
| Prepare a workspace or start modeling | `model_workspace.prepare_workspace` validates the binding and creates missing metadata. Agent Tools [begins construction](../../apps/agent-tools/src/agent_tools/model_lifecycle/construction.py) and owns attempt and record writes. [model_lifecycle](model_lifecycle/) supplies shared receipt and admission checks. |
| Capture files | [corpus_sources](corpus_sources/) reads the selected corpus from Git or local files. [repository_sources](repository_sources/) reads modeler packages, Semantic Area definitions and shared policies. Both use [source_models](source_models.py) and [source_capture](source_capture.py) for identities and captured bytes. [source_boundaries](source_boundaries/) and [repository_git](repository_git.py) check modeled source and Git membership. |
| Interpret Markdown or change a declaration | [source_markdown](source_markdown/) normalizes syntax and locations. [source_layouts](source_layouts/) interprets declared structure. [semantic_areas](semantic_areas/) resolves the governing definitions, and [corpus_markdown](corpus_markdown/) decodes a document under those definitions. |
| Prepare or compile a graph | [corpus_preparation](corpus_preparation/) checks captured facts and inventories declarations across documents. [corpus_compiler](corpus_compiler/) turns that inventory into graph records and resolves references. |
| Validate a corpus | [contract_validation](contract_validation/) checks schemas, reusable repository definitions and caller-supplied corpus facts. [integrity_engine](integrity_engine/) evaluates source and graph policies. `corpus_validation.validate_corpus` returns the integrated report. |
| Protect operator-owned state | [protected_state](protected_state.py) checks shared path, owner, and permission rules for setup recovery and private lifecycle provenance. Each consumer owns its diagnostics and publication. |
| Change validation receipts | [Lifecycle receipts](model_lifecycle/receipts.py) identify governing releases and bind mutable inputs to their contents. |
| Open a model or change a reader | [corpus_snapshots](corpus_snapshots/) qualifies immutable graph and content snapshots. [corpus_runtime](corpus_runtime/) admits the selected workspace and owns snapshot replacement. |
| Change a query | [graph_access](graph_access/) queries one snapshot. [corpus_lenses](corpus_lenses/) binds reviewed questions to those queries. Design Explorer and Corpus MCP present the answers. |

Use the documented Python entry points in [compilation and recorded reading](../../docs/api/read-and-compile-system-models.md),
[validation](../../docs/api/read-and-compile-system-models.md#validate-a-selection), [graph queries](../../docs/api/query-a-design-graph.md)
and [lenses](../../docs/api/predefined-graph-queries.md). These imports are supported for callers
when implementation modules move.

## Requirements And Contracts

| Work area | Required specification |
| --- | --- |
| Product outcomes and subsystem boundaries | [Product design](../../product/README.md#decision-ownership) |
| Capture and source stability | [Source capture](corpus_sources/design.md) |
| Model lifecycle | [Receipt and admission design](model_lifecycle/design.md) |
| Committed membership and historical source inspection | [Source checks](source_boundaries/design.md) |
| Model workspace preparation | [Preparation design](model_workspace/design.md) |
| Installed contracts and modeler resources | [Runtime resources](runtime-resources.md) |
| Assistant setup, recovery and portable plugin export | [Catalog, launcher and installation requirements](assistant-setup.md) |
| Declarative directory and Markdown reading | [Source Layout Reader](source_layouts/design.md) |
| Markdown syntax and source fidelity | [Syntax adapter](source_markdown/design.md) |
| Instance Markdown and context | [Markdown convention](../../contracts/continuous-assurance/corpus-markdown-convention.md) |
| Reusable model and profile syntax | [Semantic Area authoring guide](../../contracts/continuous-assurance/authoring/semantic-area/main.md) |
| Builds, definitions, queries, lenses, and policy interfaces | [Shared exchanges](../../contracts/continuous-assurance/corpus-interfaces.md) |
| Graph construction and completeness | [Compiler requirements](corpus_compiler/design/main.md) and [acceptance criteria](corpus_compiler/design/corpus-compilation-criteria.md) |
| Validation and schema reuse | [Contract validation](contract_validation/design.md) and [Integrity Engine](integrity_engine/design/main.md) |
| Retained snapshot replacement | [Corpus Runtime](corpus_runtime/design/snapshot-replacement.md) |
| Recorded validation and Git admission | [Recorded model reader](corpus_runtime/design/recorded-reader.md) |
| Query implementation constraints | [Graph Access](graph_access/design/main.md) |

Use [AGENTS.md](AGENTS.md) for development checks and the
[operating guide index](../../docs/README.md) for corpus operations and Python examples.

### Snapshot replacement

Use the [domain requirements](../../product/design/domain-specification.md#snapshot-replacement)
for what readers must see during a replacement and the
[runtime design](corpus_runtime/design/snapshot-replacement.md) for concurrency and failure
handling. [Design Explorer](../../apps/design-explorer/design/workspace-snapshots.md#retain-and-replace) can
replace its capture in process. The
[stdio MCP server](../../apps/corpus-mcp/design/main.md#workspace-process) takes a new capture
when its client calls `open_workspace`; closing a workspace releases that capture.

## Design Diagrams

These diagrams depict the current implementation and verification boundaries.
The [component requirements and shared contracts](#requirements-and-contracts)
govern their behavior. The diagrams provide stable review views without adding
independent requirements.

| Review lens | Purpose | Diagram |
| --- | --- | --- |
| Installed CLI | Follow a user command or a bound modeling invocation to its owner. | [CLI dispatch and skill binding](cli/installed-commands.mmd) |
| Assistant setup | Review private publication and recovery across installation and profile state. | [Setup recovery](assistant-setup.mmd) |
| Authoring package flow | Follow source capture and Markdown decoding through the CLI's authoring result. | [Authoring package flow](authoring-checks.mmd) |
| Preparation and validation | Trace shared compilation, the preparation result, and full authoring validation through both policy phases. | [Corpus validation](corpus-validation.mmd) |
| Recorded model consumption | Follow workspace and Git admission through preparation and snapshot qualification. | [Recorded reader](corpus_runtime/design/recorded-reader.mmd) |
| Component design | Trace corpus commits and local area assets to captured bytes and input provenance. | [Corpus sources](corpus_sources/component-design.mmd) |
| Component design | Trace captured bytes to syntax facts and explicit declarations. | [Corpus Markdown](corpus_markdown/component-design.mmd) |
| Definition exploration | Trace captured area assets through shared interpretation to reusable definitions and consumer projections. | [Semantic Areas](semantic_areas/component-design.mmd) |
| Structural decoding | Trace explicit model field types and selected system context to typed Aspect content and references. | [Structural decoder](corpus_markdown/structural-decoding.mmd) |
| Authoring-check design | Follow prerequisite checks, diagnostic aggregation and the validation report. | [Authoring checks](contract_validation/corpus/authoring-checks-design.mmd) |
| Verification design | Connect test fixtures to package interfaces and their assertions. | [Authoring verification](../../tests/integration/corpus_cli/verification-design.mmd) |
| Integrity design | Trace captured bundles, independent rule families, and phase outcomes. | [Integrity design](integrity_engine/design/main.md) |
| Compiler and verification design | Follow graph construction, prerequisite failures, deterministic output, and existing consumer checks. | [Compiler design index](corpus_compiler/design/index.md) |
| Query and verification design | Trace available scopes through bounded traversal, captured explanations, and detached consumer results. | [Graph Access design index](graph_access/design/index.md) |

Module names are relative to `continuous_assurance`; package groups may shorten
names within that package. Boxes name the responsible interface, operation, or assertion. Solid arrows
carry values or labeled outcomes; dashed arrows describe the relationship
written on each edge.
`SourceFacts`, `SourceDocument`, `ValidationResult`, and diagnostics are dictionary
interfaces rather than Python classes.
