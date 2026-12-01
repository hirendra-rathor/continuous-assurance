# System Model Completion

Use this contract when constructing, reconciling, reviewing, or maintaining a
system model. Apply the shared conditions and the section for the selected
modeler, together with the active workflow's additional scope and stopping
conditions. A workflow maps unmet conditions to its own terminal outcomes.
Completion does not grant Human acceptance or permission to publish.

Compact construction and reconciliation report author completion after their
required deterministic checks and bounded author self-review. Later
construction groups may consume author-complete prerequisites without an
independent review at each boundary. The required independent review occurs
once after reconciliation, over the complete declared acceptance scope, through
the selected modeler's System Model Review workflow. Maintenance has its own
completion rule below and does not require that review.

## Completion Scope

Claim completeness only relative to the modeling approach, governing Semantic
Area releases, methods used, consumed source basis, declared source-code
boundary, applicable Perspective set, and accepted competency-question set.
Report the dimensions separately rather than collapse them into one unqualified
claim that the Corpus is complete. The selected modeler determines the required
extent of investigation. Explicit gaps preserve an honest partial account. They
do not waive a hard integrity rule or a missing acceptance decision.

File eligibility and stability follow the
[source authority boundary](../../product/product-requirements.md#initial-source-and-authority-boundary).
The [workspace contract](../../contracts/continuous-assurance/model-workspace.md#committed-source-boundaries)
defines source observations and consent.

1. **Working files and the first maintenance baseline.** Construction and
   reconciliation can complete on the accepted working files. Each group
   records its entry observation. Reconciliation checks its source again at
   finish. Only complete coverage at a verified clean Git commit establishes
   the first maintenance baseline.

2. **Inventory boundaries and candidate status.** Managed model content and Git
   metadata stay outside the source inventory. Ignored untracked files cannot
   supply committed source evidence. The candidate model need not be committed,
   cataloged, or published.

3. **Validity between source checks.** A known source change invalidates
   affected conclusions even when later reverted. Boundary checks do not
   provide periodic movement detection.

## Maintenance Completion

Maintenance satisfies the shared and selected modeler dimensions over its
declared model scope, reusing substantiated unchanged knowledge and examining
the affected closure and new implementation. Required consistency work occurs
inside maintenance rather than through a separate reconciliation invocation.

1. **Successful completion and baseline advancement.** Complete semantic work,
   pass current deterministic validation, and confirm the same clean target
   commit and binding at completion. Retain the successful run record and
   candidate-validation reference before advancing the baseline. Clean
   successful completion is sufficient for advancement. Independent review and
   Human acceptance are not additional gates. A separately requested review
   uses the review contract.

2. **Preserving work for continuation.** An incomplete, blocked, or failed run
   keeps the prior baseline and preserves candidate changes, evidence, and the
   remaining work needed for continuation.

The [workspace contract](../../contracts/continuous-assurance/model-workspace.md#maintenance-baseline-and-result)
owns baseline selection and record retention. Neither advancement nor a review
publishes the model.

## Shared Dimensions

Available modeling workflows must satisfy these conditions within the declared scope.

| Dimension | Required closure |
| --- | --- |
| Relationship closure | Every retained claim has the relationships needed to interpret it without an unexplained endpoint. The modeler has completed its required examination of applicable relationships within the declared subject and target scope, authored the supported connections at their canonical owners, and exposed any scope that remains incomplete. |
| Source traceability | Every retained descriptive claim resolves to the source units that support it at its stated level of abstraction. |
| Persona sufficiency | Each accepted persona competency question has a direct answer, an intentional exclusion, or a bounded gap with a return owner. |
| Uncertainty visibility | Contradictions, unsupported inferences, inaccessible behavior, and analysis limits remain visible and cannot be mistaken for accepted knowledge. |

## Compact Completion

A compact result must distinguish source inventory, subject examination,
relationship examination, and detailed behavioral coverage. The Corpus and its
existing construction records provide this account through retained knowledge,
source references, and dispositions. An omitted claim alone cannot tell a
consumer whether its subject was unexamined, excluded, or examined without
supporting that claim.

| Dimension | Required account |
| --- | --- |
| Source inventory | Every file enumerated from the current filesystem has an inclusion or exclusion disposition under the declared source boundary; excluded and unreadable directories have explicit boundary dispositions. Being inventoried does not mean a file or its behavior was examined. |
| Examined subjects | Identify the subjects required by the declared modeling scope, the subjects actually examined, their supporting source references, and the resulting retained knowledge or explicit gaps. An identified subject may remain unexamined, but must not be counted as examined. |
| Relationship examination | Identify the source subjects, registered predicates, target scope, examined support, and completed or unresolved connection questions under the relationship completeness rules below. |
| Detailed behavioral coverage | State the selected navigation depth and common exclusions once, linking retained accounts for what was examined. Record specific limits only when they affect a claim, relationship, or completion. Subject examination does not establish coverage of every implementation path; no per-subject inventory of omitted detail is required. |

Compact completion requires the source inventory, the examinations required by
the selected method and declared subject scope, the relationship examination
defined below, and the evidence and reconciliation obligations of retained
claims. Apply the selected area’s source-basis rules. Unfinished required work
remains visible in any partial result.

1. **Limits on subject examination.** A deliberately uninvestigated detail may
   remain when the method permits it and no retained proposition or accepted
   competency answer depends on resolving it. Deliberately uninvestigated
   detail must not conceal a known contradiction or a missing premise of a
   retained claim. Required but unfinished subject examination prevents a claim
   of examined-subject completion, even when the publication contract permits a
   qualified partial result. The modeler must not narrow a declared scope
   retrospectively to make unfinished work complete.

2. **Disposition of discovered material.** Within examined subjects, each
   discovered material semantic unit must be retained, incorporated into
   another retained unit, excluded with a reason, delegated to a named owner,
   or recorded as unresolved. Materiality follows the selected Perspective’s
   navigational purpose. Encountering a helper, field, or branch does not
   create a separate semantic unit or recording obligation. This accounts for
   useful knowledge actually discovered without inventorying every
   implementation detail.

3. **Relationship discovery.** Relationship completeness additionally requires
   actively searching for applicable connections. It is not limited to
   connections noticed during subject examination.

4. **Required Perspectives and Facets.** Each required Perspective and Facet in
   the declared compact scope must be populated with supported knowledge or
   have its applicability, unfinished examination, or unresolved basis
   explained in the construction record. Do not create unsupported placeholder
   Facets to hold those dispositions.

5. **Scope and evidence retained at publication.** A compact publication must
   retain the required subject scope declared before examination, any justified
   scope changes, and the construction records that support its completion
   claim. Reference the Corpus and those records without duplicating their
   contents in a separate report. A consumer must be able to distinguish a
   subject omitted from the original scope from required examination that
   remains unfinished. The retained account must also distinguish examined
   subjects and their source evidence from deliberately uninvestigated detail.
   A common depth limit and reason can cover the group. Specific unresolved
   identity or relationship questions remain individually accountable.

6. **Using questions to focus investigation.** Compact coverage may use
   questions to focus investigation after establishing the source inventory and
   required subject scope. It must not present those answers as exhaustive
   source or behavioral coverage. The consuming Assistant plans further
   investigation from the selected question, retained knowledge, relationships,
   and evidence. Compact construction does not store additional entry points or
   guided source routes.

7. **Interpreting coverage and answering beyond it.** Empty fields, a passing
   validator, or a graph's structural completeness flag establish no semantic
   examination. Interpret an absent relationship only through the scope and
   current examination account below. An Assistant must inspect further source
   before answering a question outside that coverage and identify the
   additional evidence separately from the published model.

Compact construction and reconciliation retain their bounded author
self-reviews and deterministic checks. Their workflow stopping conditions
identify the additional checks for the selected group or consistency scope.
Independent review follows author completion under the policy below.

### Relationship Completeness

For the declared subjects, source basis, relevant operating conditions, and
selected relationship vocabulary, actively discover every applicable connection
and author each supported claim. A complete examination can establish a set of
connections or establish that none apply. Unknown support, inaccessible
evidence, unexamined candidates, and missing required endpoints leave that
relationship scope incomplete. Structural cardinality permits zero claims. It
does not waive this examination or require an edge merely because two endpoint
kinds fit.

1. **Examination by source Facet and predicate.** For each source Facet,
   examine every registered predicate applicable to its accounts against the
   declared target scope. Use source behavior, bindings, configuration, state
   operations, and test scenarios as the relevant local methods require. Reuse
   inspected evidence, compare the subject's prose with its typed claims, and
   investigate additional candidates until the required connection questions
   are answered. Do not limit the search to existing graph neighbors or
   subjects already drawn. Discover and construct a necessary in-scope endpoint
   under its owning workflow, or retain an explicit obligation to that owner.
   An exclusion must have a supported scope basis. It cannot hide unfinished
   work.

2. **Examination evidence in construction handoffs.** Keep one compact
   examination account in the existing construction handoffs. Identify the
   source Facets and predicates, target boundary and conditions, evidence or
   inquiry references, established connections or examined absence, and
   unresolved obligations. Group entries only when their examination and
   conclusion agree. Do not create a Cartesian inventory of negative claims. A
   later group records its additions and the earlier obligations it resolves in
   its own handoff, preserving earlier discovery and completion receipts. The
   current coverage conclusion combines those accounts and any subsequent
   repairs.

3. **Connection ownership across groups.** Construction owns discovery. The
   group establishing the later endpoint completes the connection, including
   claims owned by prerequisite Facets. Authored source ownership, direction,
   and area dependencies remain unchanged. A group may finish with named
   obligations to unconstructed later groups. It must complete all required
   connections whose endpoints belong to the current or earlier groups. An
   unresolved earlier-group premise prevents closure. No later group may treat
   an incoming obligation list as exhaustive.

4. **Prerequisite repairs and blocked discovery.** The active construction
   attempt may correct an existing prerequisite subject within its workflow's
   bounded repair permission, using that subject's local method and recording
   the amendment in the current handoff. Substantial missing discovery remains
   blocked for operator recovery under the shared
   [lifecycle procedure](model-lifecycle.md#repair-and-recovery-within-an-attempt).
   It is not a handoff to a second phase while the current attempt is
   unfinished.

5. **Interpreting an omitted edge.** Within a current, completed relationship
   scope, an omitted edge means no applicable relationship was established by
   the required examination. That conclusion is bounded by its subjects,
   predicate, target scope, operating conditions, source basis, and governing
   release. A view must expose those limits and distinguish incomplete
   coverage, filters, and stale evidence before a reader uses absence this way.
   Views that do not expose the coverage basis cannot imply absence.

6. **Reverse navigation.** Derived reverse navigation follows existing claims
   and preserves their scope. It supplies neither a missing authored claim nor
   transitive knowledge.

7. **Reopening relationship coverage.** A changed source, subject, condition,
   endpoint, or governing definition reopens affected relationship coverage.
   Recheck incoming as well as outgoing connections, including newly possible
   targets, and update the current construction, reconciliation, or maintenance
   account. Preserve unaffected evidence only when its basis remains valid.

Required unresolved relationship questions prevent a completeness claim for
their scope even when a partial model can be loaded.

## Reconciliation Readiness

Reconciliation is author-complete within its declared scope when all of these
conditions hold.

1. **Consistency questions and scope.** The declared consistency questions and
   the selected modeler's coverage obligations for those questions have been
   accounted for, including explicit exclusions and gaps. A bounded
   reconciliation may be complete while broader construction coverage remains
   pending. It does not complete that pending work.

2. **Connections within the constructed scope.** Construction has discharged
   the relationship obligations whose endpoints fall within the selected
   constructed scope. A bounded integration repair may close a supported
   omission. Substantial missing discovery blocks completion and returns to the
   operator for construction recovery under the shared
   [lifecycle procedure](model-lifecycle.md#repair-and-recovery-within-an-attempt).

3. **Retained claims and their affected consumers.** Retained claims have
   canonical owners, resolvable required references, and traceable support at
   the level asserted. The modeler has rechecked consumers affected by changes
   to those claims.

4. **Findings and remaining gaps.** Every material finding has been corrected
   and rechecked or has an explicit disposition permitted by the governing
   contracts. Any remaining gap is permitted at this phase and identifies its
   scope, return owner, and effect on review. It does not conceal a
   contradiction or unsupported assertion.

5. **Deterministic checks.** The deterministic checks required for this phase
   pass for the candidate and the source basis and governing contracts that its
   review evidence describes.

6. **Bounded self-review.** The reconciler's bounded self-review confirms the
   scoped checks, repairs, affected-consumer evidence, remaining dispositions,
   and handoff are sufficient.

Reconciliation already examines consistency across the selected model. Its
self-review checks that work and its handoff. It does not repeat the entire
corpus examination. A candidate may remain unchanged after reconciliation, but
its declared questions and affected-consumer checks still require evidence.
Once construction and reconciliation cover the complete acceptance scope, the
operator supplies the candidate and retained evidence to final review.

## Handoff Evidence

Construction handoffs preserve the original subject scope, examination and
limits, completion effects and next actions. Reconciliation, independent review
and maintenance have separate current Markdown owners. Apply
[Model Lifecycle](model-lifecycle.md) for their fixed paths, typed source
observations, phase receipts, current validation and recovery.

1. **Owners of common facts.** Keep each common fact at its owner. Context owns
   selected releases and explicit dependencies. Source metadata owns
   Repository/branch/scope and the shared inventory owns eligibility. State
   owns mechanical authority and Facets own claims.

2. **What the handoff records.** A handoff links those records and records only
   what another executor needs to continue or assess completion: scope,
   unresolved questions, dispositions, and affected connections. Do not
   duplicate subject explanations, retain an inquiry transcript, or transfer
   detail omitted from the compact model into its handoff. Do not create report
   history or a source-file digest ledger.

3. **Shared findings, exceptions, and gaps.** Give a shared finding
   one stable anchor and state its explicit subjects, support, consequence,
   owner and next action. Affected rows link it. Split exceptions with
   different support or completion consequences. Preserve gaps that have no
   Facet owner in the handoff.

Inventory queries identify exact eligible membership but never subject
examination. Compact references do not establish semantic truth, independent
review, or Human acceptance.

## Interruptions

1. **Unavailable prerequisites.** If a required source, contract, check, or
   Human decision is unavailable and authorized local work cannot resolve the
   deficiency, stop the affected scope. The handoff identifies the unmet
   condition, its responsible owner, and the input, correction, or decision
   needed to resume, using the workflow's outcome mapping. Unaffected work may
   continue when it does not rely on that result.

2. **Operator stop or exhausted budget.** An operator-requested stop or an
   exhausted execution budget ends the current run. Unless its completion
   conditions already hold, record unfinished work as incomplete and preserve
   the candidate and remaining work for the continuation or handoff permitted
   by that workflow.

A known validation failure retains its failure disposition. A budget limit does
not turn it into an unperformed check or a successful result.

## Independent Review

For fresh construction, require one final independent review of the reconciled
candidate before semantic acceptance of its declared scope. Use the selected
modeler's System Model Review workflow and the shared
[review contract](system-model-review.md) for independence, coverage, evidence
bindings, findings, gate, report selection, and repair handling. The review
assesses the integrated account, including relevant unchanged claims. It is
broader than checking the reconciliation diff.

1. **Review checkpoints and the Human-requested exception.** An earlier
   independent review is an exception when the Human explicitly requests one
   for a consequential decision. Record its reason and bounded scope; it does
   not replace the final review. Do not add an independent checkpoint between
   construction groups or a separate review of reconciliation before the final
   review.

2. **Final review of a smaller deliverable.** A smaller deliverable may have
   its own final review after its construction and reconciliation are complete,
   but that pass cannot stand in for review of a later, larger acceptance
   scope.

3. **Re-review after repairs.** Repairs retain author checks and require
   re-review of changed claims and invalidated conclusions under the review
   contract. Reuse unaffected conclusions only with their unchanged target and
   dependency basis. This policy does not waive findings or require a full
   repeat after every correction.

The final report does not itself require independent review.

Deterministic integrity checks run throughout authoring when their contracts
are available and before final semantic acceptance. They establish conformance
but cannot establish truth or usefulness. The Human separately decides whether
proposed concepts are fit for reuse, whether the model is an acceptable account
of its scope, and which inferred behavior is accepted as intended behavior.
These decisions MUST NOT be collapsed into one unqualified approval.
