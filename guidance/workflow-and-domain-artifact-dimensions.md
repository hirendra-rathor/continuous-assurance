# Workflow and Domain-Artifact Dimensions

Lifecycle status: [`active`](foundations/governance/artifact-lifecycle-and-review.md).

Review status: [`accepted`](foundations/governance/artifact-lifecycle-and-review.md).

In this repository, a workflow is a set of instructions executed by an agent
to achieve one bounded result or decision. The instructions may be stored in
one or more Markdown or YAML files and may use templates, scripts, or other
supporting files. One execution of those instructions is a workflow run.

## 1. Workflow Responsibility

Workflow responsibility describes the result that a workflow is responsible
for producing.

### Artifact workflow

An artifact workflow creates, revises, reviews, or validates a domain artifact.
Its result is the artifact itself or a decision about that artifact.

### Workflow-development workflow

A workflow-development workflow creates, revises, reviews, packages, or retires
workflow instructions or shared workflow machinery. Workflow machinery includes
shared foundations, templates, contracts, and other components deliberately
reused across multiple workflows, together with the workflows used to create or
maintain workflows and those shared components at scale. A workflow that
produces domain artifacts is not workflow machinery merely because it is
executed repeatedly.

### Orchestration workflow

An orchestration workflow runs multiple workflows in the required sequence to
achieve a goal composed from the goals of the individual workflows. It passes
results between those workflows and applies any required cross-workflow gates
or failure handling.

## 2. Domain-Artifact Level

Domain-artifact level describes whether a domain artifact defines reusable
domain meaning or applies that meaning to a bounded case.

### Model-and-contract artifact

A model-and-contract artifact defines reusable domain concepts,
relationships, representations, controlled values, constraints, or validity
rules. Semantic-area models, representation fits, controlled vocabularies, and
domain schemas belong at this level.

### Instance artifact

An instance artifact applies one or more model-and-contract artifacts to record
facts, decisions, configuration, or knowledge for a bounded case. Study
packages, populated graphs, and Kubernetes manifests belong at this level.

Dependencies among model-and-contract artifacts do not create more levels. A
semantic-area model, representation fit, controlled vocabulary, and domain
schema remain at the same level even when each informs the next.

## 3. Execution Mode

Execution mode describes whether a workflow run depends on a live exchange
between a person and the executing agent.

### Interactive

An interactive run depends on a live exchange while it progresses. The person,
the agent, or the workflow instructions may direct the next step at different
points.

### Non-interactive

A non-interactive run progresses without a live exchange. It may run to
completion, wait for an event, or pause for an asynchronous approval.

## 4. Delivery Form

Delivery form describes how the workflow instructions and their supporting
files are packaged for execution.

### Repository-native

The workflow is executed directly from its files and referenced resources in
the repository.

### Agent-skill package

The workflow is packaged with discovery metadata, instructions, and supporting
resources for an agent skill runtime.

### Engine-native

The workflow is represented in a workflow engine's format, including its steps,
triggers, transitions, and runtime configuration where applicable.

## How the Dimensions Relate

```mermaid
flowchart LR
    W["Workflow<br/>instructions executed by an agent"]

    W --> R{"1. Responsibility"}
    R --> AW["Artifact workflow"]
    R --> DW["Workflow-development workflow"]
    R --> OW["Orchestration workflow"]

    W --> D{"4. Delivery form"}
    D --> RN["Repository-native"]
    D --> SK["Agent-skill package"]
    D --> EN["Engine-native"]

    W -->|"one execution"| WR["Workflow run"]
    WR --> E{"3. Execution mode"}
    E --> I["Interactive"]
    E --> N["Non-interactive"]

    AW -->|"produces or decides about"| DA["Domain artifact"]
    DA --> L{"2. Domain-artifact level"}
    L --> MC["Model-and-contract artifact"]
    L --> IA["Instance artifact"]

    DW -->|"creates or maintains"| WM["Workflow instructions<br/>or shared machinery"]
    OW -->|"runs in sequence"| WS["Other workflows"]
```

## Examples

| Example | Responsibility | Domain-artifact level | Execution mode | Delivery form |
| --- | --- | --- | --- | --- |
| Author a representation fit in a live coding-assistant session | Artifact workflow | Model-and-contract artifact | Interactive | Repository-native |
| Generate a schema-conforming study package in a non-interactive workflow-engine run | Artifact workflow | Instance artifact | Non-interactive | Engine-native |
| Revise a shared workflow foundation in a live repository task | Workflow-development workflow | Not applicable | Interactive | Repository-native |
| Author a representation fit from an agent-skill package in a live session | Artifact workflow | Model-and-contract artifact | Interactive | Agent-skill package |
| Run modeling, representation, schema, and generation workflows as one non-interactive engine-managed sequence | Orchestration workflow | Not applicable | Non-interactive | Engine-native |
