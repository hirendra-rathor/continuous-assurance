# Modeling Methodology Development Execution Design

This document explains the three-layer responsibility boundary and paired
methodology-and-model result for reviewers and maintainers of Modeling
Methodology Development. It is a review and maintenance aid, not an additional
workflow contract. Executable responsibilities remain owned by
`modeler-factory/workflows/modeling-methodology-development/main.md`, the
repository foundations and routing files it names, the accepted generated
methodology, and the accepted model-corpus topology. If this explanation
diverges from an owning artifact, classify the defect at its actual owner,
repair that owner when authorized, and then update this document.

## Design Summary

- Decision question: How can one repeatable workflow develop a reusable
  world-modeling methodology while ensuring that the modeler is genuinely
  tested by the model it creates?
- Selected direction: one interactive workflow-development run discovers and
  authors a Semantic Area contract and local methods, then exercises them
  through a complete model of one declared world slice. The modeler and model
  remain distinct durable products, but population is the methodology's primary
  execution evidence and feedback surface.
- Decision authority: the Human accepted this three-layer direction and the
  package shape in the originating task; `main.md` owns its executable form.
- Context and constraints: the workflow must preserve Human semantic gates,
  allow general knowledge to broaden slice proposals without treating it as
  evidence about the selected world, avoid a fixed universal facet list, keep
  world-specific facts out of reusable instructions, prioritize visual model
  review, and remain a workflow-development workflow rather than silently
  invoking artifact workflows that do not yet exist.
  The local methods preserve recognition decisions and their information needs;
  later workflows determine invocation, scheduling, completion, and handoffs.
  The [Local method template](../../../contracts/continuous-assurance/authoring/semantic-area/local-method.template.md)
  owns their common outline and filling guidance. The runtime uses that owner
  so future areas follow one maintained structure; population and review still
  determine whether each method preserves sufficient reasoning.
  Semantic explanations, artifact topology, and traceability live in the area;
  Markdown supplies their normative basis. The exploratory program remains
  task-local while later workflows may combine methods across Perspectives for
  discovery and synthesis, reconciliation, and independent review.
- Consequences and residual risk: the paired cycle exposes methodology defects
  earlier and produces useful world knowledge during development, but it is a
  long interactive run whose first executions remain immature evidence. Formal
  artifact-workflow packaging and cross-workflow orchestration remain separate
  later decisions.
- Reconsider when: a repository contract authorizes orchestration of separately
  governed modeler-development and model-population workflows, or repeated
  executions show that a stable modeler can be developed without a paired
  world-model exercise.

### Alternatives

| Alternative | Why it was not selected | Reconsideration condition |
| --- | --- | --- |
| Define one universal modeler with a fixed facet and stage list | State, architecture, and domain exercises discovered different semantic units and review groupings; a fixed decomposition would encode one slice as universal. | Repeated independent slices converge on a stable shared semantic contract. |
| Author the methodology first and test it only after completion | The strongest review feedback arose from populated artifacts; postponing population hides world leakage, unusable fields, and representation defects. | Deterministic fixtures or mature run evidence can establish equivalent fitness. |
| Copy the nearest existing methodology and rename its concepts | Similar surface structure does not establish shared identity, ownership, evidence, or consumer questions. | A reviewed common owner deliberately supplies a reusable base package. |
| Move historical facet instructions unchanged into local methods | The earlier packages combine useful recognition rules with obsolete layouts, system-specific migration state, and exploratory stage order. Map the reasoning to current concepts and profile locations before reuse. | The source instructions already conform to the current area contracts and have no development-run dependency. |
| Orchestrate Workflow Design and a separate artifact workflow | The repository does not currently supply a governing orchestration-design contract for this composite program, and the emerging artifact workflow does not exist at run start. | An accepted orchestration contract and independently callable member workflows exist. |

## Three-Layer Model

