# Workflow Design

Lifecycle status: [`proposed`](../../../guidance/foundations/governance/artifact-lifecycle-and-review.md).

Review status: [`pending-review`](../../../guidance/foundations/governance/artifact-lifecycle-and-review.md).

This workflow adopts the
[Artifact Lifecycle and Review Protocol](../../../guidance/foundations/governance/artifact-lifecycle-and-review.md)
for its own lifecycle and review metadata.

## Result And Consumer

- Workflow responsibility: `workflow-development`.
- Execution mode: `interactive`.
- Delivery form: `repository-native`.
- Result: one new or materially revised artifact workflow, artifact
  authoring/review pair, or workflow-development workflow, with only the
  supporting files needed for that bounded instruction package.
- Consumer: the human who approves the proposed shape and later decides whether
  the completed workflow definition is fit for use.

## Operating Context

The executing agent acts as the workflow designer for one bounded instruction
package. It turns a human objective or exact revision concern into instructions
that another executor can follow without inheriting the design conversation,
while the human retains the decisions about package shape and final fitness for
use. The designer authors and tests the workflow definition; it does not
execute the target workflow or produce the target's governed domain result.

Every target workflow begins with enough accepted runtime context to tell its
executor what role it is performing, what responsibility it owns, why the
result matters, and where judgment, deterministic enforcement, and human
authority divide. Non-runtime rationale is preserved separately only when a
reviewer or maintainer has a durable need for it, so neither development history
nor explanatory architecture becomes an accidental runtime dependency.

## Required Reading And Input

### Shared Foundations

- `guidance/foundations/foundation-routing.md` — selects the smallest
  applicable foundation set and the exact representation-quality profiles.
- `guidance/foundations/core/repository-invariants.md` — governs
  repository boundaries, human gates, validation order, specification style,
  durable-output boundaries, and workflow authority.
- `modeler-factory/guidance/method/engineering-method.md` — supplies the
  consumer-driven, context-economical engineering principles used to choose a
  bounded workflow shape and review path.
- `guidance/foundations/governance/artifact-lifecycle-and-review.md`
  — governs lifecycle and review authority for this workflow and the workflow
  definition it produces.
- `guidance/foundations/modeling/modeling-and-representation.md` —
  read only when the target owns semantic or representation-fit decisions not
  already settled by its semantic models, schemas, or other specific runtime
  authorities.
- `guidance/foundations/modeling/representation-quality.md` and the
  exact selected profiles under
  `guidance/foundations/modeling/profiles/` — read only when the
  target owns the quality of a durable representation surface or contract.
  Name every profile whose representation surface is known at design time;
  when the target determines a surface during execution, encode the selector
  owned by `representation-quality` instead of loading every profile.

Populating, validating, reading, or reviewing a schema-governed instance does
not by itself select either modeling foundation or a representation profile.
Selection remains appropriate when the target workflow is explicitly delegated
a semantic or representation decision that its more-specific runtime
authorities leave open.

### Workflow-Specific Contracts

- `guidance/workflow-and-domain-artifact-dimensions.md` — classifies
  the target workflow's responsibility and execution mode.
- `modeler-factory/workflows/workflow-design/workflow.template.md` — owns
  the common shape of the target workflow-instruction package.
- `modeler-factory/workflows/workflow-design/design.template.md` — read only
  when the accepted package includes `design.md`; it owns the non-runtime
  execution-design shape and field-local guidance.
- `modeler-factory/workflows/workflow-design/workflow.template.yaml` — read
  when the target requires a manifest or this template is an accepted revision
  target; it owns the manifest shape and field-local guidance.
- The most specific applicable `AGENTS.md` and the existing target
  workflow-definition files, including `workflow.yaml` when present — provide
  target-specific routing, current ownership, and execution behavior.

Do not follow the target workflow's references into governed artifacts,
artifact templates, schemas, vocabularies, validators, or other domain
contracts merely to construct background for this design run.

1. **Revision evidence and support files.** For a revision, read an execution
   transcript, task or conversation excerpt, review comment, or other human
   feedback only when the human supplies or names that exact evidence. Bound
   the read to the relevant item or range. A workflow-local support file is in
   scope only when the human names it as a revision target or accepts it in the
   shape checkpoint.

2. **Runtime references during the dry run.** The fresh-executor exercise in
   procedure step 6 may resolve an exact runtime reference only when the
   candidate tells the executor to use it for the selected trace. That bounded
   use tests the candidate's declared execution surface. It does not authorize
   the designer to import unrelated domain detail or silently expand the
   accepted shape.

