# Semantic Areas

The package defines six perspectives with a baseline of 16 Facet kinds and
17 Aspect kinds. The Semantic Models own the kind and predicate declarations;
their manifests own release selection and dependencies. Tooling discovers these
manifests rather than consulting a second package inventory.

Each area contains its model, profile, templates, local methods, explanations,
and validation policies. Start with the model to identify the subject and claim
boundary, then follow its local methods to investigate and its profile to
represent the retained account.

| Area | Retained knowledge | Facet kinds | Aspect kinds | Authoring routes |
| --- | --- | --- | --- | --- |
| [Domain](domain/semantic-model.md) | Purpose and scope, inferred intentions, concepts, participants, required capabilities, and applicable rules. | 6 | 6 | [Methods](domain/local-methods/main.md), [profile](domain/representation-profile/main.md) |
| [Architecture](architecture/semantic-model.md) | System context, architectural responsibilities and source correspondence, and examined runtime placement. | 3 | 3 | [Methods](architecture/local-methods/main.md), [profile](architecture/representation-profile/main.md) |
| [Subsystem Design](subsystem-design/semantic-model.md) | Internal components and external dependencies, offered local work and its implementation correspondence, and meaningful configuration controls. | 3 | 3 | [Methods](subsystem-design/local-methods/main.md), [profile](subsystem-design/representation-profile/main.md) |
| [Subsystem Interfaces](subsystem-interfaces/semantic-model.md) | Interface boundaries and endpoint roles, exchange meaning and direction, and source correspondence. | 2 | 2 | [Methods](subsystem-interfaces/local-methods/main.md), [profile](subsystem-interfaces/representation-profile/main.md) |
| [State Management](state-management/semantic-model.md) | State purpose and coarse shape, with source representations and operation responsibilities. | 1 | 2 | [Methods](state-management/local-methods/main.md), [profile](state-management/representation-profile/main.md) |
| [Verification](verification/semantic-model.md) | Test kinds, intended targets in Domain, Architecture, Subsystem Design, and Subsystem Interfaces, and source locations. | 1 | 1 | [Methods](verification/local-methods/main.md), [profile](verification/representation-profile/main.md) |
| **Total** | | **16** | **17** | |

Read the [discovery and review basis](discovery-and-review.md) before the
selected area's local methods. [Artifact topology](artifact-topology.md)
explains how reusable definitions relate to populated corpus subjects. The
[qualification guide](../qualification/README.md) records the exercised scope
and handoff.

Shared encoding follows the [representation
conventions](representation-conventions.md). The [shared modeling
glossaries](../../shared/vocabulary/main.md) supply descriptive terms for roles,
interfaces, state, and checks. Each area's local methods route the shared glossary
for its perspective; Semantic Models and profiles continue to govern kinds,
fields, and meaning.

## Identity and Terminology

Area identities use the perspective name, such as `area:domain`. The selected
modeler supplies their namespace, so another modeler can use the same local
names for its own definitions. Directory names describe the perspectives;
each [area manifest](domain/manifest.yaml) identifies its release, dependencies and selected
files. The [package manifest](../modeler.yaml) identifies the installed Compact revision. Each
area selects the [shared Aspect fields](shared-fields.profile.md) that complete its local
templates.

Read a predicate label from its source to its target. For example, a link from a Domain
participant to a required capability expresses why that participant needs it. Check the need
against source evidence. The [Domain definitions](domain/semantic-model.md) distinguish the
participant's responsibility, desired outcomes, and governing rules. The
[Architecture definitions](architecture/semantic-model.md) explain how to distinguish an
external consumer from a dependency.

Read a saved Perspective using the package and area release declared in its context. When a
governing area changes, review the affected knowledge and its consumers under the
[area upgrade requirements](../../../product/design/versioning-specification.md#partial-maintenance-and-area-upgrades).

## Cross-area Reading

Follow a typed claim to the Aspect that owns the consumed meaning. Architecture
consumes Domain; State Management consumes both. Subsystem
Interfaces also consumes State Management, and Subsystem Design consumes all
four preceding areas. Verification identifies intended test targets in Domain,
Architecture, Subsystem Design, and Subsystem Interfaces. It has no direct State
Management dependency. Each manifest declares these direct whole-area dependencies even
where another path also reaches the same area.

Provider and consumer bindings belong to Subsystem Interfaces. Architectural
communication can be derived from those bindings and the exchange direction
without a reverse Architecture dependency. The [Facet navigation
view](facet-traceability.mmd) rolls Aspect predicates up to subject kinds for
orientation; each area's explanation index provides smaller views with the
owning Aspect endpoints. Use the [shared arrow
legend](facet-traceability.md#reading-the-arrows) to interpret those
projections. Neither view adds a claim or transfers ownership.
