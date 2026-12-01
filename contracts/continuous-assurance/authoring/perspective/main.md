# Perspective Authoring Guide

Workspace preparation creates the context. Preserve the modeler's identity and revision, the
selected layout and the releases recorded for other Perspectives.

Use the [Perspective template](perspective.template.md) to record one system's
application of a selected Semantic Area release. Use that area's
Representation Profile and Facet templates with the
[Corpus Markdown Convention](../../corpus-markdown-convention.md) for instance
structure, field constraints, references, evidence, and context metadata.
The selected modeling workflow supplies source discovery, construction or
reconciliation steps, and review requirements.

## Perspective Context

Add the Perspective to the system root's `corpus-context.yaml`, following the
[YAML template](perspective.template.md) and
[context metadata rules](../../corpus-markdown-convention.md#context-metadata).
Set the Perspective `id` to `<system-namespace>:<area-name>`. Copy the
selected area manifest's `id` into `semantic_area` and its `version` into
`version`. Declare the Perspective's direct dependencies. Reuse the prepared source binding and
evidence anchors defined in the
[lifecycle contract](../../model-lifecycle.md#captured-metadata).

When several selected roots supply Facets to one Perspective, follow
[shared Perspective ownership](../../corpus-markdown-convention.md#shared-perspectives-across-roots)
to preserve its declared membership and reconciliation scope.

## Facet Files

Choose the area's template for the modeled subject and populate it using
[Using A Facet Template](../../corpus-markdown-convention.md#using-a-facet-template).
Place the result under `<area-name>/<facet-kind-name>/<subject>.md` in the
selected system root. Apply the profile's local constraints and the Semantic
Model's meaning, cardinality, relationship, and knowledge requirements.

Validate context metadata together with the Facet files using the selected
workflow's check operation. The
[authoring check](../../../../docs/authoring-checks.md) consumes explicitly
committed model inputs; select it only when that input mode is intended and
the committed candidate is already available. Current-file model validation
does not require a model commit. Git administration remains with the authorized
operator, and structural validation remains separate from the workflow's
evidence and review requirements.

Return limitations in the reusable definitions to the area owner. Only when
defining or revising those documents, use the
[Semantic Area authoring guide](../semantic-area/main.md); populated Facet files
remain governed by their selected release.