3. **Upstream design material.** An upstream design document, RFC,
   implementation plan, issue discussion, accepted shape decision, or
   conversation does not become target runtime required reading merely because
   it informed the workflow. Extract its accepted execution-relevant background
   into the target's mandatory Operating Context or applicable procedure, and
   reference only canonical contracts that continue to own runtime rules.
   Preserve load-bearing non-runtime rationale in `design.md` only when the
   accepted shape names the reviewer or maintainer who needs it.

### Invocation Input

Input source: the active human task and subsequent live exchange, plus any exact
revision-evidence locator named there.

Required supplied values:

- the workflow-design objective or exact workflow to revise; and
- any human constraint or decision that materially changes the target's scope
  and cannot be derived from its repository contracts.

Optional revision evidence is an exact execution transcript, task or
conversation excerpt, review finding, or human feedback item that demonstrates
behavior to preserve or change, including a bounded range when the source
contains unrelated material.

Derived values confirmed before editing:

- the target responsibility and execution mode;
- the governed result, consumer, and exact instruction boundary;
- for a revision, the exact target-file set and evidence boundary; and
- the proposed workflow and supporting-file paths, including whether
  `design.md` has a named review or maintenance need.

Derive unambiguous paths, names, conventions, and defaults from the repository.
Ask for another input only when its absence would change the proposed shape or
prevent unambiguous runtime instructions within that shape. When an upstream
development document contains an accepted execution fact needed for authoring,
request the exact bounded fact or excerpt as revision evidence rather than
making the target executor read that document.

The shape checkpoint makes the supplied objective, every material supplied
constraint, and every derived value above explicit through its target statement
and file list. This gives the human an opportunity to correct the effective
input before any file is edited without adding a separate input inventory to
the checkpoint. For a revision, identify any additional evidence source that
materially determines the proposed change without inventorying its contents or
following its references.

## Ownership And Boundaries

- Read boundary: the selected shared contracts, applicable `AGENTS.md`, exact
  target workflow-definition files, any human-supplied revision evidence
  identified above, and the exact runtime references used by the bounded
  fresh-executor trace in procedure step 6. Governed artifacts and
  artifact-specific contracts otherwise remain outside this boundary unless the
  human accepts an exact file as a revision target at the shape checkpoint.
- Write boundary: after shape acceptance, only the workflow instructions,
  output template or skeleton, conditional input template, conditional design
  document, workflow manifest, routing entry, and other package-local support
  file named in the accepted checkpoint.
- Output-shape owner:
  `modeler-factory/workflows/workflow-design/workflow.template.md` owns the
  target workflow instruction package's common shape;
  `modeler-factory/workflows/workflow-design/design.template.md` owns the
  conditional non-runtime execution-design shape;
  `modeler-factory/workflows/workflow-design/workflow.template.yaml` owns
  the conditional manifest shape; and the template or accepted output skeleton
  for the target workflow's governed result owns that result's shape.
- Instruction ownership: the accepted package may use one Markdown file or
  several focused files. Split files only when separate entry points or
  responsibilities reduce the context needed for a run, route every focused
  file explicitly, and keep each rule at one canonical owner. A package-local
  `design.md` is a non-runtime review aid and never owns instructions that an
  executor needs.
- Non-goals: executing the target workflow, authoring or reviewing its governed
  result, designing an orchestration workflow, or performing the independent
  review that decides whether the completed workflow is acceptable.

## Procedure

1. **Classify the target.** Use the accepted dimensions to classify its
   responsibility and execution mode, and establish whether the task creates a
   workflow or materially revises an existing one. Continue only for one
   artifact workflow or pair, or one workflow-development workflow. If the
   requested result is an orchestration workflow, stop and report that Workflow
   Design does not own orchestration design and that a separate governing
   contract is required. Determine whether the accepted package's governing
   contract requires `workflow.yaml`; repository location alone does not
   require a manifest.

2. **Identify the result and consumer.** Use the active task and target
   workflow instructions to name the exact artifact, instruction, validation
   result, or decision that the target workflow governs. Also name its consumer
   and the next bounded action it supports. Record the output-shape owner already
   declared by an existing workflow, or propose one for a new workflow in
   procedure step 3. For a review workflow, separately name the review target
   and review output.

   Identify every independently callable target that the package exposes.
   Reading a focused instruction or support file does not make it an
   entrypoint. Also name the executor's operating role, responsibility,
   situation, and high-level authority boundary so the mandatory Operating
   Context can orient execution without importing the design conversation.

