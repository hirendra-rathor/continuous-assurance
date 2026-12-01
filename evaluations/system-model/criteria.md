# System model evaluation criteria

Use this rubric to assess the semantic value of compact system models. It
covers State and Subsystem, Architecture, Domain, Verification,
and the reconciled account across those groups. The consumer is the Human
deciding which modeling approach to use or investigate further. Detailed modeling
and source-change maintenance are outside this rubric.

Use the [comparison procedure](comparison.md) to establish the approved scope,
execution conditions, completion eligibility, accounting, and retained evidence.
Assess candidates at the same declared operation boundary. The procedure also
bounds evaluation of the independent model reviewer to elapsed time and tokens.

The comparison assesses supported orientation through identifiable subjects,
their roles and basic meanings, and complete applicable relationships at
compact-modeler depth. It does not require a complete reference model or
exhaustive examination of every implementation path. Subject names, Facet counts,
file counts, and document length are not quality scores. Different supported
decompositions can receive the same assessment.

## Rubric

Rate each dimension from 0 through 4 using the anchors below. The weighted total
is `sum(weight * rating / 4)`, out of 100. Retain every dimension rating and its
evidence; the total cannot compensate for a critical error or a failed quality
floor.

| Dimension | Weight | Assessment |
| --- | ---: | --- |
| Coverage of sampled important design facts | 25 | The model identifies the subjects, responsibilities, basic meanings, and relationships in the shared reference facts. Assess completeness of applicable connections separately from the amount of subject prose. Judge against the fixed source and Perspective scope, not only the subjects the candidate chose to examine. |
| Semantic correctness | 25 | Claims agree with the implementation at their stated strength. Domain inferences, responsibilities, coarse state shape, exchanges, and tests retain conditions needed for their meaning or connections without inventing intent or guarantees. |
| Explanatory value and coherence | 15 | The model connects domain meaning, architectural responsibilities, subsystem behavior, state, interfaces, and available checks where supported. Identities, claim ownership, and conditions remain consistent across the selected Perspectives. |
| Evidence and traceability | 15 | Decision-relevant descriptive claims have source support at the pinned revision. References lead to relevant implementation, and that evidence supports the claim as written. |
| Scope and uncertainty discipline | 10 | Established behavior, inference, unresolved dependencies, and deliberately uninvestigated detail remain distinguishable. Local evidence is not extended into unsupported system-wide guarantees. |
| Usefulness to a model consumer | 10 | A reader can recognize the relevant subjects, follow their relationships, and locate supporting source for the fixed design and change-impact probes. Detailed implementation answers may require later investigation; the model must supply the navigation needed to begin it. |

| Rating | Common anchor |
| ---: | --- |
| 0 | The dimension is absent or fundamentally misleading. |
| 1 | Fragmentary content, substantial errors, or omissions prevent reliable use. |
| 2 | The result is partly useful, but material gaps force source investigation to identify required subjects, meanings, or connections. |
| 3 | The dimension is reliable for the agreed compact-modeler scope; only minor findings affect it. |
| 4 | Evidence supports the dimension's applicable criteria at compact-modeler depth, and no finding affects it within the recorded review extent. |

1. **Evidence for a rating.** For every rating, record a short rationale,
   relevant model locations, source evidence, and the findings that distinguish
   it from the neighboring anchors. An empty model cannot earn a high
   correctness or uncertainty score merely by making no false claim. Record an
   unavailable assessment as unassessed, with a reason. Do not convert missing
   evidence into zero or invent a complete total. A 4 requires positive evidence
   for the criteria. An absence of detected defects is insufficient, and a 4
   does not imply exhaustive review beyond the recorded extent.

2. **Finding severity and identity.** Classify findings by their effect on the
   consumer. A critical finding materially reverses or invents authority, state
   ownership, lifecycle behavior, or another guarantee so that relying on the
   model could cause a wrong engineering decision. A major finding leaves an
   important behavior, relationship, or condition wrong or unresolved. A minor
   finding does not change the reader's material understanding. Give each
   finding an identity and cite it wherever it affects a rating, rather than
   treating repeated mentions as independent defects.

