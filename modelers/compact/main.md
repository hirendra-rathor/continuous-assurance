# Compact Modeler

This modeler constructs and maintains a connected, source-supported account
of a system that helps readers understand it and start further investigation.
Its local methods establish recognizable subjects, concise purpose and
responsibility accounts, and complete supported relationships within the declared
scope. Humans can follow the design graph directly; later investigation supplies
the detailed behavior needed for a particular task. State retains coarse shape,
and capabilities retain useful work without a catalogue of variants or failures.

Use the [Semantic Areas](semantic-areas/README.md) to browse the knowledge
definitions. For execution, choose one workflow below and follow its required
reading. Each workflow selects the shared method, contracts, and area resources
needed for its purpose. The package uses the repository's shared contracts and
validation tools, supplied with this distribution.

## Workflows

Use [System Model Construction](workflows/system-model-construction/main.md) to
build one selected Perspective group with an accountable source inventory,
declared subject scope, and supported connections. The workflow defines the
four groups and their prerequisite order; State and Subsystem is usable on its
own. Use
[Model Reconciliation](workflows/system-model-reconciliation/main.md) as a separate
post-construction check of identities, references, and consistency across the
constructed Perspectives against their construction source basis. These workflows do
not maintain a model after codebase changes. Use
[System Model Maintenance](workflows/system-model-maintenance/main.md) for the
committed-source update procedure when the model has a verified clean Git baseline. Use
[System Model Review](workflows/system-model-review/main.md) for an independent assessment
within a declared scope.

To answer a question about the modeled system, use [Read a system model](reading-a-model.md).
The [qualification guide](qualification/README.md) distinguishes
bounded examples from real-system qualification.

## Select the Package

The package manifest identifies `compact` and its package revision. The prepared
context records that reference, and each Perspective records its governing area
identity and release.
The reader discovers areas from their directories and manifests. Use the
selected package through `--modeler-root` when installed outside the tooling
checkout's `modelers/compact/`. The context's package reference governs its
area supply. A package revision identifies the definitions and methods used to
interpret the model.
