# Tests

Use this method to answer: What kinds of tests exist, which subjects do they
intend to test, and where is their source?

## Information Needed

Discover tests from the production tests selected for `verification` by the
[source eligibility policy](../../../methodology/main.md#source-eligibility-and-coverage-evidence).
Tests of example applications do not supply subjects. When excluded runner
configuration or another excluded input prevents an interpretation, retain that
limit.

Gather these inputs only as needed to identify the kind and intended subjects.
Follow fixtures and helpers only far enough to identify the test kind or target.

- **Test declarations, scenarios, and invoked operations** that support the
  intended focus and locate its source.
- **Setup and real or substituted collaborators** needed to distinguish the
  test kind or intended boundary.
- **Completed Domain, Architecture, Subsystem Design, and Subsystem Interfaces
  accounts**, with eligible production implementation needed to resolve target
  identities.

Use the scenario declaration and exercised inputs to identify a negative or
conditional focus. A repeated identifier establishes the duplicate condition.
A declaration naming preservation also identifies the intended outcome. Leave
exception expectations such as `pytest.raises` and catch-and-fail logic to the
investigating reader, along with assertion predicates, comparisons, and expected
output. When only the oracle specifies rejection, record the supported input
condition and target.

## Criteria for Identifying and Recording the Subject

- **Recognizing a test or family.** Retain a recognizable test or family with a
  supported kind and intended focus. Use names and paths as leads. Establish
  the account from the scenario and exercised code visible in the listing or a
  follow-up read. A shared runner or directory alone does not define a family.

- **When to group or split tests.** Group tests when kind and intended focus
  agree. Split them when a different intended target or test boundary needs
  independent navigation. Individual cases, parameter values, and fixtures
  need no separate Facets.

- **Test kind, arrangement, and intended behavior.** Select the
  [test kind](../semantic-model.md#verificationtest-kind) by intended boundary.
  Calling a component with a real helper can still be a component test. When
  the scenario targets their collaboration, classify it as integration even
  when both execute in one process. Put the concrete arrangement in
  `test-description` and the intended behavior in `intended-focus`.

- **Source evidence and its limits.** Cite source locations for the retained
  test or family through the existing evidence field. Retain useful inspected
  references from distinct files. Apply the shared
  [evidence stopping rule](../../discovery-and-review.md#evidence). Neither a
  representative citation nor a complete list of repeated occurrences
  establishes complete discovery of test subjects and intended-target
  relationships.

- **Eligible targets and the scope of each claim.** For each
  `targets-for-testing` claim, name an eligible Aspect in Domain, Architecture,
  Subsystem Design, or Subsystem Interfaces. Context explains the intended
  focus and any condition that distinguishes the target. Test intent must fit
  the target's meaning or responsibility. For a broader subject, name the
  part of its responsibility that the scenario specifically targets. Exclude
  State Management endpoints and the organizing `purpose-and-context` Aspect.

- **Intended targets to examine and limits on inference.** Examine every
  supported intended target, including targets of negative or conditional
  scenarios. Do not enumerate assertions or infer targets from their predicates.
  Incidental helpers, shared fixtures, containment, and call reachability do
  not establish intent. An unresolved correspondence for a retained test
  remains a gap.

- **Stopping conditions and limits on assessment.** Stop when kind, intended
  focus, source locations, and applicable target relationships are established.
  Do not run tests, evaluate assertion correctness, assess depth or
  completeness, calculate coverage, or judge sufficiency. A later investigating
  Assistant can follow the evidence and assess what the tests actually check.

### Test exclusions

If a test's production target is unclear, check the operation it calls, the
binding supplied by its setup, and any production declaration they identify.
Stop when those leads end.

1. **If the evidence shows the case has no intended production target in
   scope,** exclude only that case.
2. **If the evidence is inconclusive or a live target lacks a modeled
   subject,** record the gap for the owning construction group.

## Subject Naming

Name the intended activity or behavior, such as “Test duplicate-request intake”
or “Test callback row delivery.” Keep a condition in the title when it
distinguishes the focus. A family name should let the reader recognize the test
subject without implying that its assertions establish correctness.