3. **Settle the shape.** Select the smallest applicable foundation set by the
   decisions the target owns. Reading or writing an artifact, or using a
   particular serialization, does not itself select a foundation. Then settle
   the workflow files and the declared template or smallest useful output
   skeleton for the governed result before drafting procedure text. For a
   revision, inspect or revise a workflow-local template or support file only
   when it is an accepted target file. Do not inspect governed output or follow
   domain-contract references to reconstruct the workflow's background.

   1. **Operating Context.** Every target workflow includes an Operating
      Context immediately after Result And Consumer. Keep it as short as the
      workflow permits, but make it explain the executor's role and
      responsibility, the operating situation, why the result matters, and any
      high-level division among agent judgment, deterministic enforcement, and
      human authority needed to understand the procedure. Translate accepted
      execution background from development-only upstream documents into this
      section or the applicable procedure. Do not make those upstream documents
      runtime dependencies.

   2. **File layout and names.** Use one or multiple Markdown files according
      to context economy. Do not base that choice on a supposed requirement for
      either form in the common template. Apply the common template's stable
      filename defaults unless a more-specific existing contract requires
      another name. Do not propose a durable handoff file solely for package
      symmetry.

   3. **Workflow manifest.** When the target package's governing contract
      requires `workflow.yaml`, include it in the proposed file set and
      instantiate or reconcile it through `workflow.template.yaml`. Treat the
      manifest as a member of the workflow definition. Do not treat it as
      invocation input, governed domain output, or orchestration state. Do not
      add this manifest to another location merely because the workflow is
      repository-native.

   4. **Authoring and review ownership.** When authoring and review workflows
      are both in scope, define both members and their separate ownership. Use
      one pair for one independently reviewable objective and the decision that
      determines whether its result is acceptable for the next phase. Do not
      split a pair merely because the author writes another file or semantic
      unit. When no separate reviewer is needed, name the human decision owner,
      bounded reason, and alternative review or gate path required by
      `engineering-method`.

   5. **Review result and template.** For every review workflow, decide whether
      its result is task-local or durable and whether its shape is owned by a
      compact workflow skeleton, an existing contract, or a workflow-local
      template. Include a new review-result template in the proposed file set
      only when a non-interactive caller or named durable consumer requires a
      stable shape that no existing contract owns.

      Keep a task-local human-facing review result in concise Markdown prose or
      tables. Add fixed routing fields or a fully structured finding shape only
      when a named downstream consumer must validate, query, aggregate, or
      cross-reference them.

   6. **Persistent review gate.** When a persistent gate must serve another
      consumer, include the storage, selection, target-binding, invalidation,
      and dependency-binding contract in the accepted shape unless
      `artifact-lifecycle-and-review` already owns that behavior.

   7. **YAML input template.** Use the common template to decide whether a
      workflow-local YAML input template is justified. Include it in the
      proposed file set only when selected.

   8. **Invocation and caller decisions.** Ensure the target workflow briefs
      its caller on effective supplied and material derived inputs without
      requiring a reply when existing authorization settles them. Name the
      decision and owner for each unresolved material choice or explicit Human
      gate that does require a reply. Unattended invocations return missing
      decisions through their blocked outcome. A `workflow.yaml` manifest is
      not an input template and does not satisfy that invocation contract.

   9. **Design document.** Separately decide whether the package needs
      `design.md`. Include it only when a named reviewer or maintainer would
      otherwise need to reconstruct load-bearing rationale or interaction
      across independently evolving instructions, people or agents, tools,
      schemas, durable records, or human gates. Multi-actor exchanges,
      command-and-receipt protocols, durable state or re-entry, non-obvious
      judgment-versus-enforcement boundaries, and material trust or write
      boundaries are indicators. File count, workflow length, or use of a
      helper alone is not an indicator. Omit it when Operating Context and the
      runtime owners already make the design evident. When selected,
      instantiate `design.template.md` as package-local `design.md`, name its
      review or maintenance consumer, and keep it outside every runtime
      entrypoint and read boundary.

