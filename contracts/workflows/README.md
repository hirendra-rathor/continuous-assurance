# Workflow Contracts

This directory owns reusable contracts and values exchanged during workflow
execution. It currently defines compositional research source-selector shape
and terminal authoring-run outcomes.

Controlled values live under `vocabularies/` and their validation schemas
under `schemas/`. Two schemas depend on external knowledge-metadata definitions.
The [source-selector schema](schemas/source-selectors.schema.yaml) uses
`sourceOrigin` and `sourceMaterialKind`. The
[run-outcomes schema](schemas/run-outcomes.schema.yaml) uses `lifecycleStatus`.
To validate either contract, supply its external schema to the validator under
the URI before the `#` in each `$ref`.

A workflow source selector combines one origin with one or more material kinds.
A source matches the material-kind filter when it has any of the listed kinds.
Identifiers or a note can narrow the selection further.

It does not contain executable workflow instructions, artifact lifecycle or
review status, or Kubernetes-domain vocabulary.
