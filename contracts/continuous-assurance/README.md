# Continuous Assurance Contracts

## Corpus Modeling Contracts

The [Selected Model Workspace Contract](model-workspace.md) defines how a source
clone selects a personal or shared model, where CA stores the association and
private receipts, and how callers use the selected source and model roots. The
[workspace layout](corpus-layout-release-resources.yaml) defines its files. The
[model lifecycle contract](model-lifecycle.md) defines source binding, evidence, validation, and
completion.

The [Modeler Package Contract](modeler-package.md) defines `modeler.yaml` and the
corpus reference used to locate a package's Semantic Areas, with a validating
[manifest schema](schemas/modeler.schema.yaml).

The [workspace layout](corpus-layout-release-resources.yaml) and
[Semantic Area layout](semantic-area-layout-labels.yaml) define
executable directory and Markdown structures. The [layout definition schema](schemas/layout-definition.schema.yaml)
defines their operations; YAML members retain their own schemas. The
[Source Layout Reader Requirements](../../src/continuous_assurance/source_layouts/design.md)
specify processing and qualification requirements.

The [Corpus Markdown Convention](corpus-markdown-convention.md) is the shared
instance-authoring contract: context metadata, paths and identities, populated
headings and fields, references, evidence, and Relationship Claims. The
[Corpus Exchange Interfaces](corpus-interfaces.md) define Semantic Area packages
and the source-fact, graph-fact, and validation-result boundaries
consumed by the Markdown front end, Corpus Compiler, and Integrity Engine, plus
the snapshot and Graph Access exchanges used by consumers.
Their [metadata capture](corpus-interfaces.md#source-metadata),
[area-source bindings](corpus-interfaces.md#semantic-area-release-supply), and
[policy-input guarantees](corpus-interfaces.md#policy-interface-guaranteed-by-layout-support)
define source selection and validation obligations.
Their [implementation requirements](corpus-interfaces.md#structural-authoring-implementation)
define structural authoring, captured context, and the normalized exchange records.

The [worked corpus example](examples/corpus/README.md) combines populated Facets
with accepted context and rejected dependency contrasts.

The [Semantic Area authoring guide](authoring/semantic-area/main.md) defines
reusable model tables and profile declaration syntax. Its templates capture
area definitions, representation profiles, and local modeling methods.
The [Perspective authoring guide](authoring/perspective/main.md) and shared
template support applying an area to a system. Each area supplies the Facet
templates used to create that system's facet files. These guides own artifact
structure and filling instructions; modeling methods own discovery and review.

| Schema | Responsibility |
| --- | --- |
| [corpus-common](schemas/corpus-common.schema.yaml) | Shared identities, declarations, source locations, file bindings, and input provenance. |
| [semantic-area](schemas/semantic-area.schema.yaml) | `manifest.yaml` binding one model, profile, template set, and policy modules to an area release. |
| [semantic-area-definitions](schemas/semantic-area-definitions.schema.yaml) | Captured reusable definitions, governing releases, field structures, explanations, and availability diagnostics. |
| [corpus-context](schemas/corpus-context.schema.yaml) | Typed system metadata objects captured from the selected corpus root. |
| [policy-suite](schemas/policy-suite.schema.yaml) | Shared policy libraries and each universal check’s defining module, dependency closure, entrypoint, and prerequisite diagnostics. |
| [source-facts](schemas/source-facts.schema.yaml) | Parser-independent syntax facts with captured text and source spans. |
| [graph-facts](schemas/graph-facts.schema.yaml) | Declared nodes and Claims, located typed content references, derived structural edges, and generated registries. |
| [validation-result](schemas/validation-result.schema.yaml) | Check coverage, outcomes, diagnostics, and the universal diagnostic catalog shape. |
| [corpus-snapshot](schemas/corpus-snapshot.schema.yaml) | Qualified graph records, bytes, reading syntax, definitions, provenance, and query availability. |
| [corpus-build-result](schemas/corpus-build-result.schema.yaml) | Build outcomes, candidate graph and validation evidence, associated with an optional qualified snapshot. |
| [graph-query](schemas/graph-query.schema.yaml) | Bounded snapshot queries, selection axes, connection filters, continuation, and stable errors. |
| [graph-result](schemas/graph-result.schema.yaml) | Typed answer records, provenance, availability, pagination, and computation limits. |
| [snapshot-description](schemas/snapshot-description.schema.yaml) | Reusable capture provenance, area releases, and query scope without build inventories. |
| [lens-policy](schemas/lens-policy.schema.yaml) | Reviewed question bindings without a corpus or kind inventory. |
| [lens-query](schemas/lens-query.schema.yaml) | Snapshot, focus, question, aggregation, bounds, and continuation for reusable lenses. |
| [lens-result](schemas/lens-result.schema.yaml) | Supporting graph records, applicability, missing support, and completeness. |
| [design-explorer-reading](schemas/design-explorer-reading.schema.yaml) | Application page responses for Perspective navigation, Facet articles, captured supporting documents, and diagrams. |
| [design-explorer-map](schemas/design-explorer-map.schema.yaml) | System Map discovery with captured kind definitions, ownership, dependencies, original claims, and query qualifications. |

The [Corpus MCP Server exchange](corpus-mcp.md) exposes retained Graph Access
through workspace stdio MCP operations.

The [MCP query contract](corpus-mcp-query.md) defines the implemented repository
context, published client argument schemas, compact result families, and
actionable errors. Detailed knowledge validation remains separate from tool
discovery; vocabulary growth does not expand the advertised schemas.

[corpus-diagnostics.yaml](vocabularies/corpus-diagnostics.yaml) defines universal
failure conditions and their responsible checks. The
[validation package](../../src/continuous_assurance/contract_validation/README.md)
separates checks of reusable repository assets from checks of modeled corpus
knowledge. Its [development instructions](../../src/continuous_assurance/contract_validation/AGENTS.md)
route shared, repository, corpus, and integration checks.