4. **Present the shape checkpoint.** In an interactive run, present a checkpoint
   of no more than 300 words and wait for explicit human acceptance or revision.
   Before presenting it, test the design against the target execution mode and
   omit input packets, registers, digests, persistent state, and recovery or
   resumption machinery that the live exchange or repository contracts can
   supply, derive, confirm, or correct. Perform that simplification as design
   work rather than as a mechanism inventory for the human.

   The checkpoint contains only the following information.

   - One sentence naming the target responsibility, execution mode, delivery
     form, governed result, and consumer.
   - The proposed workflow, result-template or input-template, conditional
     manifest, routing, and other support files.
   - The mandatory Operating Context heading.
   - Whether `design.md` is included and, when it is, the named review or
     maintenance need it serves.
   - The governed-result headings without field instructions for a structured
     prose result, or the existing shape owner for another result.
   - When authoring is in scope, no more than three representative one-sentence
     authoring steps.
   - For each review workflow, its target, output, gate and recommendation
     contract, and no more than three representative one-sentence review
     perspectives.
   - When no separate reviewer is proposed, the named human decision owner and
     alternative gate path.
   - The adopted lifecycle protocol and the exact decision requested from the
     human.

   Do not include detailed fields, mechanism inventories, validation
   checklists, finding schemas, or state and recovery details. By accepting the
   shape, the human authorizes drafting only. The human has neither accepted
   the resulting workflow definition nor waived final review.

5. **Author only the accepted shape.** Create or revise only the accepted files
   and responsibilities. Use each accepted Workflow Design template as its
   package, section, or field-shape contract. If implementation reveals a shape
   change, return to the checkpoint instead of expanding the package silently.
   Do not execute the target workflow, inspect its governed result, or expand
   the run into referenced domain contracts. Use any human-supplied execution
   or feedback evidence only to evaluate how the target instructions behaved.

   1. **Contract ownership.** Within the resulting target package, assign every
      responsibility to one canonical artifact owner. Name the exact
      responsibility owned by each workflow-local template or schema, such as
      structure, field contract, field-local guidance, or deterministic
      constraints, without inventorying its contents in Markdown. When a
      template and schema overlap, name the canonical owner for each
      overlapping responsibility and require the other artifact to conform.
      Markdown instructions link to those owners and state only when and how
      the workflow uses their contracts. They do not restate the contracts for
      convenience or self-containment or arbitrate a discrepancy between them.
      Likewise, reference shared foundations and contracts instead of copying
      them.

   2. **Operating Context.** Populate the mandatory Operating Context in its
      package-level instruction owner from the context accepted at the shape
      checkpoint.

   3. **Workflow manifest.** When the target requires a manifest, populate
      `workflow.yaml` from the accepted workflow definition through
      `workflow.template.yaml`, derive repository-fixed values rather than
      requesting them from the caller, and reconcile the instantiated manifest
      with the Markdown contract.

   4. **Design document.** Keep package-local `design.md` outside entrypoint
      read boundaries. When the accepted shape includes `design.md`, instantiate
      `design.template.md` after the canonical runtime instructions, public tool
      surfaces, schemas, and durable boundaries are concrete, then reconcile it
      to those owners.

6. **Exercise executable minimality and hand off.**

   1. **Deterministic validation and dry-run setup.** Run the narrowest applicable
      deterministic validation, then give the candidate to a fresh-context
      executor using the target execution model and reasoning level when those
      are fixed. Supply only the orchestration envelope, the target's declared
      runtime instructions and inputs, and concrete values needed to trace one
      representative initial route and one materially different re-entry,
      failure, or review-feedback route. Withhold this design run, unpublished
      rationale, non-runtime design notes, and any package-local `design.md`.
      The executor does not create governed domain output or make durable
      writes. It dry-runs the exact input, command or operation, intermediate,
      receipt, decision, and handoff sequence.

   2. **Dry-run findings.** Require the executor to report both kinds of
      finding.

      - Missing or ambiguous guidance that forces the executor to guess, invent
        an identity or structure, inspect implementation internals not named
        for runtime use, or rely on authority that the declared input does not
        bind.
      - Supplied guidance, reading, fields, or support files that affect no
        operation or decision, duplicate another owner, or are unreachable. Do
        not classify a conditionally routed rule as dead merely because the
        selected scenarios did not exercise it.

   3. **Finding owners and fixes.** Classify each material finding by its
      actual owner (target instruction or template, deterministic
      implementation or schema, governing contract, or outer orchestration). Do
      not hide an implementation or contract defect with compensating prose in
      the target workflow. Apply only accepted-shape fixes, then synchronize
      `design.md` when the package has one. Never repair missing runtime
      guidance only in the design document.

   4. **Second and third dry-run rounds.** Re-run deterministic validation and
      repeat the exercise twice, each time with another fresh context. Stop
      after the third dry-run round so the package does not overfit one
      executor or scenario. If an earlier round finds no material defect, each
      remaining round is still an independent confirmation. The sequence does
      not become an open-ended review loop.

   5. **Author completion check.** Then perform the non-gating author
      completion check using only the candidate, dry-run evidence, and
      contracts already in scope. Do not expand the evidence boundary or
      produce an independent recommendation or machinery-review result. Check
      the following conditions.

      - The implementation matches the accepted shape, and each instruction has
        a workflow-specific consequence.
      - Each package responsibility has one canonical artifact owner. Every
        template-schema overlap has an explicit canonical owner and conformance
        direction. Markdown does not restate or arbitrate between those
        contracts. Shared rules remain at their canonical owner.
      - Operating Context gives the executor a useful role, responsibility,
        purpose, and authority boundary. No development-only upstream document
        is runtime required reading. Split files reduce context load, and the
        execution-mode simplification performed at the checkpoint still holds.
      - When `design.md` is present, its named consumer still needs it, every
        behavioral claim resolves to a canonical owner, and it neither appears
        in runtime reading nor compensates for an executable gap.
      - When `workflow.yaml` is required, it parses without any placeholder or
        comment carried over from `workflow.template.yaml`, excludes
        `design.md` from runtime boundaries, and agrees with the accepted
        package's classification, entrypoints, repository boundaries, and
        controlled outcomes.

      Remove unsupported additions and re-run validation after any correction.

   This exercise and check do not produce a review gate, recommendation,
   lifecycle promotion, or human disposition. Return the candidate and summarize
   representative dry-run findings and their disposition. State whether the
   second and third rounds reduced unresolved ambiguity or exposed remaining
   risk, and name the exact human decision still required.

