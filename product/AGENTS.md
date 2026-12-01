# AGENTS.md - product/

These requirements also apply to implementation and contract work routed here
from the repository root. Read [README.md](README.md) for document navigation.

## Product Definition And Candidates

This directory owns Continuous Assurance's product framing, personas, candidate
contexts, workflow needs, metrics, and open questions.

- Reference an existing taxonomy entry or Contract only when the product
  actually consumes its stable identifier or representation.
- Keep unexecuted workflow ideas, candidate context objects, product-local
  roles, and proposed metrics in this product definition.
- Develop active artifact-producing workflows under the applicable `research/`
  subtree when that subtree exists; use the selected package under `modelers/`
  for Continuous Assurance modeling workflows. Promote a reusable domain
  classification to `taxonomy/domain/` or a reusable artifact or Workflow
  representation to `contracts/` only after a bounded consumer demonstrates
  the shared shape. The taxonomy-specific route applies only when a task
  explicitly introduces that subtree; it is not present in this repository.
- Product metrics should help decide whether a workflow should be split,
  merged, refined, promoted, or retired.

## Required Context By Task

For execution of an established modeling workflow or review of its results,
start at the selected modeler workflow. This includes construction,
reconciliation, maintenance, and independent review. Follow its required runtime references;
that work does not require the product-development reading sets below. A
decision to change product behavior, reusable contracts, or modeling methods does.

Before making or reviewing such a development decision, read the following
documents in full. Select the reading set by the work being done, including
work outside this product-definition directory.

| Work being defined or reviewed | Required documents |
| --- | --- |
| Product behavior: the product's purpose, capabilities, required outcomes, user interactions, or actor authority. | [Product Philosophy](product-philosophy.md), [Product Requirements](product-requirements.md), and [Personas](personas.md). |
| Architecture, subsystem design, engineering contracts, code, tests, or development of Corpus modeling and maintenance capabilities. This includes compiler, validation, graph-access, and Design Explorer implementation. | [Corpus Domain Specification](design/domain-specification.md), [Corpus Architecture Specification](design/architecture-specification.md), and [Versioning Specification](design/versioning-specification.md). |
| Development of modeling methods, exploratory modeling capabilities, source-based reconstruction, or Corpus maintenance capabilities. | [Modeling Approach Specification](design/modeling-approach-specification.md). |

Read every applicable set. Do not use an issue, conversation, generated graph,
or observed implementation as a substitute for the governing specifications.

## Keeping Design And Implementation Aligned

If requested work requires a new or conflicting domain or architecture
decision that the Human has not authorized, stop before embedding it in a
contract, prompt, schema, code path, storage model, or user interface. State the
missing decision and the consequence for the requested work.

A downstream contract or implementation may operationalize governing decisions
but MUST NOT redefine them. Reference the authoritative specification instead
of copying its rules. Add a product design document only after the Human has
settled the decisions that belong to it; do not create empty scaffolding or
infer missing design.

When the Human authorizes a change to a governing decision, update its owning
design document before or together with dependent contracts and implementation.
Do not rewrite a governing specification merely to match accidental current
behavior. Before handoff, compare every material Continuous Assurance change
with the governing design specifications and report any unresolved divergence.

The [Domain And Architecture Map](design/domain-and-architecture-map.mmd) is a
derived visual review surface that connects domain intents and entities to the
architectural capabilities that support them. When a governing specification
changes an intent, entity, relationship, capability, or supporting connection
shown there, reconcile the map to that specification. Never use the map to
override or silently expand its normative sources.
