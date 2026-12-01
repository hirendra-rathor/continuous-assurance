# Modeler Package Contract

A modeler groups Semantic Areas and modeling workflows with the instructions
needed to use them. The contract recognizes independent `compact` and `detailed`
identities. This release supplies only the compact package; the detailed directory
contains a [future-purpose README](../../modelers/detailed/README.md), with no manifest
or implementation. Each package revision identifies one set of contents. A Corpus
records that reference to locate its area supply; its Perspectives record the
Semantic Area versions that govern their knowledge.

## Manifest

Each package has one `modeler.yaml` conforming to
[`modeler.schema.yaml`](schemas/modeler.schema.yaml). Its fields are:

| Field | Meaning |
| --- | --- |
| `schema` | The modeler manifest schema identifier. |
| `id` | Stable modeler identity: `compact` or `detailed`. |
| `revision` | Positive integer identifying the package contents under the [package revision rules](../../product/design/versioning-specification.md#modeler-package-revisions). |

## Package Contents

Using a modeler means using its packaged Semantic Areas and workflows. Its
`semantic-areas/` directory contains the areas, each with a `manifest.yaml`
declaring its identity, release, layout, model, profile, templates, policies,
and dependencies. When areas bind shared fields, the modeler also ships the
shared field declaration file directly under `semantic-areas/`. Each binding
manifest selects the names its Aspects use. The root `main.md` introduces the modeler's approach and
workflow entrypoints; root `AGENTS.md` routes agents to its methodology,
workflows, and required shared guidance. These entrypoints follow the
[approved package layout](../../REPOSITORY_LAYOUT.md#modeler-package-boundary).

The packaged areas MUST have unique identities within the selected modeler.
Area, kind, and predicate identifiers use that modeler's namespace under the
[Semantic Area contract](../../product/design/domain-specification.md#semantic-area-contract).
Compact and Detailed can therefore use the same local names, such as
`area:domain`, without sharing definitions. Their dependencies must
resolve within that set, accept the supplied releases, and form a DAG. Workflows
must operate with those area releases. A missing or incompatible dependency is
an error in the package.

Each modeler distribution MUST supply all instructions, workflows, Semantic
Areas, and shared resources needed for workflow execution, authoring, validation,
review, and corpus consumption. Paths to files owned by the package must remain
inside it after resolving symlinks. Required instruction links, including links
reached through shared guidance, must resolve within the distribution. Missing
files and escaping paths are errors.

Bundled copies of an area release retain its modeler namespace, canonical
ownership, and release provenance under the
[package revision rules](../../product/design/versioning-specification.md#modeler-package-revisions).
Package qualification checks the contents, dependencies, workflow compatibility,
and required shared resources. Schema validation checks the manifest's fields
and values.

## Corpus Context Reference

For layouts with a package reference, `modeler` in `model/corpus-context.yaml` identifies the
package whose Semantic Areas govern the corpus. The example selects a Compact package revision.

```yaml
modeler:
  id: compact
  revision: 1
```

The [Corpus Context schema](schemas/corpus-context.schema.yaml) uses `layout_version` to select
the `modeler` rule. Layouts listed in its package-reference condition require both `id` and
`revision`. Other layouts and unversioned contexts forbid the field. Workspace
preparation requires the selected modeler and revision to agree with the saved reference for all
[storage arrangements](model-workspace.md).

The value conforms to the manifest schema's `packageReference` definition.
The modeler identity and revision locate the
package contents; each Perspective's `semantic_area` and `version` determine
its governing area release. Package selection follows the
[operation-specific revision requirements](../../product/design/versioning-specification.md#modeler-reference-in-corpus-context).
The supplied area manifests must match the Perspective declarations even when
Explorer uses another revision of the same modeler.
