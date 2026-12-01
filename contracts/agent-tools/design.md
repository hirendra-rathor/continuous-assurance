# Agent operation exchanges

These operational contracts serve the `agent_tools` Python functions, CLI, and
their tests. They define returned observations and command payloads, not source
eligibility, modeling meaning, or proof that an agent understood returned text.

The [file response schema](schemas/files.schema.yaml) governs bounded text reads. Each text segment preserves UTF-8 content, including original
line endings, with one-based source positions. Concatenate segment text in
response order and follow `next_cursor` until `complete` is true. The cursor is
opaque and bound to the selected root, paths or filters; keep those inputs and
their files unchanged between calls. There is no retained snapshot or server.

Record creation uses ordinary file permissions filtered by the process umask;
replacement preserves the existing file's permission bits. Publication remains
atomic and initialization refuses to replace an existing destination.

`max-bytes` bounds the complete UTF-8 JSON response plus its trailing newline.
It does not bind the enclosing agent harness's token limit. Use one bounded
result per tool response or budget the sum of batched results and wrapper text.
Oversized metadata produces an explicit error.

## Selected workspace inspection

`workspace.inspect` delegates to the shared bounded workspace capture operation.
Its [result schema](schemas/workspace-inspection.schema.yaml) preserves canonical
selection context, snapshot identity or unavailability, recorded qualification,
progress, and diagnostics. Roots supplied on the CLI are explicit operator grants;
MCP obtains those grants from client capabilities and consent before calling the
same operation. A selected path alone cannot extend the roots.

Access denial, replaced roots, invalid selection, and repository mismatch are
fatal. Independent compilation diagnostics may accompany readable content.
`association: operator-selection` explicitly leaves repository identity unverified
when comparable local metadata is unavailable. `checkout_verified: false` always
leaves current source freshness unverified. Historical qualification remains
evidence of its original validation; capture runs no producer policies.

## Construction guidance

`construction guidance` resolves a phase declared by
the selected package's `workflows/system-model-construction/guidance-bundles.yaml`.
Active guidance requires the available Compact modeler package; there is no legacy
workflow fallback.
The [guidance schema](schemas/guidance.schema.yaml) defines that configuration
and response envelopes. The manifest owns phase resource selection and
conditional routes; the workflow owns execution timing and boundaries. The
adapter selects paths without rewriting or summarizing their contents.

Guidance selection is read-only and requires no source checkout, corpus layout,
or construction records. A package root and Perspective group suffice before
invocation preparation. With an input file, construction selects its group;
reconciliation input without a group selects its declared Perspective IDs from
the current context, or all declared Perspectives when omitted. Resolving those
definitions does not establish that a Perspective has been constructed. The
workflow checks that prerequisite separately. Existing context owns the modeler
reference; a supplied reference must agree. Other construction operations retain
their prepared-root and record-directory requirements.

A packaged modeler using this construction adapter supplies
`workflows/system-model-construction/guidance-bundles.yaml` within its package.
This location is an adapter prerequisite, not a requirement for every modeler's
workflow. A modeler that uses another workflow defines its own orchestration.
The bundle may use YAML aliases to share stage prerequisites and conditional
text, including when the caller supplies an external package. The adapter uses
the bounded alias-bearing loader for this resource: cycles, duplicate keys,
merge keys, and expanded values beyond the loader's limits fail before guidance
resolution. Modeler and area manifests remain subject to alias rejection.

The adapter matches the selected group's areas by manifest `id`, reports their
release and layout versions, and resolves each bound resource within its
package. The bundle's `tooling` paths select shared resources beneath
the tooling root; optional `modeler` paths select instructions beneath the
selected package root. Method entrypoints
follow the configured paths.
An `includes` entry composes another phase before the current phase's resources;
cycles and missing included phases fail explicitly. Paths are deduplicated in
first-use order. The configuration cannot request a retired investigation-mode
file. Missing or unsafe mandatory paths fail before
selection or text delivery, including when only a subset was requested. The
adapter is fail-fast; it substitutes no other resource and follows no arbitrary
Markdown links. Conditional routes tell the agent when to read additional
methods, templates, or consumed definitions through the ordinary file reader.

`--list` returns a bounded selection of absolute required paths, area bindings,
and conditional routes without delivering instruction text. Its `next_cursor`
continues that selection. `--resource` requests one listed absolute path and may
be repeated. Unlisted paths fail with `invalid-guidance-selection`. Omission
preserves whole-phase delivery for existing callers. The agent requests only
required content unavailable in its own context; an independent reviewer makes
that determination from its own context. Selection stores no read history or
context ledger and polls neither instructions nor scope changes.

Each response contains one `reading` value under the file-reader contract.
The reader root is the common ancestor of the prepared tooling and area roots;
selected paths remain checked against their individual resource roots first.
The response's byte budget includes metadata and the nested reader result.
Follow `reading.next_cursor` with the same selectors, stage, and resource subset
until `reading.complete` is true. Completion covers the requested text, not the
whole phase when a subset was requested. The cursor remains bound to the phase,
area bindings, resolved paths, and their order; inputs must stay unchanged
throughout delivery. A bundle has no
persisted snapshot or resumption state. A complete bundle does not establish
that the modeler has loaded every conditional method or required definition.

