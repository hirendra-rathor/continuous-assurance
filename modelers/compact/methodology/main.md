# Shared Workflow Method

Use this method to construct a bounded, source-supported account of a system
for further investigation. During construction, the executor examines useful
subjects and their relationships, and retains concise supported accounts for
Human navigation. Common depth limits explain the omitted implementation detail
without a separate account for every subject.

Each construction invocation produces one selected Perspective group. A
separately invoked reconciliation checks its identities, references,
relationship coverage, and consistency against the same source basis.
Construction completes connections when the later endpoint is established,
including authorized claims at prerequisite owners. Neither workflow updates a
model for codebase changes. Source inventory provides navigation and an
accountable boundary; it does not require semantic reconstruction of every
file.

## Required Context

The selected workflow is the execution entry point. Its required reading and
explicitly required dependencies define the instruction read boundary for
execution, repair, review, and resumption.

1. **Guidance for the next decision.** For construction, reconciliation, and
   review of their results, the package's
   [phase manifest](../workflows/system-model-construction/guidance-bundles.yaml)
   selects required resources and conditional routes. Use the shared
   [guidance delivery procedure](../../../apps/agent-tools/guidance-operations.md)
   to request only content unavailable in the receiving agent's context.
   Preparation guidance is available before corpus directories or input records
   exist. Load the phase needed by the next decision, including applicable
   conditional methods, templates, and consumed endpoint definitions. A
   reviewer selects its own required context through `final-review` for System
   Model Review after reconciliation.

2. **Evidence and output paths.** The workflow's ownership section defines the
   allowed evidence reads and output paths. Resolve those paths from the
   invocation before examining source or writing artifacts. A required input or
   output outside that boundary needs an explicit scope decision.

3. **Resuming interrupted work.** After interruption, recover the selected
   workflow, its candidate model and its construction records. Request only
   unavailable required content for the next decision. Recheck changed inputs
   before reusing validation or review. Do not restart a semantic survey solely
   because the conversation resumed.

## Selection and Prepared Inputs

The [input template](input.template.yaml) owns prepared construction and
reconciliation invocations. Keep invocation locations and executor inputs
transient; do not save input packets in the model. Construction and
reconciliation first apply
[Prepared Model Inputs](../../shared/prepared-model-inputs.md). The operator
supplies the prepared workspace, system boundary, questions or subject
constraints, and source profile.

1. **Package and area releases.** Use the initialized identities and selected
   package. Each area manifest in that package supplies its accepted ID and
   release. Record those pairs in the model context and check them before
   reusing a Perspective. A different release requires separate workflow
   qualification.

2. **Construction scope and Perspective dependencies.** Construction declares
   only the selected group's Perspectives in the prepared context and preserves
   existing declarations. Declare direct consumption of constructed
   Perspectives where retained claims require it, including every asserted
   cross-Perspective reference, in the direction permitted by the area
   manifests. A dependency on reusable definitions does not establish
   consumption of a modeled Perspective. Author only the selected group's
   Facets; a declaration or empty area is not completed construction.

3. **Evidence anchors and dependency records.** Assign Source Reference
   IDs only to evidence inspected. Store those anchors in
   `model/source-references.yaml`; explicit Perspective dependencies remain in
   the context.

## Records and Tooling

Apply [Model Lifecycle](../../shared/model-lifecycle.md) and its linked
operation guide. That procedure owns the fixed record set, deterministic
metadata, entry/completion checks, checkpoints and recovery. Query runs remain
read-only and create none of these authoring records.

1. **Invocation inputs.** Keep invocation inputs outside the selected model
   directory; retain only their necessary normalized facts in common metadata
   and state.

2. **Writing Facets.** Write Facets directly as Markdown under
   `model/<area>/<facet-kind>/<subject>.md`, using the selected profile and
   template. Create an area's directory only when writing its first Facet.

Do not mirror model content in an intermediate representation or author scripts
to generate semantic claims. Review changed paths against the operation's write
boundary.

### Retained Construction Records

1. **Group handoffs.** Each group's `construction/<group>/handoff.md` is its
   canonical discovery and examination account. Preserve the original subject
   table, justified scope changes, relationship examination, shared depth
   limits, self-review, and stable findings. Link the model’s accounts instead
   of repeating their explanations. Preserve concrete unfinished questions; an
   ordered traversal journal is unnecessary.

2. **Later groups’ handoff amendments.** A later group records connections
   added at prerequisite owners and resolved obligations in its own handoff.
   These amendments supply current coverage without rewriting the earlier
   production account.

3. **Eligibility and evidence reuse.** The source inventory owns eligibility;
   it contains no examination bits. A later group may reuse evidence only after
   judging sufficiency for its own questions.

4. **Records by phase.** Reconciliation owns `reconciliation.md` and leaves
   construction discovery and completion receipts intact. Review owns
   `review.md`; maintenance owns cumulative current amendments in
   `maintenance.md`. Common `state.yaml` keeps phase-specific receipts when
   `validation.yaml` is replaced.