```mermaid
flowchart TB
    Factory["Modeling Methodology Development<br/>creates and tests a modeler"]
    Modeler["Semantic Area contract and local methods<br/>world-independent meanings and reasoning"]
    Model["Model of selected world<br/>world-specific corpus"]
    Questions["Consumer questions<br/>and Human decisions"]
    Evidence["Sources and realization evidence"]

    Factory -->|"develops"| Modeler
    Modeler -->|"guides population and revision"| Model
    Model -->|"exposes instruction defects"| Modeler
    Questions -->|"define competency and review needs"| Factory
    Evidence -->|"supports or contradicts claims"| Model
```

The feedback edge from model to modeler is load-bearing. Without it, the run
could produce polished generic instructions that have never demonstrated that
they can represent the selected world. The two lower layers nevertheless keep
separate authority: model facts cannot become generic rules merely because
they were encountered during one population exercise.

## Responsibility And Decision Boundaries

| Participant or surface | Receives | Produces | Owns | Does not decide or perform |
| --- | --- | --- | --- | --- |
| Human model owner | Scope confirmation, candidate facets, topology, stage results, visual review routes, final paired result | Gate decisions, corrections, stop directions, and any cutover authority | Model boundary, load-bearing semantic choices, stage continuation, final fitness, and authority transfer | Evidence extraction, mechanical validation, or automatic instruction generalization |
| Executing agent | Human objective, repository contracts, bounded sources, existing method and corpus, review feedback | Candidate topology, methodology instructions, populated model, validation evidence, and handoff | Evidence-bounded discovery, drafting, synchronization, and in-boundary repair | Human acceptance, unsupported facts, neighboring-owner changes, or invocation of other workflows |
| Semantic Area and local methods | Accepted competency questions, facet topology, representation choices, and evidence needs | Model definitions, profile layouts, local recognition methods, and bound policies and tests | Reusable meanings, representation contracts, and reasoning for its declared slice | Facts about one selected world, scheduling of later workflows, or authority over neighboring slices |
| Populated model corpus | Accepted methodology and directly consulted evidence | Canonical world knowledge, explicit support state, gaps, navigation, and Human review surfaces | Descriptions and authorized design claims about the selected world and slice | Generic workflow instructions or duplicate definitions owned by another perspective |
| Assurance Corpus worktree | Approved repository, modeled system, source branch and revision, and corpus destination | Isolated corpus edits, atomic commits, and a PR paired with the area changes | The approved corpus scope and its repository's delivery rules | Source-repository changes or acceptance of the resulting knowledge |
| Existing semantic owner | Current accepted claims and authority boundary | References, contradictions, or migration basis consumed by the run | Its own definitions until an explicit cutover | Silent transfer to the shadow model |
| Deterministic validators and renderers | Accepted files and representation contracts | Parse, reference, structural, rendering, and other mechanical results | Mechanically decidable conformance | Semantic truth, completeness, usefulness, or Human acceptance |

## Exchange Protocol

The workflow alternates bounded agent work with explicit Human decisions. The
agent never treats continuation, acceptance, or a successful validator as an
implicit gate result.

