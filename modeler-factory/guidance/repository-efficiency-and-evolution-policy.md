# Repository Efficiency And Evolution Policy

Lifecycle status: [`proposed`](../../guidance/foundations/governance/artifact-lifecycle-and-review.md).

Review status: [`pending-review`](../../guidance/foundations/governance/artifact-lifecycle-and-review.md).

This policy adopts the
[Artifact Lifecycle and Review Protocol](../../guidance/foundations/governance/artifact-lifecycle-and-review.md)
for its own lifecycle and review metadata.

## Purpose And Current Effect

This candidate policy governs the design and evaluation of shared machinery
intended to reduce repository discovery, context, dependency, validation, and
re-entry cost without weakening artifact quality or human authority. Its
consumers are humans and workflow-machinery developers deciding which
efficiency mechanism fits a class of work and whether observed results justify
broader adoption.

While this policy is `proposed` and `pending-review`, new machinery developed
under it operates in advisory or shadow mode. It does not change an existing
workflow's required reading, write authority, validation contract, exact
review target, or terminal outcome. A separately reviewed change must integrate
an evaluated mechanism into each intended consumer.

## Work Profiles

Classify the work on two independent axes before selecting an efficiency
mechanism.

- **Engineering work** creates or materially changes executable code, tests,
  operational configuration, implementation design, workflow instructions, or
  shared workflow machinery.
- **Modeling work** creates, applies, or reviews repository meaning about the
  world, including semantic models, representation decisions, taxonomies,
  evidence-backed conclusions, and model-conforming instances. This is a
  repository-local efficiency classification; it does not replace workflow
  responsibility or domain-artifact level.
- **Interactive execution** depends on live exchange between a person and the
  executing agent.
- **Non-interactive execution** progresses without live exchange, although it
  may wait for an event or asynchronous approval.

For mixed work, name the engineering and modeling regions separately. Split
them when they have different owners, evidence, write boundaries, or acceptance
decisions; otherwise apply each profile only to the decisions it governs.

| Profile | Efficiency default |
| --- | --- |
| Interactive engineering | Advisory context and impact guidance, deterministic checks, and human design gates without prescribing implementation reasoning. |
| Non-interactive engineering | Explicit invocation, permission, side-effect, idempotency, validation, and terminal-outcome contracts while preserving freedom inside the declared implementation boundary. |
| Interactive modeling | Curated authorities, coarse semantic dependencies, deterministic preparation and validation, and focused human semantic or representation gates. |
| Non-interactive modeling | Declared source and evidence boundaries, machine-readable inputs and outputs, deterministic context preparation, explicit ambiguity outcomes, and independent review for load-bearing judgment. |

## Coarse Dependency And Work Boundaries

Begin with the coarsest dependency unit that preserves ownership and supports a
useful context or impact decision. The first shared dependency contract SHOULD
normally use packages, semantic areas, workflow entrypoints, or other existing
owner boundaries rather than files, headings, concepts, schema fields, or
functions.

Use the existing Semantic Area manifests for area dependency navigation. A
physical directory name such as `tools/`, `research/`, or `product/` does not
by itself establish a package type,
runtime shape, or dependency role.

Keep declarations with their canonical package owners and derive global
catalogs, diagrams, and reverse indexes mechanically. A dependency or impact
result identifies context, validation, review, or follow-up candidates; it
MUST NOT expand the active work item's write boundary or authorize another
workflow.

Refine a dependency below its current owner boundary only when observed runs
show material false inclusion, missed impact, repeated rework, or context cost
that the finer boundary can reduce without disproportionate maintenance.

## Context And Impact Planning

The [context and impact procedure](../../guidance/context-and-impact.md) uses existing Semantic
Area manifests for whole-area dependencies and code and contract discovery for
other consumers. The coding assistant derives direct and indirect dependents
from the manifests without maintaining another authored map. If repeated use
justifies a deterministic helper, it must derive the same result from those
manifests and report incomplete or conflicting declarations explicitly.

The agent or human supplies or confirms the work profile, target, objective,
and any task-local condition that repository declarations cannot decide. They
interpret semantic relevance, classify an unrecognized change, and decide
scope, repair, review, or follow-up action. A helper does not infer semantic
compatibility, mutate an artifact, or turn an impact candidate into work
authorization.

Until an intended consumer explicitly adopts it, helper output is advisory.
The executing agent may depart from it, but reports a material missing or
irrelevant dependency so the declaration or helper can be evaluated.

## Identity, Compatibility, And Evolution

Keep these decisions separate:

| Decision | Responsibility |
| --- | --- |
| Exact byte identity | Proves the content used by an audit record, immutable review, execution, or cache entry. |
| Canonical-value identity | Detects mechanically equivalent structured content when serialization details are not semantic. |
| Exported-interface compatibility | Detects changes to declared consumer-visible identities, fields, handles, entrypoints, or behaviors. |
| Semantic compatibility | Decides whether meaning, evidence, obligation, identity, or downstream interpretation changed materially. |

An exact-byte change MAY invalidate a byte-bound audit or review target, but it
MUST NOT by itself imply semantic incompatibility or require a downstream
artifact revision. Use `editorial-equivalent`, `compatible`, `breaking`, or
`unknown` as the initial coarse change classes. Map them, under the owning
contract, to no action, regeneration, revalidation or review, or migration.

Deterministic tooling may establish byte identity, canonical equivalence, and
declared interface differences. An authorized agent, reviewer, or human owns a
semantic compatibility decision unless an accepted contract makes the
decision mechanically decidable.

Use semantic versioning only when an artifact has a real compatibility
contract with defined consumer consequences. Do not assign versions to every
semantic area, concept, file, or internal dependency merely to track repository
evolution.

## Deterministic And Judgment Boundaries

Move repeatable parsing, inventory, reference closure, link and anchor checks,
generated-view consistency, validator selection, canonical comparison, and
dependency traversal into deterministic tools. Preserve agent or human
judgment for work classification, modeling boundaries, semantic relevance,
evidence interpretation, compatibility, representation fit, and acceptance.

An efficiency tool MUST expose its authoritative inputs, derived result, and
unresolved conditions. It MUST NOT persist a generated semantic summary as a
new authority or silently replace a workflow's governing instructions.

## Parallel Evaluation And Refinement

Introduce shared efficiency machinery alongside current execution paths. An
evaluation records, at a granularity appropriate to the profile:

- proposed versus actually used context and dependencies;
- missed required inputs and irrelevant inclusions;
- deterministic execution and waiting time;
- repeated discovery, validation, and rework;
- impact false positives and missed consumers; and
- review findings, gate outcome, and any quality regression.

Promote a mechanism from advisory use only after representative executions
show a named consumer benefit, acceptable missed-impact risk, bounded
maintenance cost, and preserved result quality. Promote only the proven rule
or consumer integration; one successful pilot does not activate unrelated
mechanisms or profiles.

## Initial Non-Goals

This policy does not initially require:

- a file-, section-, concept-, field-, or function-level dependency graph;
- semantic versions or version ranges for every package or semantic area;
- replacement of existing workflow manifests, validators, or construction
  protocols;
- automatic semantic compatibility decisions;
- blocking enforcement of advisory context or impact results; or
- one physical repository reorganization before the package types and their
  consumers have been accepted.

## Adoption Decisions

The human separately decides whether to accept this policy, accept the package
type vocabulary, authorize an advisory implementation, adopt that machinery in
a named workflow, or promote a proven rule into a canonical foundation. These
decisions do not imply one another.