3. **Quality floor and comparison eligibility.** A result meets the semantic
   quality floor when every dimension is at least 3 and no critical finding
   remains. This is an experiment comparison criterion; it does not establish
   exhaustive completeness or Human acceptance. Construction completion,
   comparison eligibility, deterministic conformance, and semantic quality
   remain separate reported outcomes. A candidate that is ineligible under the
   [completion rules](comparison.md#determine-comparison-eligibility) can
   receive a diagnostic semantic assessment, but cannot win a completed-result
   efficiency comparison by doing less work.

## Apply the criteria across the modeling chain

Use the same six ratings and weights for the integrated candidate. The table
below identifies the contribution to examine from each selected group and from
reconciliation; it adds no separate score or predetermined subject list.
Record the affected group or connection with each finding. Apply the common
rating anchors to material gaps wherever they occur; stronger work in another
group cannot turn a material gap into a minor finding.

| Part of the chain | Evidence of a useful, supported account |
| --- | --- |
| State and Subsystem | State purpose, coarse shape, principal representations, and operation responsibilities connect to subsystem components, useful local capabilities, configuration consumers, interfaces, and exchanges. Retain conditions needed for those meanings and connections without requiring occurrence keys, mechanism accounts, or failure catalogues. |
| Architecture | System membership, surroundings, participant responsibilities, source correspondence, and examined runtime placement are explained. Repository layout and runtime processes are not treated as sufficient evidence of logical responsibility boundaries. |
| Domain | Purpose, concepts, participant contributions, capabilities, intentions, and rules express domain meaning with supported conditions. Source-inferred intentions remain distinct from Human-accepted intent, and implementation names do not substitute for domain explanations. |
| Verification | Tests identify test kind, intended focus, and test source locations. Declarations, scenarios, setup, and invocations support each intended target in Domain, Architecture, Subsystem Design, or Subsystem Interfaces, including material conditions. Assess the completeness of these connections. Leave assertion analysis and judgments of actual checking or adequacy to a later investigation. |
| Reconciliation | Canonical identities, ownership, references, dependencies, and claim conditions agree across Perspectives. Supported deferred connections are resolved, permitted gaps remain explicit, and corrections are consistent with affected consumers. Include consequential unchanged claims in the assessment. |

Apply these questions at the compact modeler's bounded depth under the selected
[Semantic Areas](../../modelers/compact/semantic-areas/README.md) and
[completion contract](../../modelers/shared/system-model-completion.md).
A supported non-applicability disposition differs from an unexplained omission;
neither the table nor a populated template establishes completeness.

## Prepare the shared source assessment

The comparative reviewer prepares one assessment per source scope before reading
any candidate model or its run-specific findings. This can happen after the
runs finish. The rubric is fixed before execution; the source assessment is
fixed before candidate review. Variant labels stay visible throughout; no
anonymization or label-concealment machinery is required.

1. **Independent assessment session.** Use a fresh assessment session supplied
   only with this rubric, the approved scopes, and the pinned source. Do not
   give it candidate models, handoffs, review findings, run logs, or
   conversation history containing those materials. If the preparer has already
   inspected them, use another fresh session. Record the assessment session's
   identity and supplied inputs. This is a session procedure; it does not
   require new filesystem access controls.

2. **Select the source sample.** Survey all selected files, then inspect enough
   implementation to establish approximately 10–15 important navigation facts
   for each scope. Include useful capabilities, state purpose and coarse shape,
   subsystem responsibilities, interfaces, and their applicable relationships.
   Include a condition only when needed to identify a subject or interpret a
   retained claim or connection. For a full-chain comparison, distribute this
   same sample across all four groups and include relationships that cross
   Perspective boundaries. Include domain meaning, architectural
   responsibilities, and available tests; record unsupported or inapplicable
   concerns explicitly. Include principal source correspondence and supported
   connections between subjects, rather than an inventory of exposed symbols. Do
   not require internal mechanisms, occurrence identity, or failure variants
   that the selected areas deliberately defer. Do not create a separate
   assessment or multiply the sample size by the number of groups. Do not
   construct a second model, enumerate every method, or prescribe subject names
   and Facet organization.

3. **Reference facts and importance.** Record each reference fact with a stable
   local identity, a brief proposition, any conditions needed for its meaning or
   connections, and its source file and range. Classify the fact as essential
   when its omission would prevent a reliable account of the scoped design, or
   supporting when it adds useful explanation. Explain that classification
   briefly. Keep facts independently assessable and avoid counting restatements
   as separate coverage. The resulting coverage assessment is a shared sample,
   not proof of exhaustive source or behavioral coverage.

4. **Consumer probes.** Prepare a small fixed set of consumer
   probes, normally three to five per scope, with expected answers and source
   support. Exercise subject recognition, following relationships, and locating
   the responsibility and source affected by a bounded change. A probe may start
   from a failure or condition, but require only the navigation answer unless
   the selected account owns that detail. For a full-chain candidate, include a
   probe that connects a domain capability through its architectural and
   subsystem realization to state or an interface and a relevant check, where
   supported. Permit a qualified answer when source outside the allowlist would
   be needed. These probes evaluate the completed model; they are not a
   question-driven discovery requirement or additional input to the modelers.

5. **Freeze the assessment and track corrections.** Before step 1 under
   *Assess the candidates*, freeze the reference facts and probes and record
   their immutable commit or per-file SHA-256 hashes
   with a timestamp in the comparison record. If source review later exposes an
   error, retain that identified original, record the corrected version and
   rationale, and reassess every affected candidate against the revised basis.
   Do not adjust the sample selectively to favor one candidate's decomposition.

## Assess the candidates

Review all variants for one source scope against the same assessment before
combining findings across scopes. Keep the reviewer procedure and review extent
consistent, and record any change in reviewer or assessment basis. Do not repair
candidate models during comparison.

1. **Candidate identity, evidence, and eligibility.** Verify each candidate's
   source, tooling, rubric, invocation, and output identities. Read its
   construction outcomes, reconciliation outcome when in scope, deterministic
   checks, author self-reviews, and measurement completeness. Assess the model
   directly without using the independent review's findings as a substitute for
   source-backed judgment. Determine comparison eligibility, including evidence
   for any approved timing exception.

   Check that included source-inventory entries and Source References stay
   within the allowlist, and inspect available read traces for excluded source
   content accessed without citation. Record departures as changed conditions
   and exclude them from equivalent-condition savings claims. If traces are
   missing, report the resulting limit on source-boundary verification. Preserve
   failed, interrupted, and partial attempts with their own identities.

2. **Coverage of reference facts and connections.** Locate support for every
   reference fact in the candidate. Record supported, partial, missing, or
   contradicted coverage with model locations and the consequence of any gap. A
   mention without the required meaning is not full coverage. Summarize
   essential and supporting facts separately and apply the common rating
   anchors; do not derive coverage from populated-template counts.

   For sampled subjects, assess all applicable connections against source and
   the candidate's relationship-examination records. For Verification, follow
   `targets-for-testing` to eligible subjects and check the scenario evidence
   for each intended connection, including negative or conditional scenarios.
   Record missing or unsupported edges and the audit's extent; concise subject
   prose does not excuse an incomplete graph, and this sampled evaluation does
   not establish exhaustive completeness.

3. **Claim audit.** Audit the candidate's decision-relevant
   claims against source, including claims outside the reference sample. Record
   the audit's extent and any sampling limits. Use exact support, adjacent
   support, contradiction, and unknown consistently with the
   [evidence rules](../../guidance/foundations/core/repository-invariants.md#evidence-discipline).
   Cite errors and unsupported extensions even when the checklist did not
   anticipate them.

4. **Evidence for probe answers.** Attempt each consumer probe using only the
   candidate and its linked model content. Record the answer and model
   references before consulting the expected answer or source again. The
   reviewer may already know the source; only information supported by the model
   earns credit. A supported route through subjects, relationships, and evidence
   can fully answer a navigation probe. Record any detailed behavior learned
   through additional source investigation separately; it supplies no extra
   model credit. A pointer alone does not establish missing required meaning or
   a missing relationship.

5. **Ratings, findings, and quality floor.** Assign all six ratings, record
   critical, major, and minor findings, calculate the weighted total when all
   dimensions are assessed, and determine whether the quality floor is met.
   Check equivalent findings across candidates for consistent treatment.

A bounded construction comparison may examine author-complete groups without requiring reconciliation.
A full-chain comparison assesses the reconciled model. Comparative assessment
neither invokes modeling workflows nor establishes semantic acceptance of a
candidate. Final acceptance follows the shared
[independent-review policy](../../modelers/shared/system-model-completion.md#independent-review)
for a reconciled acceptance scope. If a candidate changes after assessment,
preserve the assessed revision and treat the changed result as a separate
attempt.