```mermaid
sequenceDiagram
    autonumber
    actor H as Human model owner
    participant A as Modeling-methodology developer
    participant S as Selected sources and semantic owners
    participant M as Emerging modeler
    participant C as Populated model corpus
    participant V as Validators and renderers

    H->>A: Supply world, slice, completeness boundary, and constraints
    A->>S: Inventory authority, evidence, and neighboring ownership
    A->>H: Confirm source scope, corpus destination, and worktree
    H-->>A: Approve, revise, or stop
    A->>C: Prepare approved corpus worktree on its task branch
    A->>H: Present discovered facet basis
    H-->>A: Approve, revise, or stop
    A->>H: Propose topology, representations, and stage program
    H-->>A: Approve, revise, or stop
    loop Each accepted facet bundle
        A->>M: Capture meanings, profile layouts, and local recognition methods
        A->>C: Populate world-specific knowledge through the method
        C-->>M: Expose ambiguity, omission, or over-specialization
        A->>V: Validate structure and render review surfaces
        V-->>A: Return mechanical evidence or diagnostics
        A->>M: Commit and push coherent area deliverables
        A->>C: Commit and push coherent corpus deliverables
        A->>H: Link both PRs and paired revisions
        A->>H: Present diagram-first stage gate
        H-->>A: Accept stage, request revision, or stop
        opt Revision changes a load-bearing topology decision
            A->>H: Reopen topology gate with the exact amendment
            H-->>A: Approve amendment, revise it, or stop
            opt Amendment changes stage dependencies or review grouping
                A->>H: Present the revised development program
                H-->>A: Approve revised program, revise it, or stop
            end
        end
    end
    A->>H: Present integrated modeler, complete model, and cutover state
    H-->>A: Decide final fitness and any authority transition
    opt Human authorizes the planned cutover
        A->>C: Apply approved reference and predecessor changes
        A->>V: Validate affected artifacts and review surfaces
        V-->>A: Return conformance results or diagnostics
        A->>H: Present cutover stage result
        H-->>A: Accept, request revision, or stop
    end
```

## Routes And State Transitions

```mermaid
stateDiagram-v2
    state "Confirm scope" as ConfirmingScope
    state "Prepare approved corpus worktree" as PreparingWorktree
    state "Discover facets" as DiscoveringFacets
    state "Design topology" as DesigningTopology
    state "Plan stages" as PlanningStages
    state "Execute stages" as ExecutingStages
    state "Integrate modeler and model" as Integrating
    state "Human final review" as FinalReview
    state "Execute authorized cutover" as CuttingOver
    state "Human cutover review" as CutoverReview
    state "Stop with an explicit handoff" as Stopped
    [*] --> ConfirmingScope
    ConfirmingScope --> PreparingWorktree: scope and destination approved
    PreparingWorktree --> DiscoveringFacets: worktree prepared
    PreparingWorktree --> Stopped: repository capability unavailable
    DiscoveringFacets --> DesigningTopology: facet basis approved
    DesigningTopology --> PlanningStages: topology approved
    PlanningStages --> ExecutingStages: program approved
    ExecutingStages --> DesigningTopology: topology amendment required
    ExecutingStages --> Integrating: declared slice complete
    Integrating --> FinalReview: checks pass
    FinalReview --> [*]: paired result accepted with no cutover required
    FinalReview --> CuttingOver: cutover separately authorized
    CuttingOver --> CutoverReview: approved changes validated
    CutoverReview --> [*]: cutover stage accepted
    CutoverReview --> CuttingOver: revision within authorized scope
    FinalReview --> ExecutingStages: revision requested
    ConfirmingScope --> Stopped: required input absent
    ExecutingStages --> Stopped: unresolved blocker
    CuttingOver --> Stopped: unresolved blocker
```

`Stopped` is a run disposition, not an assertion that partial artifacts are
invalid. A Human can also stop at any approval gate. Stage feedback returns to
topology design when it changes a canonical owner, artifact family, required
field or relationship contract, representation authority, or file topology;
in-shape corrections remain in stage execution. A topology amendment that
changes stage dependencies, outputs, or review grouping also reopens the
development-program gate. The runtime workflow owns the exact classification
and handoff; this diagram only explains the principal control boundary.

## Durable And Task-Local Boundaries

