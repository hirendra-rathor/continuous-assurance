# Modeler Factory

The Modeler Factory provides and evolves capabilities used to build modelers.
Those capabilities may build individual methods, contracts, workflows, or their
composition; they need not produce an entire modeler in one operation. A
modeler then constructs and maintains models of a selected world. Reusable
definitions and instructions needed to execute a modeler belong with that
modeler. Models of a source system belong in its Assurance Corpus.

This directory is part of the Continuous Assurance repository. Work uses the
factory files present in the checkout, including authorized ongoing edits;
there is no separate factory revision selector or synchronization step.

## Responsibility Boundaries

These responsibilities determine ownership even while existing files remain in
their current locations. General repository instructions, engineering
preferences, and artifact-quality rules support work across the responsibilities;
they are selected by the task rather than treated as another production level.

Place instructions according to the result they govern. A procedure that builds
or improves a modeler's methods, definitions, or workflow contracts belongs to
the factory. A procedure that applies those components to construct or maintain
knowledge about a selected world belongs to the modeler. Keep shared quality
rules at an owner selected by each intended consumer.

## Contents

- `modeler-factory/workflows/` contains workflow-development workflow
  packages and their local templates for workflow design, modeling-methodology
  development, workflow-machinery review, specialist knowledge workflow-pair
  review, and instruction capture.
- `modeler-factory/guidance/method/engineering-method.md` supplies the
  engineering principles for workflow-development work. The shared
  [foundation router](../guidance/foundations/foundation-routing.md)
  continues to select it by the responsibility of the task.
- `modeler-factory/instruction-captures/` is created by Instruction Capture
  when a run preserves a review queue and durable records.
- The candidate [Repository Efficiency And Evolution
  Policy](guidance/repository-efficiency-and-evolution-policy.md) governs the design and
  evaluation of shared efficiency machinery. Its proposed status and adoption
  conditions remain in effect.

Outside the factory, [evaluations](../evaluations/README.md) organize
model-quality criteria and measurement procedures by capability.
