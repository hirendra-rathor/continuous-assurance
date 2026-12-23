# AGENTS.md - repository root

Use this file for repository-level routing. Prefer a more specific nested
`AGENTS.md` when working inside a subtree.

For compact system model construction, reconciliation, and review in a prepared
model workspace, the selected workflow and its explicit runtime dependencies
govern required reading and validation. The repository-development reading,
validation, and delivery routes below do not add dependencies to those modeling
operations. They continue to govern changes to this repository's instructions,
contracts, and software.

Read `README.md` for the public skills and `docs/README.md` for the Design Graph toolkit.
Use `REPOSITORY_LAYOUT.md` for Modeler Factory, modeler, and model ownership and
the placement rules that apply during reorganization.

## Efficient Execution

Follow the [instruction-context rules](guidance/foundations/core/repository-invariants.md#instruction-context)
for required reading and reuse. Use bounded searches to identify affected
consumers before broadening the read or write set.

When moving material between owners, identify the affected consumers and move each rule with its
rationale and references. Check the result against its previous scope.

Batch related edits around a coherent change so definitions, contracts,
examples, and consumers agree before validating that batch. Reuse a prepared
environment; repeat setup when its inputs change or it is missing or broken.

Follow the [shared validation rules](guidance/foundations/core/repository-invariants.md#deterministic-and-semantic-validation)
for check selection and result reuse. Complete the required
[local pre-PR checkpoint](DEVELOPMENT.md#validation-checkpoints) before opening or
updating the pull request. During development, choose checks that exercise the
changed behavior. Each commit can use the evidence appropriate to its change.

Before changing test selection, classification, or CI cadence, follow the
[test-maintenance instructions](DEVELOPMENT.md#maintaining-test-classification).

## Foundation Routing

For repository work that creates, revises, or reviews authored artifacts or
instructions, read
`guidance/foundations/foundation-routing.md` before selecting detailed
guidance.

- If the task routes to an explicit workflow, follow the most specific
  `AGENTS.md` and workflow files. Let those workflow files determine which
  shared foundations to read.
- If the task does not route to an explicit workflow, use
  `guidance/foundations/foundation-routing.md` to select the smallest
  useful set of shared foundations.
- Use more specific nested `AGENTS.md` files, workflow files, schemas, and
  task-specific human direction to specialize or override shared guidance.

## Authored Artifact Quality

Treat persisted repository content as the final product, not as a compressed
trace of the analysis that produced it. Write the shortest complete form that
preserves the load-bearing context, rationale, conditions, and consequences
needed by its consumer. Remove generic filler, duplicated guidance,
speculative machinery, and detail owned by a referenced contract, but do not
achieve brevity by omitting why a rule exists, when it applies, or what decision
it supports.

Make each section read as one connected argument or procedure. Introduce the
relevant context before a requirement when it is not already clear, and use
direct imperatives only for actual operations or obligations; connect
neighboring sentences so they develop rather than merely enumerate the point.
Apply this standard to prose and structured artifacts alike: use precise names,
purposeful ordering, and brief field-local comments in YAML or other formats.
Before handoff, reread the persisted diff independently of the conversation and
revise abrupt fragments, generic language, stale assumptions, and text that is
not specific to this repository.

Choose terms for the intended reader, not merely terms that are unique within
the active domain. When the governing context has not already established a
concept, use a self-explanatory noun phrase and introduce any necessary
shorthand at first use; do not restate prerequisites the reader can reasonably
be expected to know. Attribute actions to the actor or process that performs
them and name the actual result rather than making a gate, issue, artifact, or
other passive object appear to act or receive a handoff.

Do not use issue-tracker identifiers or tickets as shorthand for requirements,
scope, ownership, status, or future work. State the underlying capability,
prerequisite, or condition in durable terms. Mention a tracker item only when
its identity is itself required by the artifact's operational or audit purpose,
and explain that role.

## Readable Technical Prose

Apply the shared [readable technical prose rules](guidance/readable-technical-prose.md)
to persisted artifacts and every Human-facing assistant message, including
questions, explanations, reviews, progress updates, and handoff summaries.

## Context And Impact

After locating the initial target paths for material repository work, use
`guidance/context-and-impact.md` to establish the required context
and evaluate affected consumers. Semantic Area impact follows whole-area
dependencies declared in the existing area manifests.

## Engineering Preference Routing

For documentation that guides development, review, or operation of this
repository's software, read `guidance/product-documentation.md`. It governs
what to retain, the domain/architecture/detailed-design distinction, operating
procedures, and durable diagrams. Apply it when a software change requires
documentation changes as well as when documentation is the primary task.

For work that creates, materially revises, or semantically reviews software
architecture, software design, executable code or tests, operational software
contracts or configuration, or implementation-facing documentation, read
`guidance/preferences/preference-routing.md` and select the smallest
applicable preference set. Selection follows the engineering output and
decisions the task owns, not whether execution is interactive or
non-interactive. Do not select engineering preferences for world-modeling,
research, or instance-artifact work unless the task also changes or reviews a
software-engineering output.

## Software Engineering Quality

Apply this section only when a task creates or materially changes executable
code or tests, whether directly or through a workflow; artifact-only work is
unaffected.

For substantial changes, keep modules cohesive and orchestration thin; split
independently evolving, reviewable, or testable responsibilities, not by line
count. Do not broaden a bounded task solely to shrink legacy files. Before
implementing, inspect neighboring code and architecture for shared behavior. If
material overlap makes refactor-first versus local-first a design choice,
present the exact candidates and tradeoffs and obtain the human decision before
a broad refactor or deliberate duplication. Do not generalize from superficial
similarity.

Test new or changed behavior with positive and risk-weighted negative cases at
the owning layer. Use error codes as a coverage inventory: cover each new or
changed rejection rule and assert any stable diagnostic it exposes,
parameterizing equivalent branches; avoid one test per syntactic branch,
Cartesian invalid combinations, and unrelated legacy backfill. Define
validators as fail-fast or diagnostic-aggregating. Aggregating validators
continue independent checks with usable prerequisites and stop only to prevent
unsafe, meaningless, or cascading checks; test both multiple independent faults
and a fatal prerequisite failure.

Start every new test file with a short module docstring or file comment naming
the production component or contract it exercises, the behavior it verifies,
and its test layer. Explain any boundary needed to distinguish it from nearby
suites, including whether it uses real policies or substitutes. Give shared
test-support files a header describing the fixtures or helpers they supply and
their consumers. Keep these headers current when a file's scope changes so a
reviewer can identify its coverage without reading the test bodies.

## Routing

- For the public skills-only plugin in `plugins/continuous-assurance/`, use `README.md` and
  `docs/maintainers/test-and-release-standalone-plugin.md`. For the four skills in
  `plugins/continuous-assurance-mcp/skills/`, use `docs/maintainers/develop-plugins.md`.
- For reusable artifact and Workflow representation Contracts under
  `contracts/`, use `contracts/AGENTS.md`.
- For reusable Semantic Area definitions, representation profiles, and local
  modeling methods, use the selected package under `modelers/` and its
  `semantic-areas/README.md`.
- For shared workflow foundations, preferences, and repository context
  guidance, use `guidance/AGENTS.md`.
- For workflows that create, review, or maintain workflows or shared workflow
  machinery, and for Modeler Factory ownership, use
  `modeler-factory/AGENTS.md`.
- For product-definition work, use `product/AGENTS.md`.
- For execution of an established modeling workflow or review of its results,
  start at the selected workflow under `modelers/compact/`. The detailed modeler
  directory is a future-purpose reservation with no execution workflow.
  This includes construction, reconciliation, maintenance, and independent review. Follow its
  required runtime references. Use the package's `AGENTS.md` when workflow
  selection is needed.
- For development of Continuous Assurance product behavior, modeling methods,
  reusable contracts, compiler, validation, graph-access, Design Explorer, or supporting
  implementation, read and follow
  `product/AGENTS.md` before making or reviewing a
  material decision or change. Its required-context guidance applies even when
  the work is outside the product directory; the product README provides
  decision-ownership navigation.