| Lifetime or owner | Information or record | Identity and selection rule | Invalidation or replacement | Consumer |
| --- | --- | --- | --- | --- |
| Durable workflow package | Modeling Methodology Development instructions and this design aid | Stable package path | Material revision reopens package review | Future executors, reviewers, and maintainers |
| Durable Semantic Area package | Semantic Model, Representation Profile and templates, local methods, explanatory views and topology, manifest, and policies | Human-approved area path and model-defined kinds | Material revisions follow the owning semantic, representation, or method review path | Future model authors, reviewers, and workflow developers |
| Durable model corpus | Source-backed knowledge for one world and slice | Human-approved corpus boundary and canonical entry identities | Revision follows the corpus's own authority and review contract | Human and Assistant model consumers |
| Paired Git and PR history | Atomic area and corpus changes, corresponding revisions, validation evidence, and Human decisions | Approved branches and cross-linked PRs in both repositories | Rebase refreshes revision references and affected validation | Human reviewers and later maintainers |
| Task-local analysis | Candidate clusters, exploratory program, source inventories, reconciliation ledgers, working coverage, and draft review notes | Conversation or optional scratch files outside deliverable worktrees; never committed | Superseded by the next analysis or accepted durable result | Executing agent and current Human exchange |
| Task-local validation evidence | Command output, rendered inspection notes, and transient diagnostics | Exact command and current branch contents | Re-run after material changes | Current Human gate and author self-review |

## Validation And Test Design

| Layer or suite | Establishes | Does not establish |
| --- | --- | --- |
| Accepted validation-matrix commands | Available parsers, link resolvers, renderers, and focused validators establish the exact mechanically decidable properties assigned to them; an absent checker remains an explicit gap | Correct semantic boundaries, source support, or an unperformed property |
| Semantic Area validation APIs and bound Rego tests | Package and policy bindings, supported model/profile/template forms, and policy diagnostics for supplied cases | Support for an unimplemented profile form, local-method reasoning quality, or corpus publication readiness |
| Local-method recognition exercise | A later modeler can obtain required information, distinguish neighboring concepts, and capture supported findings or qualified gaps without the development conversation | Universal applicability or authority to redefine an accepted concept |
| Paired repository and commit-history checks | Corpus destination approval, corresponding resource and corpus revisions, only deliverables in every task commit, and both PRs at handoff | A Git transaction spanning repositories, implicit merge permission, or conformance of an unsupported profile |
| Mermaid role, rendering, and SVG-adapter checks | The accepted topology classifies each Mermaid source as deterministically derived or a subordinate authored projection, and review surfaces render with concrete, navigable endpoints | Agreement with the complete authored model, semantic equivalence without a projector, or Human usefulness |
| Representation-profile assessment | Selected surfaces meet repository quality defaults or record justified departures | That the selected representation kind was semantically correct |
| Human-approved second-world basis | A bounded evidence/model locator or synthetic structural counterexample tests whether generic instructions require the first world's roles, technologies, or topology | Descriptive facts about a synthetic world or complete applicability to every possible world |
| Complete-world population exercise | The modeler can cover the declared source and competency boundary while keeping gaps visible | That the modeled world is correct, fully realized, or verified |
| Human stage and final review | The paired products support the named decisions and are fit to continue or accept | Deterministic conformance not actually checked by the applicable tools |

The topology gate binds the exact command and affected paths for each available
mechanical check, while the invocation gate binds the evidence rules for the
generality case. The validation layers deliberately separate structural
success, methodology generality, model coverage, and Human acceptance. No one
layer substitutes for the others.

The invocation gate settles the Assurance Corpus repository, modeled system,
source scope, destination, and worktree before corpus writing. Each modeling
checkpoint creates separate coherent commits where needed and identifies the
paired revisions in linked PRs. A failure after only one repository is pushed
leaves an explicit partial delivery; it does not roll back or repeat completed
work. Optional scratch files reduce context pressure without entering either
branch's history. Final rebase preserves the modeling commits and refreshes
their paired validation basis before a separately authorized merge.

When migration is accepted, population and integration establish a candidate
before the Human separately authorizes cutover. The planned cutover stage then
applies approved reference and predecessor changes, validates them, and returns
for its stage-result decision. An unsupported profile loader remains an external
dependency with its failed or unexecuted checks reported; semantic acceptance
does not turn that candidate into a conforming release.