## Lifecycle And Review

- Protocol application: this workflow definition and every new or materially
  revised workflow definition it produces adopt the Artifact Lifecycle and
  Review Protocol for their own lifecycle and review metadata. A domain
  artifact governed by a generated workflow adopts the protocol only when its
  own contract explicitly says so.
- Review path: the author performs the non-gating completion check above; an
  independent review workflow or named human review then evaluates the
  candidate through the path fixed at the shape checkpoint.
- Human decision: the human decides whether to continue revision, accept or
  reject the candidate, promote it to `active` and `accepted`, and approve its
  final merge.

Apply the protocol's candidate transitions and actor authority rather than
copying them into the generated workflow. Apply the package-membership and
material-change contract in
`modeler-factory/workflows/workflow-design/workflow.template.md` to the
accepted target package. The shape checkpoint and author completion check have
no gate, recommendation, or status effect. A generated `workflow.yaml` carries
no separate lifecycle or review fields; a material manifest change reopens
review for the workflow definition it belongs to.

## Validation And Handoff

Deterministic validation:

- Run `git diff --check --` with the exact tracked paths in the accepted shape,
  and check each accepted new text file for the same whitespace defects and a
  final newline.
- Run only the scoped Markdown, YAML, schema, link, or repository validator
  named by the target's governing contract or accepted checkpoint.
- When the accepted shape includes `workflow.yaml`, parse it as YAML and resolve
  every entrypoint instruction path and controlled-outcome vocabulary
  reference. Do not report schema validation when no workflow-manifest schema
  or focused validator exists.
- When the accepted shape includes `design.md`, resolve every path it names as
  a canonical owner and confirm that no `workflow.yaml` runtime read boundary
  includes the design document.
- Re-run applicable validation after any semantic self-review correction.

Semantic completion:

1. **Run and candidate.** Confirm that the run completed all six procedure
   steps and exactly three fresh-context dry-run rounds and accounted for their
   material findings. Confirm that the candidate matches the accepted file and
   output shape.

2. **Target workflow.** Confirm that every target workflow has a bounded result
   and consumer, a mandatory useful Operating Context, no development-only
   upstream runtime dependency, every in-scope review workflow, and every
   required manifest with metadata excluded by the manifest template.

3. **Design document.** When `design.md` is included, confirm that its named
   non-runtime consumer, decision rationale, owner references, interaction
   views, and continued need match `design.template.md`. When it is omitted,
   confirm that the runtime owners make the design evident without it.

No instruction or support file may remain without its named execution, review,
or maintenance need.

Failure disposition:

1. If required input or shape acceptance is missing, stop before editing and
   name the exact human decision needed.

2. If implementation requires an unaccepted file or responsibility, preserve
   any in-scope work and return to the checkpoint.

3. If validation fails, preserve and identify the partial changes, report the
   failing command and bounded defect, and do not present the candidate as
   ready for independent review.

Handoff: identify the completed workflow package and changed paths, including
the accepted `design.md` decision. Confirm conformance to the accepted
checkpoint and summarize representative findings and dispositions from all three
fresh-context rounds. Report validation results, any residual risk or deferred
dependency, and the candidate's actual lifecycle and review status. Request the
next human-owned review or disposition decision without inferring its outcome.