No input, basis-facts, per-group inventory, record-validation JSON, full report
directory, or pass-history archive is produced by these workflows. Legacy
aggregate records require explicit rebuild; they do not establish the new
groups' prerequisites.

### Inventory Commands

Use `lifecycle inventory-refresh` to prepare the shared selector policy and
`lifecycle inventory-query` to read bounded summary, group, file or boundary
pages. The [operation guide](../../../apps/agent-tools/model-lifecycle-operations.md)
owns flags and examples. Retrieve every page needed for the decision. Requery
after source or policy changes; an old cursor cannot qualify new membership.

### Source Eligibility and Coverage Evidence

Create the inventory from repository file roles before discovering the system's
subjects or behavior. Use directory organization, file types, existing reviewed
classifications, and bounded inspection where a role remains unclear. A semantic
account of the system is not a prerequisite for selecting its production source.
Correct a classification centrally when later source examination disproves it.

The following matrix defines eligibility for construction and reconciliation.
Each included entry must have `kind: regular-file`. The additional file roles
in the table are selector distinctions within the existing `category` values;
they do not introduce new categories.

| `category` and file role | `state-and-subsystem` | `architecture` | `domain` | `verification` |
| --- | --- | --- | --- | --- |
| `production-source`: production implementation | Included | Included | Included | Included to interpret test targets |
| `production-source`: example implementation | Excluded | Excluded | Included for the example skim | Excluded |
| `test-source`: tests of production behavior and their fixtures | Excluded | Excluded | Excluded | Included |
| `test-source`: tests of examples and their fixtures | Excluded | Excluded | Excluded | Excluded |
| `mixed-source`: production implementation | Excluded | Excluded | Excluded | Excluded |
| `mixed-source`: examples | Excluded | Excluded | Included executable regions for the example skim | Excluded |
| `generated` or `other` | Excluded | Excluded | Excluded | Excluded |
| `uncertain` | Unresolved | Unresolved | Unresolved | Unresolved |

1. **Exclusions and file roles across groups.** Exclude `kind: symlink` and
   `kind: special` in every group. Exclude documentation, routine build and
   development tooling, dependency manifests and lockfiles, third-party or
   vendored source, installed environments, and caches in every group. These
   exclusions also apply inside example and test directories.

   Classify generated output as `generated` even when it is executable or
   consumed by a test. Documentation and routine tooling belong to `other`. An
   authored declaration that directly defines production behavior can be
   `production-source`; its file extension alone does not make it build
   tooling. Resolve that role in the shared inventory, without rediscovering it
   independently for each Perspective.

2. **Selectors for file roles.** Use shared `file_groups` with
   repository-relative `paths`, recursive `directories`, or supported `globs`.
   Distinguish production implementation, examples, production tests, and
   example tests through those selectors. A test fixture that resembles an
   application remains production-test evidence when it exercises the
   production system; a directory name such as `playground` does not by itself
   make it an example. Record each classification basis and selection reason.
   Keep `mixed-source` on exact `paths` with `regions`, including when
   excluded, and leave genuinely unknown roles `uncertain` with
   `selection: unresolved`.

3. **Shared and group selections.** Set shared selection to the union of the
   matrix's included files. Use `group_selection` exclusions to narrow that
   union for each group; these rules change `selection`, not `kind` or
   `category`. Follow the lifecycle selector precedence when rules overlap.
   Remove or revise conflicting exact rules when adopting this policy; a higher
   broad `priority` cannot override them.

4. **Directory pruning.** Prune wholly excluded dependency, environment,
   vendor, and generated directories before traversal. Preserve authored
   first-party modules even when their directory resembles a dependency layout.

5. **Preparing and reusing the policy.** When preparing the first source
   policy, the inventory creator may draft it with
   [`inventory propose`](../../../apps/agent-tools/inventory-proposals.md).
   Review the policy against this matrix, resolve exceptions, and pass the
   reviewed file to `lifecycle inventory-refresh --policy`. Later groups can
   reuse the shared policy.

6. **Checking group membership.** Before investigating source, query each
   selected group’s effective membership and check it against the matrix. Agent
   Tools validates selectors and current membership. The executor determines
   example roles and applies the matrix. Resolve unmatched paths and policy
   conflicts centrally, refresh, and query again.

7. **Evidence eligibility and coverage limits.** Each group consumes its
   resolved selection for both new reads and reused support. For a correction
   at another group's owner, use that owner's selection. An example that
   informs Domain cannot thereby support a technical Perspective. Production
   `mixed-source` is deliberately omitted even when it contains behavior:
   record the resulting coverage limit instead of claiming that the omitted
   behavior is absent.