## Source inventory proposals

Inventory proposals use the source-inventory policy schema and return a
[bounded draft summary](schemas/workflow-tools.schema.yaml). One shared
enumeration and declared convention rules produce a caller-named external draft;
conflicts stay uncertain/unresolved. The response is a bounded summary. Resuming
its delivery reads that draft without enumerating source again. The agent reviews
and edits it before ordinary inventory-refresh performs authoritative checks.
When the checkout is clean and matches the bound commit, the proposal uses only
committed entries so local caches cannot introduce exact selectors that fail in
another checkout. Local and dirty proposals continue to describe working files.
Operator overrides retain their selectors, priorities, and rules without current
matches. Conventions fill unmatched paths; invalid filenames and conflicting
operator rules remain visible as unresolved exceptions. Summary pages report
selector counts from the saved draft without another source observation.
Default conventions distinguish test files and fixtures from generic implementation
roots and formats. Ordinary documentation and assets inside test directories
are proposed as test fixtures; repository README and legal-notice files retain
their exclusions. Outside test directories, documentation and known asset
formats receive reviewable exclusions. Recognized language, template, build,
and configuration formats and script shebangs supply provisional
source classifications. Unrecognized files without a directory convention and
equal-priority conflicts remain explicit exceptions, not guessed classifications.

## Committed changes

The [Git change exchange](schemas/git-changes.schema.yaml) and
[evidence flow](git-change-flow.mmd) describe observations
from locally available full commit IDs B and T. `agent_tools.git_changes.analyze`
compares their trees by default. B must be an ancestor of T or equal T; an empty
comparison is valid. The caller supplies the already verified Repository identity,
Git worktree root, repository-relative source scope, and explicit managed-output
exclusions. The operation records that binding but does not establish baseline
trust, check cleanliness, or verify a model binding.

The `files` view reports endpoint additions, deletions, edits, renames, and type
changes. Before and after locators retain their commit, path, mode, and object ID.
Mode-only edits remain changes. A rename is included when either path is in
scope, with both paths retained and individually marked; Git similarity is
evidence for investigation, not proof of modeled identity. Unrelated `.assurance`
directories are not implicitly excluded. Submodules and symlinks remain object
metadata; the operation neither traverses nor dereferences them.
Records excluded by the declared scope, explicit exclusions or history selection are discarded before
portable-name validation; both locators of a retained rename must be representable.

History is optional evidence for a specific unresolved question. The `history`
view requires explicit file paths and an ambiguity reason. Every selected path
must be inside the scope, outside its exclusions, and not a directory at B or T.
It returns matching
parent comparisons for a bounded B..T traversal, including every merge parent
and merged branch work that began before B. It does not follow a first-parent
chain, infer a rename chain, replay model updates, or add transient paths to the
default worklist. Select further old names explicitly when observations warrant
that investigation. Intermediate changes that cancel before T have no endpoint
effect and require no history examination merely because they occurred.

Each request uses batched Git operations with shared output-byte and wall-time
bounds, capped rename matching, and bounded retained records. Endpoint results
sort by path; history follows Git's topological order and preserves parent order.
`complete` means all retained records were delivered through pagination.
`analysis_complete` separately states whether the selected analysis avoided
qualifications. Record or history caps and Git warnings preserve explicit
qualifications; `total` counts retained records. Hard byte/time limits, missing
objects, unsupported controls, invalid paths, non-commit IDs, non-ancestral
revisions, shallow progression, and grafted history fail explicitly. No partial
result from a failed Git process is presented as complete evidence.

Cursors bind the repository, immutable revisions, scope, view, investigation,
limits, and qualifications. Repeat those inputs through pagination; no session
or saved analysis is created. Keep local objects available until delivery ends.
The full JSON response and newline obey the ordinary file-reader byte budget.
Git reads preserve committed path bytes, including decomposed Unicode names,
and ignore ambient Git overrides, replacement objects, text conversion,
external diff programs, and optional locks. Rename similarity uses blob contents
without attribute files, so committed or dirty attributes and local diff drivers
cannot alter that observation. For distinct endpoints, nonempty `info/attributes`
is unsupported because Git gives it precedence without a read-only bypass.
Lazy fetching is disabled; unsupported
Git versions fail instead of falling back to a fetching operation. The adapter
does not fetch, check out revisions, refresh an index, or write source/model files.

`agent_tools.git_before.read_before` supplies old-version evidence for up to 100
explicit baseline paths within the declared source scope. It batches tree
metadata without enumerating selected directories, batches blob reads, checks
sizes before requesting content, and never
substitutes working-directory text. Each returned entry binds its baseline path,
commit, object ID, mode, size, and content state. UTF-8 regular files without NUL
bytes produce verbatim text segments with one-based positions and original line
endings. Concatenate a path's segments in response order. Stable segments contain
at most 512 characters and use the same entry pagination as changes.

