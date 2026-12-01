# Verification Semantic Model

## Purpose and Scope

Verification identifies available production tests, their kinds and intended
focus, and source locations for further investigation. Test declarations,
scenarios, setup, and invocations establish the intended targets without
examining assertions or oracles. Group tests into a family when their
kind and intended focus agree. Retain arrangement details only when needed to
identify the kind or target, such as a real boundary versus a substitute.

Retain a test or family only when eligible test source defines a test of
production behavior. A production validator, standalone static analysis, or
diagnostic script alone is outside this scope. If a test invokes one of these
tools, model the test and identify the subject its scenario intends to exercise.

A target relationship records test intent. It does not establish that assertions
actually check that intent, that a test ran or passed, or that testing is deep,
complete, or sufficient. Those judgments belong to a later investigation.
State Management subjects are outside this area's target scope.

Each Facet identifies one subject and contains exactly one of every Aspect kind
declared for it. Required Aspects explain source-supported knowledge; unfinished
subjects remain explicit in construction records. An empty heading or missing
edge is not a disposition. Apply the [discovery
basis](../discovery-and-review.md) to bound investigation and qualify retained
claims.

## Competency Questions

| Question | Concepts and relationships used to answer it |
| --- | --- |
| What kinds of tests exist, which subjects do they intend to test, and where is their source? | Tests: verification approach. |

## Facet Kinds

| Facet kind | Section | Modeling concern | Facet boundary |
| --- | --- | --- | --- |
| `verification:tests` | Tests | What kinds of tests exist, which subjects do they intend to test, and where is their source? | One test or coherent family with the same kind and intended focus. Split families when their intended targets or test boundaries differ materially. |

## Tests

| Aspect kind | Meaning | Multiplicity |
| --- | --- | --- |
| `verification:tests:verification-approach` | The test kind, description, and intended focus identify available tests, with evidence locating their source and relationships naming supported intended targets. | Exactly one per subject Facet. |

## Value Definitions

### verification:test-kind

Choose the primary boundary that the scenario deliberately exercises. Its
description records real or substituted collaborators and techniques such as
fuzzing when these help a reader understand the arrangement.

| Value | Meaning |
| --- | --- |
| `"unit"` | The test targets one small implementation responsibility. |
| `"component"` | The test targets the behavior of a coherent component through its boundary, including the internals needed to exercise it. |
| `"integration"` | The test specifically exercises the collaboration across an identified real implementation boundary. |
| `"end-to-end"` | The test exercises a named user-visible path through its participating layers from entry to outcome. |

## Relationships

| Predicate | Label | Source kind | Target kind | Meaning | Outgoing count | Scope | Cycles |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `verification:targets-for-testing` | targets | `verification:tests:verification-approach` | `domain:intentions:intended-outcome`, `domain:domain-concepts:concept-definition`, `domain:domain-participants:role-and-contribution`, `domain:required-capabilities:capability-description`, `domain:domain-rules:rule-definition`, `architecture:system-context:system-boundary-and-context`, `architecture:architectural-participants:role-and-scope`, `architecture:runtime-units:execution-context`, `subsystem-interfaces:interfaces:interface-definition`, `subsystem-interfaces:exchanges:exchange-behavior`, `subsystem-design:components:role-and-implementation`, `subsystem-design:local-capabilities:capability-description`, `subsystem-design:configuration-controls:configuration-description` | The available test intends to test the target subject as characterized by its account. Context names the intended focus and any condition needed to identify that target. Declarations, scenarios, setup, or invocations support the connection; it asserts neither actual assertion coverage, execution, success, proof, adequacy, nor Human acceptance. | Zero or more independently supported claims. | cross-perspective | forbidden |

All predicates use the [package relationship
rules](../discovery-and-review.md#relationships): one directed claim, nonempty
context, evidence bound to the recorded source basis, and examined endpoints.
Zero outgoing claims are structurally permitted; the shared relationship rules
still require examination of applicable connections and explicit incomplete
coverage for unresolved correspondence. Predicate cycles are forbidden. Reverse
navigation uses an existing claim; no duplicate inverse or composed claim is authored.

When an endpoint meaning, its applicability, or supporting source changes,
reconsider each affected claim and its consumers; retain, narrow, revise, or
withdraw the claim on that basis.

| Content reference | Source | Target | Meaning and constraint |
| --- | --- | --- | --- |
| `references` | Every local Aspect. | An Aspect in this area or a declared upstream area. | Consume its meaning without copying it or asserting an undeclared predicate. |

An intended scenario or condition may appear in relationship Context without
being repeated in the target's short account. Establish from the test's focus,
the target account, and implementation correspondence that the intended behavior
belongs to the named subject. A name or path alone, incidental execution, helper
use, containment, or reachability does not establish intent. Verification does
not invent upstream requirements or infer targets through transitive links.
An unresolved correspondence remains a gap; do not analyze assertions to fill it.

### Predicate Examples and Maintenance

These hypothetical contrasts illustrate the declared meanings. Establish their
premises from the source of the system being modeled before authoring a claim.

| Example | Valid | Invalid | Guidance |
| --- | --- | --- | --- |
| `verification:targets-for-testing` | A duplicate-request scenario creates a request book and invokes its intake operation twice with the same identifier. Its declared focus and calls support the intake capability and applicable duplicate-request rule as intended targets. | Link the test to a fixture helper, a containing subsystem, or state merely because execution reaches it. Treat the scenario as evidence that an assertion correctly checks rejection or preservation. An organizing purpose is not an eligible aggregate target; connect supported specific intentions or rules instead. | Reconsider the connection when the declared focus, scenario, invocation, relevant setup, or target meaning changes. Assertion adequacy remains a later investigation. |

## Dependencies and Unresolved Knowledge

Domain, Architecture, Subsystem Design, and Subsystem Interfaces own the
eligible intended subjects. Verification references their canonical identities
without changing their meaning or supplying missing requirements. State
Management has no direct dependency or target relationship here. State remains
available through the ordinary graph for investigations that need it.

A missing target correspondence remains a gap. Source inspection can still
identify a test's kind and focus without rebuilding upstream knowledge or
claiming the target relationship is complete. Changes to test source reopen the
affected account for review at this same boundary; they do not introduce an
assertion-analysis obligation.

The manifest fixes the accepted upstream releases. Apply the shared source-basis
rules when judging examination and completion. Keep discovered
contradictions visible. A gap does not waive required structural integrity, and
an evidence link does not settle truth or authority.
