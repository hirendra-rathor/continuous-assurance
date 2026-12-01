# Verification Glossary

Use distinctions between test boundary, checking method, oracle, and real or
substituted collaborators when the selected account needs them. These descriptions
can overlap: a component test may also examine integration with a real database.
Available checks do not establish that any test ran or passed. Compact Verification
uses test-kind and intended-focus distinctions without examining assertions or
oracles; the entries below do not expand that investigation boundary.

Apply [Vocabulary Use](main.md) when discovering, describing, or reviewing
these subjects. The entries supply open descriptive vocabulary; the selected
Semantic Model and Representation Profile govern the retained account.

## Test Scope

| Term | Meaning and recognition |
| --- | --- |
| Unit test | Focuses on a small implementation responsibility, with its collaborator arrangement stated. A fixed function count and a requirement to mock everything would be misleading. |
| Component test | Exercises a coherent component through its boundary, including collaborating internals needed for that behavior. “Component” is the declared test boundary, not necessarily a deployment unit. |
| Integration test | Examines collaboration across an identified real boundary, such as a database provider or external service implementation. It can also have component scope. |
| End-to-end test | Exercises a named user-visible path across its participating layers. The path's endpoints and omitted environment remain explicit. |

## Methods And Oracles

| Term | Meaning and recognition |
| --- | --- |
| Example-based check | Uses selected inputs and expected observations to examine behavior. The fixtures do not establish all possible cases. |
| Fuzz testing | Repeatedly exercises a target with generated or mutated inputs to expose adverse behavior. A fuzz target establishes availability; the run and instrumentation establish actual findings. |
| Fault injection | Deliberately introduces a failure condition to examine the system's response. The injected condition and the observed consequence must both be named. |
| Assertion oracle | Interprets an observation against a stated predicate or expected value. The assertion's scope limits the conclusion. |
| Snapshot or golden-output check | Compares an observed representation with a retained expected representation. Normalization and intentional updates determine which changes the check detects. |
| Round-trip check | Applies a conversion and its counterpart, then checks a specified preservation property. It does not require generated inputs or prove each intermediate representation independently correct. |
| Compile-time acceptance/rejection check | Uses compilation success or failure as the observed outcome for selected programs. A failure must still be attributable to the intended condition. |

## Substituted Collaborators

| Term | Meaning and recognition |
| --- | --- |
| Test double | Replaces a collaborator for a test's purpose. Its behavior does not establish the real collaborator's behavior. The more specific role depends on configured behavior and observations, not the framework's class name. |
| Stub | Supplies controlled responses or failures so the subject can be exercised. Supplying responses alone does not assert which interactions must occur. |
| Mock | Checks expected interactions with a substitute, such as arguments or invocation counts. It may also supply stub responses. |
| Spy | Records interactions for later checking, optionally while forwarding to a real collaborator. A general mocking library can provide this behavior. |

Classify a substitute by how the test uses it. An object named `Mock` can
supply stub responses, check expected interactions, or record calls as a spy.
State the real and substituted boundaries before drawing a conclusion about
test scope or fidelity.
