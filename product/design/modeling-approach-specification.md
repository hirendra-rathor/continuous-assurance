# Continuous Assurance Modeling Approach Specification

## Purpose And Scope

This methodology guides Humans and Assistants in developing reusable methods
for modeling software systems and applying those methods to construct and
maintain system-specific knowledge. It covers exploratory and established
modeling, development of local methods and coordinating workflows, and
reconstruction through discovery, reconciliation, and review.

The methods preserve accepted perspective boundaries and canonical Claim
ownership, retain source traceability, and address consumer information needs.
They use applicable Semantic Area contracts and follow the requirements for
evidence, coverage, actor authority, integrity, versioning, and publication.
The methodology addresses how knowledge is modeled and reviewed; the
implementation of software capabilities, compilation, and storage remains
separate engineering work.

## Compact Modeling And Future Detailed Modeling

The [compact modeling boundary](../product-requirements.md#compact-and-detailed-modeling)
and [minimum detail criteria](../product-requirements.md#consumers-and-minimum-sufficient-detail)
govern compact construction. [Detailed modeling](../../modelers/detailed/README.md)
has no execution method or completion contract yet.

1. **Subjects and relationships.** Modelers must establish the source inventory
   and required scope, then follow capabilities through source to identify
   subjects and all applicable connections. Deeper tracing resolves specific
   identity or relationship questions. Retained claims require their evidence
   and conditions. The investigating Assistant selects variants and examines
   further implementation detail. Construction excludes catalogs of possible
   limits on future investigations. Reconciliation and review must cover the
   retained claims and declared examination scope.
2. **Verification boundary.** Modelers must complete supported target
   relationships from test intent. Assertion analysis belongs to a
   later investigation.
3. **Construction scope.** Each invocation constructs one selected group. State
   and Subsystem can stand alone. Workers for Architecture, Domain and
   Verification synthesize completed prerequisites and inspect source for
   unanswered questions. Shared terms imply no conversion or transfer of
   acceptance to detailed modeling.

## Invocation And Prepared Inputs

The user chooses either Codex or Anthropic Claude to invoke the
[coordinated modeling entry point](../product-requirements.md#coordinated-modeling).
Interactive apps and agent CLIs MUST use the same procedure and explicit inputs.

1. **Preparation.** The installed `design-graph` coordinator passes the caller's
   worktree and any selected destination to the deterministic CLI. The skill
   must verify preparation before construction or reconciliation. Workers use
   the returned roots under the [write boundary](architecture-specification.md#authority-and-write-boundaries)
   and [source checks](../product-requirements.md#initial-source-and-authority-boundary).
2. **Delegation.** The coordinator must assign one construction group,
   reconciliation or maintenance operation per worker. Workers follow the
   installed instructions and modeler prerequisites. The coordinator retains
   scope, outcomes and completion records. Explicit independent review requires
   a separate reviewer context.
3. **Operator authority.** Scripts may inspect and validate inputs. They neither
   interpret evidence nor launch modeling. There is no generation CLI wrapper.
   The operator controls catalog discovery, acquisition, Git
   administration and publication.

## Operator Modes And Reuse Across Systems

Exploratory and established modeling describe the activity being performed,
not successive lifecycle states that every Modeled System must pass through.
The reusable products are Semantic Area contracts, local modeling methods,
and workflows. A Perspective is the system-specific application of a Semantic
Area, not the reusable definition itself.

### Exploratory Modeling

The operator selects a bounded part of the world and an initial modeling
concern. Perspectives, Facets, Aspect Kinds, representations, and dependencies
may still be uncertain. The Human and Assistant discover useful distinctions
by modeling real knowledge, examining evidence, and discussing what the
resulting concepts enable the Human to understand and decide.

Exploration develops the method and populates the selected model together.
Assistant-proposed categories remain candidates until the Human can reason in
those terms and accepts their boundaries. Human comprehensibility is necessary
but does not replace evidence, semantic coherence, or the information needs of
the other personas. The modeler tests candidate distinctions against materially
different examples rather than treating one convenient implementation as a
universal shape.

Exploration MUST be able to begin without a complete dependency graph or
released Semantic Area contract. It records discovered neighboring concepts,
provisional ownership, and unresolved references as they become relevant.
Uncertainty about a neighbor does not justify inventing its definition or
claiming that a dependent result is complete.

### Established Modeling

The operator selects one or more Perspectives of a Modeled System and the
Semantic Area releases and modeling workflows that apply to them. The modeling
workflows construct or update those Perspectives in a system-specific Corpus,
creating Facets, Aspects, Claims, and their identities as needed.
Established modeling MAY be the first modeling activity for that system;
no prior exploratory Corpus is required.

The modeling workflow reuses accepted concept definitions and any existing
identities for the same modeled entities. Reuse across different systems
normally means reuse of Semantic Areas, Aspect Kinds, and methods, not reuse
of subsystem or state-instance identities. Equal-looking names in different
systems do not establish that the entities are identical.

Established modeling can expose missing meanings, unsuitable representations,
or inadequate discovery instructions. The operator distinguishes an instance
correction from a reusable-contract or method defect and proposes the latter
at its owner. With Human authorization, a bounded exploratory activity develops
and tests the enhancement. Established authoring MUST NOT silently change its
governing contract or add a repository-local exception that redefines it.
Unaffected modeling may continue under its selected contracts.

A method developed against one repository can be applied directly to another. A new repository
requires exploratory modeling only when it exposes a gap in the established method. When source
changes, the operator selects a maintenance workflow.
The compact reconciliation workflow checks identities,
references, and consistency after construction against the same source
basis; it does not perform source-change maintenance. The compact maintenance
entry point selects its local methods and coverage obligations, then uses the
shared maintenance procedure. That procedure treats B to T as one semantic update and performs its own affected consistency
work without launching adjacent construction, reconciliation, or review workflows.

Whether a run creates a new Corpus or updates an existing one is separate from
whether it develops or applies modeling methods. Fresh construction can use
established methods, and maintenance can reveal a need to improve those methods.

An operator may explore one Perspective while applying an established method
to another in the same system. For example, Architecture may have an
established method while State Management still requires Facet exploration.
The operator records each Perspective's modeling mode, scope, and applicable
Semantic Area contracts.

## Developing The Modeling Capability

Development follows four stages. They establish progressively broader
execution responsibilities, not four mandatory passes over each system.
Findings can return to the earliest stage whose decision needs revision;
settled work need not restart merely because another area is still emerging.

### 1. Explore And Capture The Local Method

The modeler develops a perspective through Human-reviewed Facet and Aspect
exploration. Each accepted distinction is exercised in populated artifacts.
Templates capture recurring representation needs, while local instructions
preserve the reasoning used to discover and express the knowledge. The modeler
makes the Semantic Model explicit as meanings and their variation become clear,
following the [Semantic Area
Contract](domain-specification.md#semantic-area-contract).

The local method MUST explain how to:

- find relevant evidence and combine support distributed across source units;
- distinguish a Facet's knowledge from neighboring meanings, using inclusion
  criteria and counterexamples;
- identify instances, decide when to split or combine them, and assign names
  and relationships at the appropriate abstraction level;
- distinguish direct source observations from inferred conclusions and retain
  uncertainty, contradictions, and missing support; and
- evaluate the populated result against persona questions, coverage, and the
  Human's understanding of the concepts.

Identifying a new kind of knowledge and recognizing an instance of an accepted
kind are different tasks. Exploration records why a distinction is useful;
established modeling later uses that distinction to identify instances without
redesigning it on every run.

Capture these instructions while populating the model. For example, explain
how to distinguish authority over state changes from responsibility for
storage; an owner field in a template does not preserve that reasoning.
Record the information each local modeling step needs, including unresolved
inputs from other Perspectives. Do not turn the order used in one exploratory
example into a required sequence for other systems. Decide the order of work
across Perspectives and package the executable workflows in the later
workflow-development stages.

The existing [Modeling Methodology Development
workflow](../../modeler-factory/workflows/modeling-methodology-development/main.md)
provides the starting mechanism for paired method development and model
population. Its facet-local instructions and templates remain useful inputs
to later workflow design. This specification does not claim that an existing
methodology already satisfies source-only reconstruction requirements.

### 2. Package Local Modeling Workflows

After the concepts and representations have a reviewed basis for reuse, the
workflow developer wraps the local method in an executable contract. That
contract identifies the modeled scope, accepted Semantic Area inputs, source
and prior-model inputs, write boundary, outputs, completion criteria, and
disposition of missing prerequisites or contract defects.

A perspective-level workflow is independently invocable, not necessarily
dependency-free. It may require an upstream Perspective or a declared candidate
input. When a required input is absent, it produces only the partial result its
contract permits and identifies the missing prerequisite. It MUST NOT invent
accepted upstream knowledge to satisfy its output shape.

Workflow boundaries follow a coherent modeling and review result, not a rule
that every Perspective must have exactly one workflow. One workflow MAY model
a deliberate bundle, such as Subsystem Design and Subsystem Interfaces, while
preserving the separate owners of their Claims. It can reuse their local
instructions without invoking complete standalone workflows for both.

Local methods state how to model knowledge; workflow contracts state how that
work is invoked and completed. A combined workflow must reference the local
instructions rather than copy them into another independently maintained
procedure. An artifact workflow does not choose or launch another workflow;
that responsibility belongs to the operator or explicit orchestration.

### 3. Define Cross-Perspective Reconciliation

Cross-perspective workflows reconcile identities, terminology, references, and
Claims that must agree across independently owned knowledge. They distinguish
joint discovery from reconciliation: discovering two Perspectives together can
produce candidates, but does not establish that their combined meaning agrees
with the rest of the Corpus.

Exploration records cross-perspective questions as they arise, and local
workflow design exposes its input requirements. The workflow developer resolves
those requirements into reconciliation procedures rather than discovering
every dependency for the first time. A settled procedure defines the compared
baselines, findings, repair or return owners, affected scope, and review
decision. It uses the declared dependency contracts instead of creating
another family of dependency meanings.

If execution needs to invoke several independently governed workflows, an
explicit orchestration workflow owns that sequencing. A cross-perspective
authoring workflow may instead own a bounded set of changes directly. A
review-only workflow reports findings and does not repair its review target.

### 4. Define Top-Level Modeling Workflows

Top-level workflows coordinate complete runs: they establish source and model
scope, select compatible methods, schedule local or grouped work, maintain
coverage, return findings to their owners, and arrange integrated review and
the publication handoff. They do not redefine Facets or repeat the instructions
for recognizing every Aspect.

The top-level reconstruction workflow applies the three execution phases
below. Exploratory development retains its separate Human-guided program and
gates. These programs share local modeling knowledge without requiring one
monolithic procedure with a mode-specific branch in every instruction.

## Source-Based Reconstruction

### Source Basis And Inferred Behavior

The run declares its current source basis, source-code boundary, modeled scope,
and applicable perspectives before claiming coverage. The [Initial Source And
Authority Boundary](../product-requirements.md#initial-source-and-authority-boundary)
governs which evidence may establish reconstructed knowledge. Governing
Semantic Area definitions and methods guide analysis; design documents about
the selected system do not seed its source-derived account.

Reconstruction produces source-supported descriptions and inferred higher-level
behavior. Each inference retains its evidence, applicability, and uncertainty.

In Compact, Architecture infers responsibility boundaries from the work,
state and exchanges already identified in State and Subsystem. Domain uses
that allocation to infer what a person or agent would want to accomplish or
preserve with the modeled system. Observed behavior can reveal a constraint
on that outcome. A change to a mechanism can affect different intentions for
different participants, even when they share a capability or rule.

### Discovery And Initial Synthesis

The modeler begins with source-level semantic observations and coverage, not a
requirement to finish one Perspective before inspecting evidence for another.
Local analysis identifies responsibilities, state, interactions, authority,
failure paths, and verification evidence from the same source investigation.
Evidence needed by several local methods SHOULD be collected once and reused
with its provenance.

The [compact methodology](../../modelers/compact/methodology/main.md) defines
its group prerequisites and synthesis procedure. Discovery may revisit candidate
architecture or domain hypotheses as new evidence appears. Human review SHOULD
introduce participating entities and responsibilities before detailed interface
semantics, even when discovery found the interfaces first.

Construction owns relationship discovery under the shared
[relationship completeness contract](../../modelers/shared/system-model-completion.md#relationship-completeness).
The group establishing the later endpoint completes the connection, including
narrow additions at prerequisite Facets. Execution order does not reverse semantic
ownership or area dependencies. Later groups reuse earlier evidence and resolve
recorded obligations while searching for additional applicable connections.
Reconciliation checks the integrated accounts and repairs bounded inconsistencies;
substantial missing discovery returns to construction.

The initial pass accounts for the declared source scope and produces a
connected candidate with explicit gaps. It does not assert that each
Perspective is final or that all inferred behavior has become intended.

### Reconciliation

The modeler compares the candidate Perspectives, resolves references, and checks
whether their Claims agree in identity, meaning, scope, and support. This checks the
model’s faithful, consistent explanation; compact reconciliation does not
systematically assess design conflicts in the underlying system. Each material
finding identifies the knowledge that needs reconsideration and its owner. The
coordinating workflow returns that bounded work to the relevant local method, then
revisits affected consumers.

Reconciliation may require more source discovery, a different subsystem
boundary, a corrected inference, or a Human decision. The modeler rechecks
affected knowledge after each correction. The modeling workflow SHOULD keep
that work bounded when the finding and its impact are understood. When
dependency or coverage information is missing or untrustworthy, the modeler
widens the analysis scope to establish a sound basis for reconciliation.

Apply the shared [reconciliation readiness and interruption
conditions](../../modelers/shared/system-model-completion.md#reconciliation-readiness)
when assessing the candidate. The selected workflow retains its scope and
terminal outcome mapping.

### Independent Review

1. **Fresh construction.** Authors must complete deterministic checks and
   bounded self-review. Later groups may consume author-complete prerequisites.
   Fresh construction requires one final [independent review](../../modelers/shared/system-model-completion.md#independent-review)
   of the reconciled scope, including unchanged claims and coverage evidence.
   The same contract governs exceptions and re-review after repairs.
2. **Maintenance.** The [baseline advancement rules](../product-requirements.md#construction-and-maintenance-modes)
   apply. A separately requested review adds no prerequisite to maintenance.

## Canonical References And Terminology

### Shared Concepts And System-Specific Identities

The Semantic Area owns reusable meanings; its Perspective contains occurrences
for a Modeled System. Both exploratory and established construction may
introduce new system-specific identities. They may also use provisional
groupings while synthesizing the model. Provisional instance knowledge does
not itself mean that the reusable Semantic Area is under exploration.

Before treating two references as the same entity, the modeler compares their
definitions, responsibilities, scope, and evidence. The Corpus uses one
canonical identity for an entity and references that identity from consuming
Claims. Human-readable labels and qualified names support understanding; label
equality alone neither proves identity nor resolves ambiguity.

For example, when State Management describes the architectural subsystem that
authorizes a state transition, it references the Architecture-owned subsystem
identity and owns the state-specific Claim. It does not define a second
architectural participant. If the identity is not yet settled during fresh
construction, the candidate records that uncertainty and reconciliation resolves
it before claiming the reference is complete.

Human review and Assistant retrieval use the same identities and relationships.
The UI may offer different labels, ordering, and levels of detail, but it MUST
preserve access to the owning definition, supporting evidence, and material
uncertainty. It cannot repair inconsistent terminology only in presentation.

### Authored Direction And Derived Navigation

Modeling workflows use the [consumer-to-authority dependency
direction](domain-specification.md#semantic-area-contract) and the [permitted
directions for typed instance relationships](domain-specification.md#relationship-semantics).
They author those declarations at their canonical owners; they MUST NOT
record mechanically reconstructable inverse dependencies or transitive
dependency lists as another maintained authority.

Direct Perspective dependencies remain authored declarations of consumption
and reconciliation scope. They are not inferred solely from lower-level
Relationship Claims. Conversely, direct consumption must not be removed merely
because a transitive path reaches the same owner. Reverse navigation,
dependency closure, and permitted relationship rollups are derived for agents
and the UI.

A finding from State Management may reopen an Architecture decision while the
authored consumption dependency still points to Architecture. Execution
feedback is not a reverse Semantic Area dependency. Iterative reconstruction
therefore does not require cyclic area ownership; a proposed ownership cycle
returns for reconsideration under the Domain Specification.

## Completion, Maintenance, And Learning

1. **Candidate assessment.** The [completion contract](../../modelers/shared/system-model-completion.md)
   applies to the selected modeler and scope. Under the
   [publication lifecycle](architecture-specification.md#authoring-and-publication-lifecycle),
   the operator must receive the candidate and review basis, including for
   exploratory results. Finishing a pass, committing a draft or compiling a
   complete graph cannot publish the Corpus.
2. **Impact analysis.** Local methods and coverage obligations apply to changed
   and retained knowledge, direct evidence consumers, dependents and new
   implementation, including additions inside existing files. An unmatched file
   cannot prove no impact. Under the [impact rules](../product-requirements.md#dependency-driven-integrity-and-efficiency),
   incomplete locators, lookup coverage, history or dependencies require
   explicit widening of the investigation.
3. **Defect routing.** The operator decides where to correct each defect.
   Instance knowledge belongs in the model, missing reusable meaning in the
   Semantic Area, identification procedures in the method, and scheduling or
   handoff corrections in the workflow. A shortfall alone does not justify a new
   Facet or top-level workflow.
4. **Wider reuse.** Claims of wider reuse require tests on materially different
   systems and adverse cases. Improvements require review and release before
   adoption under the [area upgrade rules](versioning-specification.md#partial-maintenance-and-area-upgrades).
   Provenance for unchanged knowledge must remain intact. A new method or
   package revision neither rewrites prior Corpora nor requires exploration in
   every repository.

## Cases That Test The Approach

The following cases test the methodological choices, not facts about a
particular repository. Later workflow qualification should exercise these
distinctions with bounded source examples.

| Case | Failure exposed | Required response |
| --- | --- | --- |
| A template asks for a state owner, and the assistant names the database because it stores the bytes. | Templates alone lose the judgment that distinguishes authority from storage. | Capture and exercise the local identification method alongside the representation. |
| A second system maintains state through an event log or memory rather than the tables found in the exploratory system. | A representation mistakes one implementation shape for a universal requirement. | Model the supported state meanings and mechanisms; revise the reusable contract if it cannot express them without invented facts. |
| State analysis reveals that a worker treated as an internal component has independent authority over durable transitions. | A rigid perspective-by-perspective completion order freezes a premature architecture boundary. | Return the evidence to the Architecture owner and reconcile the affected state, interface, and subsystem Claims. |
| Domain and Subsystem Design both use “job,” but mean a requested outcome and one execution attempt respectively. | Matching labels erase different concepts. | Preserve distinct identities and express their relationship; do not merge by name. |
| A caller invokes a reusable service that owns its own state and recovery behavior. | Bottom-up aggregation assigns all reachable responsibilities to the caller. | Preserve typed delegation and ownership; aggregate only when the combined meaning is independently justified. |
| A new system has no Corpus but the required Semantic Areas and workflows are already established. | Treating exploration as mandatory per system prevents direct reuse. | Start established fresh construction and create system-specific entries; reopen method development only for demonstrated gaps. |
| A pass produces no edits while an unsupported interaction or unresolved reference remains. | Apparent convergence is mistaken for completion. | Evaluate coverage and finding dispositions, preserve the gap, and withhold any acceptance it prevents. |
| A compact pass inventories every file but has not examined a required subject. | Source inventory is mistaken for subject or behavioral coverage. | Report the inventory as complete and the required examination as unfinished. |
| A compact subject is examined, its retained rules are supported, and irrelevant implementation detail is deliberately uninvestigated. | Exhaustive behavioral coverage is imposed on compact completion. | Preserve the omitted scope and limits; evaluate completion against the compact method without asserting absence. |
| Independently maintained model entries share a name but state differently scoped rules. | Naming alignment is mistaken for equivalent claims or transferable acceptance. | Compare propositions, scope, authority, and support; retain qualified correspondence and independent review records. |
