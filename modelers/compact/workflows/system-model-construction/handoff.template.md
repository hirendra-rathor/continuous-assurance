# Model Handoff: <group>

Use the selected group's fixed handoff path. Construction owns this account;
reconciliation and review read it and keep their assessments in separate records.

1. **Coverage evidence.**
   Apply `modelers/shared/system-model-completion.md#handoff-evidence` from the
   selected runtime resource root. Keep coverage members explicit and link their
   owning qualifications or findings.

2. **External local records.**
   For any external local record, including an accepted commitment or
   measurement analysis, give its absolute path in inline code rather than a
   Markdown link. The record checker cannot resolve links outside the prepared
   roots. This rule applies throughout the handoff.

## Outcome

Name the selected group, Perspectives and semantic outcome: complete, incomplete,
blocked, or failed. State the next owner action. The author retains responsibility
for semantic completion; state.yaml binds the decision, executor and checks.
Independent review, Human acceptance and publication remain separate.

## Basis

1. **Source and prerequisites.**
   Link `.assurance/model/source.yaml`, `.assurance/model/corpus-context.yaml`
   and the relevant prerequisite handoffs using the model-relative `.assurance/`
   prefix when writing the actual record. Record the source profile/stability
   assumption and useful reuse limits.

2. **Values retained in shared state.**
   `state.yaml` owns normalized scope, method/executor, release receipts and
   typed source observations. Do not copy those values or require a generated
   synopsis.

3. **Unavailable measurement counters.**
   Keep unavailable external measurement counters explicit rather than
   estimating them.

## Coverage

### Declared subject scope

Create this section before examination. Name the system boundary, source
profile, required competency questions for this group, and intended limits.
This is the worker's examination commitment under the authorized scope;
recording it or completing this handoff does not require Human approval.

The initial State and Subsystem handoff records what the repository appears
to deliver and the evidence distinguishing it from supporting tools,
including when the Human supplied all subjects. State any uncertainty within
that scope. Later groups record a revision here if examined behavior changes
that interpretation.

Preserve the original scope and explain justified changes with their decision
basis. Classify tests, schemas, migrations, configuration, generated code,
and deployment/build sources.

| Required subject or occurrence family | Area and kind | Supporting source | Required question and examination boundary | Disposition and retained result or gap |
| --- | --- | --- | --- | --- |

1. **Supporting source references.**
   Use repository-relative Markdown links for supporting source references, with
   `#L1-L10` style line ranges when useful. Current record checks resolve them
   against the selected group's eligibility. Completed handoffs keep their
   original source basis; maintenance records explain changed locations and
   findings.

2. **Subject dispositions.**
   Use pending until the required examination finishes, then replace that cell
   in the existing table. For completed examinations, link the retained Facet or
   an explicit gap with its owner and consequence. Name known subjects
   deliberately outside the scope without claiming all omitted subjects were
   discovered. Account for every Perspective and kind in the selected group.
   Identify connections awaiting later owners without declaring those groups
   constructed or treating their missing content as non-applicable.

3. **Excluded Verification tests.**
   For each
   [excluded Verification test](../../semantic-areas/verification/local-methods/tests.md#test-exclusions),
   record its source path, name, and the evidence for exclusion in this table.
   Reuse the decision on later attempts unless a change to the test, relevant
   production code, or scope could establish an intended target.

### Source inventory

Link `.assurance/source-inventory.yaml` in the actual record. State the prepared filesystem scope,
remaining classification or enumeration gaps, and their consequences. Inventory
counts do not count examined subjects or behavioral coverage.

### Examined behavior and limits

1. **Where to find the examination evidence.**
   Link the retained subjects or findings that establish what was examined. The
   subject table supplies their dispositions; do not restate their contents,
   evidence, or source reasoning here. Preserve a useful account here only when
   no retained Facet or finding owns it.

2. **Group and subject-specific limits.**
   State common investigation limits once for the group: the account identifies
   subjects and relationships and leaves detailed implementation interpretation
   to later investigation. Record a subject-specific limit only when it affects
   a retained meaning, a required connection, or completion. Do not catalogue
   every unexamined field, branch, failure, or future question, and do not move
   omitted Facet detail into the handoff.

3. **Unfinished questions and scope changes.**
   Record concrete unfinished identity or relationship questions, their owner,
   and the consequence for the next phase. Preserve justified scope changes and
   the necessary dispositions of material discoveries.

4. **Traversal records and optional measurement.**
   An ordered capability traversal journal is unnecessary. If optional
   measurement is collected, retain only the batch-to-subject or question
   mapping needed to interpret that analysis and link its entry in Basis.

### Relationship examination

Account for every source Facet and applicable predicate within the group's
relationship responsibility, including prerequisite Facets connected to subjects
introduced here. State the target boundary and operating conditions; a list of
existing targets alone does not establish the search scope. Link the inspected
inquiries and evidence rather than duplicate them. Use compact grouped rows only
when their examination and conclusion agree.

| Source Facets and predicates | Target scope and conditions | Examination basis | Established claims or examined absence | Unresolved obligation or completed conclusion |
| --- | --- | --- | --- | --- |

1. **Necessary endpoints.**
   Identify necessary endpoints discovered during this examination and their
   construction or exclusion basis.

2. **Additions and repairs at prerequisite owners.**
   For an addition or bounded repair at a prerequisite owner, link the changed
   Facet and earlier obligation, explain the repair's permitted scope and
   examination, state its disposition, and identify rechecked consumers.
   Preserve the original receipt; this account supplies the current amendment.

Do not mark required unresolved correspondence complete or use structural
validation as evidence that no connections are missing.

### Deferred connections

Name the source Facet and predicate, missing endpoint question, evidence already
examined, receiving construction group, and completion consequence. The receiving
group links its resolution from its own handoff. Reconciliation checks that the
combined accounts discharge every obligation now in scope; it preserves the
original discovery. Required unfinished examination blocks the affected phase;
record its construction owner and the operator recovery needed under the shared
lifecycle procedure rather than promising an in-place phase handoff.

## Validation

Link `.assurance/validation.yaml` for current deterministic diagnostics and `.assurance/state.yaml` for
this group's retained completion receipt. Record the bounded semantic self-review,
findings, supported dispositions and limits. A record pass is not semantic
completion. Do not link retired full reports or copy successful-check histories.

## Unresolved Findings

1. **Evidence, consequence, and owner.**
   For each finding, give a stable local handle, affected claim or subject,
   evidence, consequence for completion, responsible owner, and concrete input
   or action needed. Distinguish deferred required examination from deliberately
   uninvestigated detail, unknown support, absent within a search boundary, and
   non-applicability.

2. **Finding identity and cross-references.**
   Give each finding a heading or HTML anchor, such as
   `<a id="finding-001"></a>`. For a shared finding, list the explicit affected
   subjects once and link that anchor from their coverage rows. Keep stable
   finding IDs and their current resolution or reopening rationale while a
   consumer or unfinished obligation remains. Keep separate findings when
   support, disposition, or completion consequences differ.