Tools prune excluded dependency/environment roots before traversal, re-expand
current membership, and expose unresolved/unreadable boundaries. A stored complete
flag is usable only at its verified source, policy and resource basis. Handoffs
own examination and uninvestigated detail; neither file membership nor an earlier
group's source reading answers a new group's required question.

## Evidence and Human Authority

Apply the source-basis and proposition requirements, relationship strengths, and
stopping rules in `semantic-areas/discovery-and-review.md`. Evidence supports a
particular proposition. A consuming Assistant plans source investigation for the
current Human question; construction does not author separate entry points or
exploration plans. Neither citation presence nor deterministic conformance
establishes truth or human acceptance.

1. **Domain subjects and retained propositions.** Domain Intentions and Rules
   remain first-class subjects. Preserve each retained proposition’s subject,
   intended effect or constraint, necessary scope, and provenance. Keep a known
   condition or exception that changes that proposition; do not seek a broader
   failure or enforcement account merely to populate it.

2. **Accepted commitments and observed implementation.** Source reconstruction
   does not establish a human commitment. When an existing accepted commitment
   is supplied, preserve its authoritative record and reference it in the
   comparison. Keep the observed implementation account separate. The current
   source profiles do not encode promotion to human-confirmed intent; do not
   invent such a knowledge state or overwrite an accepted commitment with an
   inference. A contradiction requires an explicit finding and the responsible
   human's decision. Confirmation or promotion is a separate operation outside
   these workflows.

## Conformance, Review, and Delivery

The workflow's declared subject scope and stopping rules determine completion.
Unsupported required evidence remains partial. Agent Tools establishes
conformance and usable records; the executor judges support and subject
completion.

1. **Validation and author self-review.** Run `lifecycle validate`, inspect
   bounded diagnostics, and complete the owning Markdown account. A missing
   later group's Facets do not authorize creating them during validation. The
   executor completes the selected workflow's bounded author self-review and
   records its result in the handoff's Validation section.

2. **Publishing completion.** Publish completion through `lifecycle finish`; it
   repeats required current checks before state is written last.
   Author-complete groups can support later groups and reconciliation.

3. **Independent review.** After construction and reconciliation cover the
   declared acceptance scope, the operator invokes
   [System Model Review](../workflows/system-model-review/main.md) for the
   [single required independent review](../../shared/system-model-completion.md#independent-review).
   Its report preserves findings separately from author handoffs and binds
   their candidate, source, and governing inputs. Changed content invalidates
   affected conclusions under that workflow's contract.

The operator owns merge and publication decisions; a modeling workflow hands
off a candidate and never merges the result.

## Optional Measurement

When evaluating these workflows from a prepared source checkout, optionally use
the existing construction activity markers and offline analysis. The wheel
omits the measurement tools and evaluation contracts; skip this section when
using only a released runtime. Do not create a managed history to supply
measurement.

1. **Activity markers.** Before work begins in each turn, when purpose or
   subject changes, and after context recovery, emit one compact line, for
   example:

   ```text
   CONSTRUCTION_ACTIVITY {"activity":"investigation","purpose":"source-investigation","subject":"request admission","reason":"new-question"}
   ```

   The activity contract in `evaluations/system-model/measurement.schema.yaml`
   owns the permitted values. Record guidance loading, inventory, source
   investigation, authoring, representation repair, semantic correction,
   validation execution, report inspection, and finalization separately. These
   are observation labels, not completion evidence.

2. **Repair batches and diagnostics.** For a repair, supply a stable `batch`
   and `repair_origin` (`validation`, `self-review`, `other`, or `unknown`).
   When validation prompted it, retain a diagnostic export outside the selected
   model directory when repair analysis needs the pre-repair findings. Keep the
   batch identity across context recovery. Do not transcribe diagnostics or
   count errors; the operator derives those measurements from explicit external
   diagnostic exports through the
   [repair analysis procedure](../../../evaluations/system-model/context-and-completion.md#measure-validation-errors-and-repairs).

3. **Offline analysis.** The operator retains raw CLI and rollout logs outside
   Git, with explicit session and turn identities, then uses the existing
   analyzer:

   ```sh
   uv run --locked python -m tools.construction_measurement analyze \
     --cli /absolute/evidence/events.jsonl \
     --rollout /absolute/evidence/rollout.jsonl --thread-id SESSION --turn-id TURN \
     --resources /absolute/evidence/resources.yaml > /absolute/evidence/analysis.yaml
   ```

   Omit an unavailable log input and report missing counters or attribution as
   unknown. Root bindings and interpretation follow the evaluation's offline
   analysis contract; they do not import its modeling instructions. Use
   `analyze` for one session and `account` for several sessions.

4. **Reporting analysis in a handoff.** In construction or reconciliation
   handoffs, record the analysis location as an absolute path in inline code
   and report its limits. Do not make an external local path a Markdown link:
   record checks resolve local links only within the prepared roots.

No new measurement format or token estimate substitutes for observed usage, and
a fixture exercise establishes no full-system qualification.