Absent paths, directories, symlinks, submodules, unavailable objects, oversized
blobs, NUL-containing binary data, and non-UTF-8 content remain distinct states
without text. `content_complete` is false if any requested path cannot supply
text, Git reports a warning, or the segment limit omits evidence. Page completion
still means only that all retained entries were delivered. Unexpected object
availability changes or malformed batch output fail before returning evidence.
Cursors also bind each selected path's observed content state and size; restart
without a cursor after preparing previously unavailable objects.
The adapter writes no temporary source copy and does not fetch missing objects.
Repeated examination of target files continues through `files.read`; it does
not need this Git adapter.

## Modeler selection

Construction inputs may select a modeler reference and an absolute package root.
An existing corpus context owns that reference; conflicting modeler references
or package revisions reject the invocation. A context requires the current Corpus
Layout and uses its selected modeler's Semantic Areas.
Packaged guidance resolves the bundle's prerequisite paths relative to that
package, and area paths relative to its area supply. The response and basis
facts retain the modeler reference and root. Shared software schemas remain
owned by the executing tooling release.

## Validation diagnostics

Historical report reading remains available after retiring the per-group inventory,
basis-facts, record-validation and model-report producers. No writer creates old
validation references, archive directories or current-model state.

`validation diagnostics --report PATH` reads either report format without
running checks. It accepts `--limit`, `--max-bytes`, and `--cursor`. Pages retain
error-first order; their cursor binds the selected path and report contents.
Changing either rejects a continuation. The `diagnostic_page` definition in the
[record schema](schemas/records.schema.yaml) governs the response. `complete`
means every diagnostic has been delivered, independently of validation coverage.
Legacy record `detail` is projected as `message`; saved audit bytes stay intact.

An individual diagnostic that exceeds a page is returned as explicit JSON text
fragments with a diagnostic index, character offset, and completion flag.
Concatenating its fragments and decoding JSON reconstructs the whole diagnostic,
including its message and location. There is no silent truncation. Metadata that
cannot fit the budget returns `response-budget-too-small`. Invalid reports or
cursors fail explicitly; pagination never replaces validation evidence.

## Shared inventory

The [shared inventory contract](../continuous-assurance/model-lifecycle.md#shared-source-inventory)
extends the existing file-group vocabulary with directory and glob selectors.
The tool expands the policy against the bound repository and returns bounded
queries. It retains one shared `source-inventory.yaml`; group examination stays
in Markdown. The [source-inventory schema](schemas/source-inventory.schema.yaml)
owns the wire shape. Verified committed operation excludes ignored
untracked files through one batched index-membership query. A live untracked file
cannot satisfy an exact selector, even when the selector requests exclusion.
Record checks independently require cited files
to be regular files in the selected commit, even if eligibility was supplied by
hand. Membership paths and newly written Source References use Git's spelling
when a committed target exists. Filesystem aliases are accepted only when they
identify the same entry. A differently spelled bound scope or saved reference
fails with `source-spelling-mismatch` so maintenance can select the same Git tree
and join evidence by Git path. Hidden directories follow the shared inventory
contract's automatic exclusion rule, including unrelated directories named
`.assurance`. This inventory
rule does not change the whole-repository committed-source cleanliness check.


## Model lifecycle and maintenance

`agent_tools.model_lifecycle` implements the
[fixed-record lifecycle](../continuous-assurance/model-lifecycle.md#lifecycle-and-qualification).
`Lifecycle` owns durable invalidation, owner checks, checkpoints and final state
publication. Shared source binding and aggregate capture live in
`continuous_assurance.model_lifecycle`, so producers and runtime readers
compare the same bytes and schema definitions. `records` aggregates independent
handoff, inventory and source-citation diagnostics. Validation summaries retain
per-check outcome, coverage and counts. Diagnostic pages carry both diagnostics
and skipped items as entries, so repeated context stays bounded as either set
grows. Their cursors bind the complete saved report. `review` verifies explicit
conclusion origins and supersession; neither module infers semantic truth.
Construction tables name supporting source for the declared examination. Record
checks also accept the former “Entry points” column in retained handoffs.

Maintenance planning verifies the present model against B's successful receipt
before any target edits. It expands B's committed tree and T's live committed
scope under their selected policies, prunes before descending, and joins changed
paths to Aspect and Relationship Claim evidence consumers. A bounded analysis
that cannot finish fails explicitly. The workflow retains live obligations in
maintenance.md before editing and examines changed content for previously
unmodeled subjects. Continuation uses the partial checkpoint, not a reconstructed
pretence that current bytes still represent B.

The [model lifecycle guide](../../apps/agent-tools/model-lifecycle-operations.md) documents
commands and recovery steps. Current evidence uses the lifecycle schemas and fixed
record paths described there.
