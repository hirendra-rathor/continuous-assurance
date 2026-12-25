# Modeling Methodology Development

Lifecycle status: [`proposed`](../../../guidance/foundations/governance/artifact-lifecycle-and-review.md#four-independent-axes).

Review status: [`pending-review`](../../../guidance/foundations/governance/artifact-lifecycle-and-review.md#four-independent-axes).

This workflow adopts
`guidance/foundations/governance/artifact-lifecycle-and-review.md`
as the contract for its own lifecycle and review metadata.

## Result And Consumer

- Workflow responsibility: `workflow-development`.
- Execution mode: `interactive`.
- Delivery form: `repository-native`.
- Result: one new or materially revised Semantic Area and its world-independent
  local modeling methods, exercised and refined through a complete model of
  the declared slice in one selected world.
- Consumer: the Human model owner who decides whether the methodology is fit
  for reuse and whether the populated model is an acceptable account of the
  selected world and slice.

## Operating Context

The executing agent acts as a modeling-methodology developer. It works across
three distinct layers: this workflow governs how a modeler is developed; the
resulting Semantic Area contract and local methods supply the reusable modeler;
and the populated corpus is the model of one selected world. Its population is
the primary execution evidence that the modeler can discover, represent,
connect, and maintain the knowledge its consumers need.

One run develops and exercises one emerging modeler directly. It does not
invoke independently governed artifact workflows or own a multi-workflow
program. Local methods preserve the information and reasoning needed to
recognize accepted concepts. A later, separately authorized Workflow Design
run packages their invocation, scheduling, completion, and handoffs. Joint
discovery and synthesis, cross-Perspective reconciliation, and independent
review may combine local methods from several areas. Their reusable procedures
belong to those later workflows; this run's interactive development program
only organizes the current exploration and population.

The Human owns the model boundary, every load-bearing topology and stage gate,
the final fitness decision, and any authority cutover. The agent owns bounded
discovery, evidence-backed drafting, synchronization of the methodology and
model, and validation. Deterministic tools establish structural conformance;
they do not decide semantic truth, methodology fitness, or Human acceptance.

## Required Reading And Input

### Shared Foundations

- `guidance/foundations/foundation-routing.md` — selects the
  foundations and representation profiles required by the decisions made
  during the run.
- `guidance/foundations/core/repository-invariants.md` — governs
  evidence, scope, gates, artifact roles, durable boundaries, validation, and
  assistant-neutral instructions.
- `guidance/foundations/modeling/modeling-and-representation.md` —
  governs semantic discovery, concept and relationship boundaries, evidence
  support, competency questions, and representation selection.
- `guidance/foundations/modeling/representation-quality.md` — routes
  every durable representation selected during the run to its applicable
  generic and specialized quality profiles. Read only the profiles selected
  for the accepted surfaces.

### Workflow-Specific Contracts

- `product/AGENTS.md` — routes required product context;
  its Modeling Approach Specification governs paired exploration, capture of
  local methods, and later workflow development.
- The selected modeler's `modelers/<modeler>/semantic-areas/README.md` and
  `contracts/continuous-assurance/authoring/semantic-area/main.md` — govern
  placement and recording of the area package. Use the linked model, profile,
  Facet-layout, local-method, artifact-topology, and manifest templates as their
  shape owners; follow the guide's rules for explanatory views.
- The selected Assurance Corpus repository's `AGENTS.md`, `README.md`, registry,
  and selected repository and branch records — govern corpus placement,
  source identity, provenance, and delivery. Resolve these at invocation and
  limit corpus reading to the approved source-repository and branch scope.
- `src/continuous_assurance/contract_validation/README.md` — locates the
  area-validation modules and their contracts; the sibling `AGENTS.md` selects
  focused checks and explains their coverage limits.
- `guidance/preferences/preference-routing.md` — selects only the
  engineering preferences required when the chosen model slice also owns a
  software-engineering output.
- The most specific applicable `AGENTS.md`, selected Semantic Area model,
  profile, local-method and explanation entry points, model-corpus entry point,
  accepted semantic authorities, and
  exact source locators selected at invocation — specialize the run without
  becoming generic requirements of every generated modeler.

### Invocation Input

Input source: the active Human task and subsequent live exchange. Do not
require a workflow-local input file.

Required supplied values:

- the world to model and its boundary, including one or more exact evidence
  locators;
- one modeling slice, such as domain concepts, architecture, state or
  lifecycle, subsystem structure, policy, process, boundary contracts, or
  verification; and
- the completeness boundary that distinguishes a pilot from the complete
  result expected from this run.

The initial request may state only an intent such as “model this world.” In
that case, elicit the missing slice and completeness boundary during the live
invocation confirmation. Do not silently fix either choice from prominent
source material or the executor's general knowledge.

Conditionally required values:

- the current Semantic Area, corpus, or semantic-authority locator for a
  `revise` run, including one that extends, reconciles, or replaces existing
  knowledge; and
- a Human constraint that fixes personas, review priorities, representation
  preferences, scope exclusions, or a stop boundary when repository contracts
  cannot derive it.

Derived values confirmed before repository edits:

- `create` or `revise` mode;
- the result's Human decision owner and the accepted participant or persona
  model that supplies competency questions;
- governing, reference, realization, verification, and derived source
  surfaces;
- neighboring semantic owners and any existing authority that must remain
  governing during shadow development;
- one bounded generality-test basis: an exact second-world evidence or model
  locator, or a Human-approved synthetic structural variation used only to
  falsify universal assumptions rather than to assert facts about another
  world;
- the Assurance Corpus repository and remote, modeled system, monitored source
  repository identity, source branch and analyzed revision, and proposed corpus
  root from that repository's registry and placement rules;
- proposed Semantic Area and corpus deliverable paths, both task branches and
  base refs, and the Assurance Corpus worktree path;
- the positive read and write boundaries and applicable repository delivery
  instructions; and
- the initially selected representation profiles and available deterministic
  validators and renderers, with the exact per-artifact validation matrix
  returned to the Human topology gate.

Present the supplied and derived values in a compact confirmation and wait for
the Human to correct or approve them. Explicitly include approval of the corpus
repository, system, source scope, destination, and worktree before writing
corpus content. Confirmation authorizes discovery and worktree preparation;
it does not approve candidate facets, artifact topology, model content, or an
authority transition.

## Ownership And Boundaries

- Read boundary: the selected repository instructions; exact source locators
  and semantic authorities; the selected Semantic Area and corpus for the
  selected slice; neighboring models only where an ownership or reference
  relationship must be resolved; and exact Human feedback or review evidence
  supplied for this run.
- Write boundary: the Human-approved Semantic Area package, its local methods
  and explanations, and adjacent routing in Continuous Assurance; the approved
  system scope, registry or context records, and populated artifacts in the
  Assurance Corpus worktree; and optional task-local scratch files.
- Output-shape owner: the Semantic Area authoring kit owns the area-document
  shapes, including the local-method outline and filling guidance; the accepted
  area's profile and bound Facet templates own populated layouts.
  The topology gate selects applicable forms and boundaries within those
  contracts; it does not replace them.
- Instruction ownership: `main.md` owns the complete executable procedure.
  `design.md` is a non-runtime review and maintenance aid that explains the
  three-layer design and responsibility split; it never supplies missing
  execution guidance.
- Non-goals: model several independent slices in one run; alter the modeled
  world or its governing sources; invoke another workflow; redesign an
  accepted persona model as a side effect; formalize additional schemas,
  validators or vocabularies before a named consumer and
  Human gate justify them; or infer acceptance, lifecycle promotion, semantic-authority
  transfer, or removal of an existing definition.

## Reusable Outputs And Placement

Develop one area package under `modelers/<modeler>/semantic-areas/<area>/`.
Keep the workflow that develops it in workflow machinery and the selected
world's populated Perspective in its Assurance Corpus repository.

| Output | Responsibility |
| --- | --- |
| `semantic-model.md` | Competency questions, Facet and Aspect meanings, multiplicity, relationships, dependencies, and semantic boundaries. |
| `representation-profile/main.md` and bound Facet templates | Field meanings and declarations, authoring layouts, encodings, evidence and qualification forms, and supporting review layouts. |
| `local-methods/main.md` and facet methods | Evidence needs and reasoning for recognizing, distinguishing, grouping, and evaluating the accepted knowledge. |
| `explanations/main.md`, artifact topology, traceability, and focused diagrams | Reading routes and synchronized views of semantic distinctions, artifact boundaries, and reasoning connections. |
| `validation-policy/` and `manifest.yaml` | Area identity, dependencies, file and policy bindings, and tested deterministic rules implementing the model and profile. |

1. **Definitions and reading routes.** The Semantic Model retains competency
   questions, accepted facet definitions, and cross-area ownership and
   dependency rules. Explanations make these usable without maintaining
   another definition inventory. An area's reading routes serve the Domain
   Modeler, Reviewer, and Implementer over the same knowledge.

2. **Representation profiles.** Keep generic representation-quality profiles
   selected through the foundations distinct from the area's Representation
   Profile. The former assess a chosen representation; the latter defines the
   area's authoring contract.

3. **Developing the area package.** Exploration may begin before these outputs
   are complete. Capture the model and profile as distinctions stabilize; bind
   policies when their requirements are defined and testable. Use the existing
   authoring kit and validation interfaces rather than introducing another
   schema or compiler.

4. **Candidate and publication status.** Report an incomplete or unsupported
   package as a candidate. Publication requires the contracts and integrity
   checks specified by the product; completing this run does not publish the
   corpus or release the area.

## Corpus Worktree And Paired Delivery

1. **Source repository and modeled system.** Resolve the source repository
   through the selected Assurance Corpus registry; retain its recorded
   identity rather than constructing a provider ID or guessing from a
   directory name. Identify the modeled system separately from repository
   identity.

2. **Corpus destination.** In a detached overlay using the current placement
   convention, propose
   `repositories/<repository-key>/branches/<source-branch>/` and the
   Perspective directories selected by the profile. Reuse an existing scope
   when it is the same system and source branch. Present any new registry
   entry, branch scope, or different placement as part of the destination
   decision.

3. **Worktree preparation and write boundaries.** After the invocation
   approval, fetch the approved corpus base and create an isolated Git
   worktree on a named task branch, or reuse a worktree already assigned to
   this run. Check its branch and working-tree state before reuse; preserve
   unrelated work and choose another path if it is occupied. Work on the
   approved non-main Continuous Assurance branch alongside that corpus branch.
   Read source repositories for evidence; the approved write destinations are
   the area package and corpus worktrees. If a repository or required worktree
   cannot be prepared, report the capability failure before dependent
   population.

4. At each coherent modeling checkpoint, validate and commit the affected area
   artifacts and populated corpus in separate atomic commits, then push each
   changed branch.

   1. Stage explicit deliverable paths and inspect the complete staged diff
      before every commit.

   2. Run checks that consume committed corpus revisions after making the
      local corpus commit and before claiming that checkpoint's validation is
      complete. Bind those checks to the selected corpus revision and
      Continuous Assurance resource revision; record unsupported forms and
      failures without claiming corpus conformance.

5. **Pull requests and the stage handoff.** Create or update a PR in each
   changed repository and cross-link the pair. Identify the corresponding
   commit in each repository, the source revision, area versions, and
   validation results in the stage handoff. If one side is unchanged, identify
   its existing revision. A run that changes both repositories hands off both
   PRs.

6. **Recovering a partially delivered pair.** Git does not commit across both
   repositories atomically: keep a partially delivered pair explicit and
   resume the missing commit or push without repeating completed work.

7. **Incomplete results and failed delivery.** Use draft PRs for coherent
   incomplete results and report a failed delivery operation with the local
   commits retained.

8. **Commit history and merge authority.** Preserve individual modeling
   commits. When preparing an authorized final rebase, fetch both bases,
   rebase each changed task branch, resolve conflicts, and revalidate the
   affected paired result. Refresh commit references and PR validation
   evidence after history changes; use a lease when updating a rebased remote
   branch. Hand off both PRs for a merge that retains the commits, including a
   merge commit when requested. Delivery and rebase do not authorize merge.

## Intermediate Work

1. **Working records and commit history.** Use the conversation for candidate
   facets, source inventories, exploratory schedules, working coverage,
   reconciliation ledgers, and transient review or validation output. When
   these become too large to manage reliably in context, consider scratch
   files outside both deliverable worktrees. Scratch storage is optional;
   intermediate files must never enter a commit. Before handoff, inspect the
   paths introduced by every task commit, not only the final tree.

2. **Lasting evidence and Human decisions.** Preserve lasting evidence,
   accepted rationale, qualifications, and unresolved knowledge in their
   owning model or corpus artifacts. Keep Human decisions and the paired
   review basis in the task and PR handoffs.

3. **Migration records.** Temporary migration progress is not another Semantic
   Area artifact; an accepted ownership change updates the governing
   definitions and references while the working ledger remains uncommitted.

## Local Method Capture

The consumer is a later modeler or workflow developer who needs to identify
instances of accepted concepts without reconstructing the exploratory
conversation.

1. **Area entrypoint.** Follow the
   [Semantic Area authoring guide](../../../contracts/continuous-assurance/authoring/semantic-area/main.md#filling-the-markdown-templates)
   when capturing the area entrypoint, including its shared basis and
   per-Facet granularity and investigation summaries. Keep the detailed
   reasoning in each Facet method and revise its entrypoint summary when that
   reasoning changes.

2. **Facet method.** Author each facet method from the
   [Local method template](../../../contracts/continuous-assurance/authoring/semantic-area/local-method.template.md).
   Follow its filling guidance, retain its section order, and resolve its
   model, profile, and shared-basis links from the resulting area document.
   Keep the method centered on its competency question; the template supplies
   the outline, while population and review establish the reasoning recorded
   within it.

3. **Inputs to a decision.** Record input needs at the decision that consumes
   them. A reference to an entire upstream Perspective is insufficient when
   the method needs only a participant identity, authority allocation, or
   outcome condition. Identify the owner and meaning required, permit
   qualified candidate knowledge where the governing contract allows it, and
   state what cannot be concluded until it is resolved. Information
   dependencies do not prescribe an order for completing Perspectives.

4. **Evidence for recognition.** Explain the inference connecting evidence to
   a concept; neither a list of template fields nor a search for matching
   source names preserves that reasoning.

5. **Contract boundaries and source-specific examples.** Reuse the accepted
   semantic and representation contracts by reference. Do not copy field
   declarations, require historical table layouts, add Aspect kinds, or
   promote explanatory relationships into registered predicates. Describe
   source-specific arrangements as examples rather than required system roles.

6. **Adapting earlier methods.** When adapting an earlier methodology, map
   each retained distinction to its current semantic owner and profile
   location before reusing the instruction. Preserve useful recognition and
   review rules, resolve conflicts in favor of the current governing contract,
   and return missing reusable meanings to the Human semantic gate. Historical
   facet counts, corpus paths, migration state, and development stages do not
   become local-method requirements. Keep the comparison task-local under
   Intermediate Work.

## Procedure

### 1. Confirm The Modeling Run

1. Classify the run as `create` or `revise` and verify that one world, one
   modeling slice, and one completeness boundary define a coherent result. Use
   `revise` whenever the run changes an existing Semantic Area or corpus,
   including by extending coverage, reconciling competing knowledge, or
   preparing a replacement and authority cutover.

   If the Human supplied only the world-modeling intent, identify the smallest
   plausible slice choices from the stated objective, available source and
   repository context, and the executor's relevant general knowledge. Mark a
   choice derived from general knowledge as a proposal rather than evidence
   about the selected world, and ask the Human to select or redefine one
   before continuing.

2. Resolve the proposed source locators and Semantic Area, corpus, and
   neighboring-owner paths, then read the applicable routing instructions.

3. Identify the current semantic authority for the selected knowledge. Treat
   source documents, code, schemas, diagrams, and existing corpora as evidence
   according to their actual authority; do not infer authority from detail,
   age, file format, or realization proximity.

4. Present the invocation confirmation required above.

**Human gate — run boundary:** Does the confirmed world, slice, completeness
boundary, consumer, evidence boundary, authority basis, generality-test basis,
and the proposed corpus repository, system, source branch, destination, and
worktree define the intended run? Stop before discovery or worktree preparation
if the Human does not approve this basis. Once approved, prepare the worktrees
as specified in Corpus Worktree And Paired Delivery; population still waits
for the facet and topology gates.

### 2. Discover The Decision Surface And Candidate Facets

1. Inventory source surfaces by their role in the run: governing semantic
   authority, current-state reference, realization evidence,
   verification evidence, presentation or derived view, neighboring model, or
   existing method guidance. Keep the inventory task-local under Intermediate
   Work; accepted evidence and qualifications belong in the resulting artifacts.

2. Classify support for every load-bearing descriptive premise as exact,
   adjacent, contradictory, or unknown. Source terms and existing document
   structure are discovery evidence, not an automatically accepted ontology or
   artifact topology.

3. Preserve the accepted participant or persona model. For each consumer,
   identify the decisions the model must support and express them as competency
   questions. Do not add, merge, or rename personas merely because the current
   slice exposes another reading route; return a proposed participant-model
   change as a separate Human decision.

4. Derive candidate facets by clustering semantic units that share a coherent
   ownership question. Test each facet against:

   - stable identity and definition;
   - evidence and provenance boundary;
   - change and lifecycle locality;
   - canonical knowledge owner;
   - Human review locality;
   - relationship topology and traversal needs;
   - competency-question coverage; and
   - downstream consumption or realization.

5. Split candidates that hide independently reviewable meanings and merge
   candidates whose separation would create artificial units. Do not copy the
   facet list or stage structure of an earlier methodology merely because the
   earlier world or slice appears similar.

6. Map every competency question to the candidate facets and relationships
   expected to answer it. Mark an intentional exclusion or precise unresolved
   question instead of inventing a facet to create apparent completeness.

   After the semantic gate, capture accepted questions and kinds in the
   Semantic Model while keeping the candidate comparison uncommitted.

7. Exercise the candidate set against one representative situation and one
   materially different situation. Include a nominal and a failure, unknown,
   blocked, or absent case when that distinction changes the model. These
   selected-world exercises test facet coverage; they do not replace the
   second-world generality test bound at invocation.

**Human gate — facet discovery:** Are the slice terminology, competency
questions, candidate facets, independence boundaries, explicit exclusions,
and neighboring-owner assumptions acceptable as the semantic basis for
artifact-topology design? Do not author facet templates or populate the model
before this gate.

### 3. Settle Artifact Topology, Ownership, And Representations

1. Define the permanent model-corpus boundary and any bounded concern study,
   scenario, current-state reference, aggregate, or derived review view.

   1. Admit an atomic entry when it has independently useful identity,
      meaning, relationships, or lifecycle.

   2. Admit a composite only when its composition is reusable outside the
      originating scenario. Keep scenario-dependent compositions with the
      scenario or concern that makes them true.

2. Assign each canonical claim to one semantic owner. A neighboring
   perspective may reference the claim or explain how it is satisfied, but it
   must not maintain a second definition. Define reference direction,
   cross-perspective relationships, and the route for returning a contradiction
   to its owner.

3. When accepted material currently owns knowledge that belongs in the new
   topology, use a shadow-and-cutover strategy unless the Human selects another
   migration contract:

   - create a fresh slice-native model without repeating a fresh investigation;
   - use the accepted material as a coverage and reconciliation source;
   - reconcile claim by claim throughout population;
   - keep the current artifact authoritative while the replacement is shadow
     or candidate knowledge; and
   - trim, redirect, or transfer authority only through a final, explicit Human
     cutover decision after replacement coverage is accepted.

4. **File granularity and shared context.**

   1. Define file granularity by semantic integrity, change locality, review
      locality, and navigation. Reserve a common location only when actual
      cross-slice consumers justify common ownership; do not promote material
      merely because it might be reusable later.

   2. Place applicability and shared context at the highest modeled boundary
      over which they remain invariant, and make lower-level artifacts inherit
      or link to that context instead of rebuilding a local context from
      memory.

5. **Methods, explanations, and populated layouts.**

   1. Align each facet method with its model-defined concern and link its
      bound profile layout. Keep instructions in `local-methods/` and every
      authoring template for populated knowledge in `representation-profile/`.

   2. Place area-specific semantic explanations in `explanations/`, using the
      authoring guide and artifact-topology template. Share a common artifact
      topology beside the area directories when their artifact structure is
      the same. Explain subject and composition boundaries, persona reading
      routes, and traceability connections that help reviewers inspect support
      and missing knowledge. Link every view to its Markdown owner.

   3. Use the current profile for instance filenames and structure rather than
      inheriting a predecessor's topology.

6. Select representations from the consumer's decision surface and knowledge
   shape, then read the profiles routed by `representation-quality`:

   - use prose for explanation and rationale;
   - use registers, tables, or matrices for explicit collections and
     comparisons;
   - use mind maps for conceptual grouping;
   - use sequences or timelines for temporal interaction;
   - use state machines for state and transition validity; and
   - use graphs for identity, many-to-many relationships, traceability, or
     traversal.

7. State which surface carries complete semantics and how other surfaces
   reconcile.

   1. Treat a Mermaid source as a secondary derived review surface only when a
      named deterministic projection can recompute it from declared inputs.

   2. When an author or agent directly curates the Mermaid source, explicitly
      classify it in the target package as a subordinate authored projection:
      state that Markdown carries complete semantics, identify which visual
      selection or arrangement judgment the Mermaid source owns, and resolve
      every semantic conflict back to Markdown.

   Do not infer a generator from the file extension or call a manually
   maintained source derived merely because its rendered output is secondary.

8. **Diagram placement, authority, and notation.**

   1. Keep reusable semantic diagrams in the area's `explanations/` directory.
      Keep populated system diagrams beside their corpus Markdown and a
      corpus-wide map beside the corpus entry point.

   2. When Human intent is first expressed visually, record its accepted
      meaning in the governing Markdown before downstream work relies on it.

   3. Use Mermaid subgraphs only for grouping; every navigable edge terminates
      at a concrete modeled node rather than a visual region. Let a
      single-kind group carry the kind so individual node labels do not repeat
      it.

9. Bind the Semantic Area outputs and their readiness requirements. Decide
   whether additional lifecycle metadata, schemas, closed vocabularies,
   validators or projections are needed. Defer
   additions beyond the area contract unless a named consumer, stable semantic
   contract, and Human decision justify their maintenance cost.

10. Define an exact validation matrix for every proposed artifact family. For
    each mechanically decidable property, name the owning contract or tool,
    the available command, the affected paths, and the failure disposition.
    When no focused validator exists, bind only direct checks supported by
    available parsers, renderers, or link resolvers; record the remaining
    validation gap instead of inventing a schema or treating Human semantic
    review as a deterministic check.

**Human gate — topology and representation:** Are the canonical owners,
artifact families, permanent and bounded boundaries, file granularity,
relationship directions, representation authority, review surfaces,
migration controls, validation matrix, and deferred formalization decisions
acceptable? This gate fixes the shapes later stages may populate; it does not
accept model content.

### 4. Build The Development And Review Program

1. Keep three units distinct:

   - a **facet** owns one kind of knowledge and its authoring contract;
   - a **stage** orders work whose dependency must be resolved together; and
   - a **review cycle** groups results that answer one cohesive Human decision.

2. Group accepted facets by semantic dependency and Human decision surface.
   Do not create one stage per facet or copy the stage count of a prior slice.
   Prefer a small number of diagram-centered review cycles that a Human can
   evaluate without approving an incoherent bundle.

3. Plan an initial vertical slice when the representation or facet boundaries
   still need execution evidence. Select contrasting source shapes or modeled
   elements so the pilot tests generality rather than only the easiest path.
   Identify the later scale-out stages required to cover the complete declared
   slice; a successful pilot is not a terminal result.

4. Give every substantive stage these outputs:

   - updated Semantic Model, profile layouts, and local methods for the facet
     bundle, with policy bindings and tests as its rules become enforceable;
   - populated world-specific model entries for the same facet bundle;
   - synchronized Human review surfaces and an explicit review order;
   - source coverage, cross-facet, and reconciliation updates;
   - results from the exact applicable validation-matrix commands and bounded
     semantic self-review; and
   - one exact Human decision that controls continuation.

5. Collect realization and verification evidence wherever discovery needs it;
   settle the semantic target before claiming what an implementation realizes
   or evidence verifies.

6. Add an integrated corpus and local-method review after individual bundles.

7. Add a distinct cutover stage when accepted knowledge will change canonical
   owner.

8. Define completion criteria separately for the modeler, the model, and their
   agreement. State every Human stop boundary in the program.

**Human gate — development program:** Are the facet bundles, dependency order,
pilot and scale-out boundary, diagram-first review cycles, reconciliation lane,
completion criteria, and stop points acceptable? Keep the exploratory program
task-local under Intermediate Work. Later workflows choose their execution
order from the local methods' information needs and may combine Perspectives;
the current program does not become their reusable procedure.

### 5. Author And Exercise Each Stage Together

For each accepted stage, perform the following bounded cycle:

1. Author only enough of the area contract and local methods to guide the
   stage's population, following Local Method Capture.
   State how an executor discovers, distinguishes, names, relates, supports,
   represents, and validates each facet's units. Use world-neutral semantic
   roles in templates. World-specific examples may illustrate the method but
   cannot become required concepts, fields, participants, technologies, or
   relationships.

2. Test the reusable instructions against the second-world generality basis
   accepted at invocation.

   1. When the basis names an evidence or model locator, inspect only that
      bounded surface and preserve its actual authority.

   2. When the Human approved a synthetic structural variation, use it only as
      a counterexample to a universal requirement, never as descriptive
      evidence about another world.

   Make an element optional, rename it, or move it into the populated model if
   the second world would have to invent knowledge merely to satisfy the
   methodology. Do not add optional machinery to the populated model when its
   sources do not support it.

3. Populate the selected world's model through the emerging instructions.

   1. Reuse permanent entries before creating new ones, keep scenario-local
      facts bounded, preserve contradictions and gaps, and distinguish
      intended, realized, observed, verified, and currently limited knowledge
      when those distinctions apply.

   2. Keep the artifact at its owning abstraction level: an upstream model
      must not assume a downstream allocation, mechanism, representation, or
      provider, and scope comparisons must use neighboring knowledge at the
      same level.

   3. Introduce a dense artifact with a concise statement of its purpose and
      modeled result before structured detail, without selecting a mechanism
      the facet does not own.

4. When the stage maps knowledge to a concrete realization, classify each
   source anchor by its actual medium, technology, or construct and separately
   state the semantic relationship it supplies, such as representation,
   enforcement, realization of a change, delegation, or an unresolved mapping.
   Use the accepted facet vocabulary rather than treating those examples as
   mandatory predicate names. Do not use a catch-all label whose meaning
   changes among those relationships.

5. Capture the information and reasoning actually needed during population,
   including distinctions exposed by failed or ambiguous identifications.
   Reconcile the local methods, model, profile, and policy with the populated
   result immediately. A populated artifact that forces guessing, hides a
   semantic distinction, or cannot answer its mapped
   competency questions is evidence of a methodology defect, not merely a
   corpus-writing inconvenience.

6. Produce the accepted Mermaid and other Human review surfaces. Review the
   rendered surfaces for semantic direction, labels, grouping, clipping,
   concrete endpoints, and agreement with the authored authority.

7. Run the exact applicable commands from the accepted validation matrix, then
   the bounded author self-review below. Report a property with no available
   checker as an explicit validation gap rather than silently inventing a
   command or claiming that property passed. Repair only within the accepted
   stage shape and rerun affected validation.

8. Deliver the checkpoint in both repositories through Corpus Worktree And
   Paired Delivery. Include only final-product artifacts in each commit.
   Delivery for review does not imply Human acceptance or semantic-authority
   transfer.

9. Present a stage checkpoint containing:

   - the facet bundle and Human decision it supports;
   - Semantic Area, local-method, profile, and explanation paths changed;
   - populated model paths and bounded coverage;
   - review surfaces in recommended order;
   - reconciliation changes and remaining authority;
   - validation results, evidence gaps, and unresolved dependencies;
   - both repository revisions and PRs, including any incomplete delivery; and
   - the exact Human gate question.

**Human gate — stage result:** Does the populated model express the accepted
facet semantics correctly, and do the resulting artifacts demonstrate that
the generic instructions and representations are fit for the next stage? Stop
at this gate unless the Human explicitly approved continuation in advance.

#### Route Review Feedback To Its Owner

Treat Human feedback as evidence about one or more layers. Account for every
finding without treating the reviewer's proposed wording as automatic semantic
authority.

| Finding class | Canonical owner and response |
| --- | --- |
| Incorrect, unsupported, or incomplete fact about the selected world | Correct the populated model and its support or gap record. Change the methodology only when the defect arose from reusable guidance. |
| World-specific assumption in reusable instructions or templates | Generalize or narrow the methodology, test it against a different world, and update affected populated artifacts. |
| Missing reusable meaning or ambiguous concept boundary | Return to the Semantic Model owner and the applicable semantic gate; synchronize affected methods, profile declarations, policies, and populated entries after acceptance. |
| Missing information need or incorrect identification rule | Repair the local method and exercise the affected concepts again. |
| Ambiguous field or unusable review shape | Repair the Representation Profile and synchronize affected templates, diagrams, policies, and populated entries. |
| Candidate rule shared by several independently owned workflows | Keep the current repair within the methodology and hand the broader candidate to `modeler-factory/workflows/instruction-capture/main.md`; do not edit a shared foundation outside this run's write boundary. |
| Contradiction or missing decision owned by a neighboring perspective | Preserve the current artifact's authority, record the exact dependency, and return it to the neighboring owner or Human. |
| Deterministic parser, renderer, schema, or validator defect | Classify it at the tool or contract owner. Do not hide it with compensating model prose. |

Apply feedback to the smallest canonical owner that prevents recurrence.

1. **Changes to generic guidance within the accepted topology.** When one
   correction changes generic guidance but preserves the accepted canonical
   owners, artifact families, required field and relationship contract,
   representation authority, and file topology, update every already-populated
   entry whose meaning or shape it governs before returning to the Human gate.

2. **Proposed topology amendments.** When a finding would change any of those
   load-bearing topology decisions, stop population and present the exact
   proposed amendment at a reopened topology and representation gate. The
   feedback authorizes diagnosis and an amendment proposal; it does not by
   itself approve an unspecified replacement shape. Include the amendment's
   exact effect on the accepted stage dependencies, outputs, and review
   grouping.

   After the Human accepts the topology amendment, reopen the
   development-program gate when any of those program decisions change; do not
   resume population until the Human accepts the revised program. Then
   synchronize every affected template, diagram, and populated entry, rerun
   applicable validation, and return to the stage-result gate.

   A wording correction, supported fact correction, or value within an already
   accepted open field does not reopen topology merely because it changes
   content.

### 6. Complete The Declared Slice Coverage

After the pilot gate, or the initial stage-result gate when the accepted
program has no separate pilot, apply the accepted facet contracts across the
entire completeness boundary.

1. Use a coverage inventory that maps source surfaces, competency questions,
   facet entries, relationships, review views, realization anchors, and
   verification evidence as applicable. Keep the inventory task-local under
   Intermediate Work. Record the lasting source basis, accepted scope, and
   qualifications in the owning corpus artifacts.

2. Exercise heterogeneous parts of the world. A central, narrative-rich area
   and an interaction-oriented area expressed through diagrams, data, or a
   concrete realization often expose different methodology defects; select
   the contrasts supported by the actual source landscape.

3. Reuse canonical concepts and relationships rather than rebuilding context
   for each concern. Add a new permanent entry only when its identity and
   meaning survive the concern that discovered it.

4. Continue the stage cycle until every in-scope competency question is
   answered, intentionally excluded, or bound to a precise evidence or
   dependency gap, and every in-scope source region has an explicit
   disposition.

5. Do not equate complete extraction with a claim that the modeled world is
   complete or correct. A complete model may contain unsupported claims,
   realization gaps, unverified properties, or unresolved choices when their
   status and consequence are represented accurately.

### 7. Integrate The Modeler And Model

1. Reconcile terminology, identities, relationship direction, source support,
   navigation, and canonical ownership across all accepted facets. Remove
   duplicated definitions and retain typed references to neighboring owners.

2. Verify forward navigation from intent or other upstream knowledge through
   design, realization, and verification where the slice owns those links.
   Verify reverse navigation from a changed source or realization anchor to
   the affected claims, decisions, scenarios, and evidence.

3. Re-run the competency questions against the complete corpus. Test both
   Human review paths and Assistant retrieval paths without creating separate
   semantic stores for different personas.

4. Confirm that every populated artifact can be explained by the methodology
   that governs it and that every required methodology instruction affects a
   real authoring, review, validation, or maintenance decision.

5. Exercise recognition on a bounded example using only the accepted area
   contract, local methods, source evidence, and supplied upstream knowledge.
   Include one misleading source label or missing-input case. Confirm that the
   method exposes the gap or distinction without relying on this run's
   conversation, historical stage sequence, or non-runtime design notes.

6. Complete the reconciliation ledger when the run shadows accepted knowledge.
   Present coverage equivalence, intentional semantic changes, unresolved
   differences, downstream reference effects, and proposed redirects or
   removals. Do not perform the cutover at this step.

7. Run the complete deterministic and semantic validation defined below and
   assemble a final diagram-first review route.

**Human gate — integrated result:** Is the complete model slice an acceptable,
source-supported account of the selected world; is the methodology
sufficiently world-independent and executable for another world; and are the
two products synchronized? When migration is in scope, ask separately whether
the Human authorizes semantic-authority transfer, reference updates, and removal
or trimming of the predecessor.

**Cutover execution.** Do not perform the cutover stage during pre-cutover
population.

1. After that separate cutover authorization, execute the planned cutover
   stage within its accepted paths. Apply the reconciled reference updates and
   authorized predecessor changes, synchronize review surfaces, rerun affected
   validation, and return the result to the Human stage-result gate.

2. If authorization or an affected path remains unsettled, preserve the
   candidate and report the required Human decision before changing authority.

A completed migration requires disposition of the cutover stage as well as
acceptance of the integrated candidate.

### 8. Determine The Run Outcome And Hand Off

Report one of these outcomes without converting a Human recommendation into an
artifact status:

- **Completed:** every accepted stage and full-slice coverage criterion is
  satisfied, deterministic and semantic checks pass, and the Human has made
  the final methodology-and-model decision.
- **Human decision required:** a load-bearing gate remains open. Preserve the
  coherent branch and name the exact decision and affected paths.
- **Dependency unresolved:** a required source, neighboring semantic decision,
  authority owner, or external capability lies outside the write boundary.
  Preserve supported partial work and name the bounded dependency.
- **Validation failed:** a deterministic check remains red. Preserve the
  diagnostic changes, report the command and defect, and do not present the
  result as ready for acceptance.
- **Execution capability failed:** a required repository, rendering, delivery,
  or inspection capability could not complete. Distinguish this from a
  semantic or Human decision.

When a known unsupported profile form causes deterministic checks to fail,
report **Dependency unresolved** if the required implementation lies outside
the write boundary, with the failing diagnostics and unexecuted checks as
supporting evidence. Use **Validation failed** for defects in supported inputs
or an in-scope check that remains red. Neither outcome establishes conformance.

## Bounded Author Self-Review

- **World independence:** Do the methodology and templates describe how to
  discover knowledge rather than requiring concepts, roles, technologies,
  scales, or failure paths that exist only in the populated world?
- **Semantic identity:** Do names preserve distinct modeled entities instead
  of manufacturing compound identities from stacked qualifiers, and do
  subject-predicate-object statements use nouns and predicates of compatible
  semantic kinds? Are descriptive names the primary Human review labels rather
  than unexplained ordinal identifiers?
- **Responsibility clarity:** Are actor-owned jobs distinct from capabilities,
  constraints, exclusions, resources, zones, boundaries, failure domains,
  observations, and outcomes?
- **Structural inspectability:** Does each table or register address one crisp
  concern, and are mechanically decidable distinctions such as kind,
  direction, source, predicate, target, initiator, receiver, or status explicit
  rather than recoverable only from prose?
- **Representation fitness:** Does every diagram type match its question, live
  in its area explanation or corpus scope, use concrete edge endpoints, avoid
  redundant kind labels, render successfully, and reconcile with the authored
  authority?
- **Evidence and ownership:** Is every durable descriptive claim supported at
  its stated specificity, and does each definition remain with one canonical
  slice while neighboring artifacts use typed references? Are source-support
  classifications distinct from lifecycle, review, and semantic-authority
  status?
- **Abstraction integrity:** Does each slice state only the decisions it owns,
  compare scope at the same abstraction level, and avoid importing downstream
  mechanisms or current realizations into an upstream model?
- **Coverage honesty:** Are pilot, full-slice coverage, realization
  completeness, verification sufficiency, and semantic acceptance kept as
  separate claims, with all gaps and stop boundaries visible?
- **Method sufficiency:** Can a later modeler identify each applicable concept,
  distinguish its neighbors, obtain the information it needs, and record a
  supported result or qualified gap using only the local method and its
  referenced current contracts? Are grouping decisions about subjects kept
  distinct from the profile's Facet and Aspect identities?
- **Pair coherence:** Does model population expose and repair methodology
  defects, and can the complete methodology account for every populated shape
  without importing development-history context?
- **Delivery integrity:** Do the two PRs identify the paired revisions, and
  does every task commit contain only approved deliverables? Are intermediate
  records absent from the entire branch history?

## Lifecycle And Review

- Protocol application: this workflow definition alone adopts the Artifact
  Lifecycle and Review Protocol. A Semantic Area, model corpus, or later
  formal workflow adopts lifecycle or review
  metadata only through its own explicit contract and Human decision.
- Review path: the author performs the bounded self-review after deterministic
  validation. The invoking Human independently reviews each semantic gate and
  the final paired result, using the populated artifacts and their visual
  review surfaces as the primary evidence that the methodology works. A later
  Workflow Machinery Review or artifact-specific independent review may be
  invoked separately; this workflow does not invoke it.
- Human decision: the Human approves, revises, defers, rejects, or narrows each
  stage; decides whether the final methodology and model are fit; and alone
  authorizes lifecycle promotion, semantic-authority cutover, or merge.

## Validation And Handoff

Deterministic validation:

- Bind package checks to `validate_semantic_area(repository, package)` and
  document checks to `validate_area_documents(repository, package)` through
  the public APIs in `continuous_assurance.contract_validation.repository`.
  Their modules and supported inputs are documented in the contract-validation
  README. Record a concrete invocation for each accepted package in the
  validation matrix, and run its bound Rego tests with the existing policy
  test harness. `make validate-contract` runs the repository's focused
  contract checkpoint; it does not validate a selected external corpus.
- Confirm that the installed tooling supports the selected profile declarations
  before claiming model, template, or corpus conformance. Manifest and policy
  binding success does not establish declaration-loader support. Report
  unsupported forms and their affected checks as validation gaps or unresolved
  dependencies; do not rewrite an accepted profile to an older form merely
  to obtain a passing result. Mechanical checks do not evaluate recognition
  quality, evidence sufficiency, or Human acceptance.
- Validate the corpus from its approved worktree using the selected committed
  revision and the Continuous Assurance resource revision, following the
  [authoring checks guide](../../../docs/maintainers/check-system-model-files.md). Record its source
  and area selections; the area-package checks do not substitute for this
  corpus check. Repeat affected validation after either branch is rebased.
- Run `git diff --check --` with the exact accepted changed paths and check
  final new files for the same whitespace defects and a final newline.
- Run the narrowest Markdown link, heading, table-shape, YAML, schema,
  identifier, relationship, or package validator bound by the accepted
  validation matrix and required by the accepted topology and nearest
  governing contract. Disclose any property for which the matrix records no
  available focused check; do not claim it was validated.
- Render every changed Mermaid source through the repository's supported
  renderer and run any applicable SVG-adapter check. Visually inspect each
  primary Human review surface after its final render.
- Resolve every methodology-to-template, populated-artifact, neighboring-owner,
  source, and review-route link. Confirm that generated or relocated filenames
  follow the accepted topology and that no stale reference remains.
- Re-run the affected checks after every semantic correction. Use an aggregate
  repository target only when the governing contract requires it; record an
  unrelated aggregate failure without expanding the repair boundary.

Semantic completion requires all of the following.

1. The bounded author self-review passes.

2. Every accepted stage has a resolved Human disposition.

3. The complete-slice coverage inventory has no silent omission.

4. The modeler and model satisfy their separate completion criteria and agree
   with one another.

5. Every current authority, unresolved dependency, and proposed cutover remains
   explicit.

6. The final Human gate is ready for a decision.

Failure disposition: preserve coherent partial changes for unmet input,
non-owned dependencies, Human-decision waits, validation failures, and
capability failures. Identify the exact affected paths and the smallest next
action. Never describe a pilot, an unreviewed stage, a shadow corpus, a
validation-failing branch, or an unresolved cutover as complete or governing.

At handoff, identify the following.

- The Semantic Area, profile, local-method, explanation, and populated-model
  entry points.
- Both repositories, worktrees, branches, paired commits and PRs.
- Accepted scope and stage coverage, changed paths, review surfaces in order,
  and selected representation profiles.
- Validation commands and results, feedback findings and their dispositions,
  and source or ownership gaps.
- Current semantic authority, migration or cutover state, and actual lifecycle
  and review metadata.
- Residual risks and the exact Human decision or next bounded action.
