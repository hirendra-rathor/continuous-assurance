# Integrity Engine Design

The engine establishes conformance of supplied source and graph facts while
preserving the supplied facts and the scope of the selected inputs. It implements
the [validity conditions](../../corpus_compiler/design/corpus-compilation-criteria.md#validity-conditions)
and the [exchange contract](../../../../contracts/continuous-assurance/corpus-interfaces.md).
The compiler remains responsible for faithful declaration extraction and
projection completeness. Validation neither constructs a replacement graph nor
infers missing Claims, dependencies, or values.

## Review Views

| Review question | Diagram |
| --- | --- |
| Which package owns capture, evaluation, and result construction? | [Package flow](evaluation.mmd) |
| Which rule families share prerequisites and which can execute independently? | [Policy dependencies](policies.mmd) |

## Implementation Boundaries

### Capture And Policy Preparation

1. **Fix the policy inputs.** Capture the optional shared suite and its
   explicit inventory before parsing. Retain requested names and resolved
   bindings, including links, within the package or tooling root. Check
   manifests against those bytes. The software supplies the shared suite.
   Area policies follow their area release.
2. **Limit each closure.** Use each universal check's module and declared
   dependencies. Use bound modules and shared libraries for each area phase.
   Apply [binding qualification](../../contract_validation/design.md#definition-and-policy-boundaries)
   at each manifest pointer. An unusable module blocks every decision that
   needs its closure. Continue independent bundles.
3. **Preserve diagnostic origins.** Locate execution failures at the owning
   manifest. Keep preparation locations across phases so shared findings
   appear once. Attach candidate locations only to findings from that phase.

### Input Agreement And Check Prerequisites

1. **Source.** Check captured Markdown and system metadata bytes. Evaluate
   source policies on located declarations decoded under the resolved models.
2. **Graph.** Validate Facet ownership, input agreement, source coordinates
   and dependency records against the capture. Apply universal and area
   graph policies. Reuse the shared `content-references` check for typed
   fields and source bindings during snapshot validation. Check coordinates
   before reading context without reparsing or rerunning policies.
3. **Both phases.** Validate exchanges against shipped schemas. Record the
   installed software release for shared policies. Account for native and
   Rego findings together, retaining each check's name and prerequisite codes.

The dependency policy requires the `area-dependencies` check, so a graph that
disagrees with captured manifest declarations cannot supply dependency judgments.
Other universal checks continue. An unavailable Perspective version produces a
dedicated prerequisite diagnostic rather than silently skipping its range check.
Each area binding declares its own native requirements. The engine blocks a
decision when any binding for that entrypoint requires an unavailable check,
then evaluates distinct eligible decisions with the captured closure. A decision
uses the union of prerequisite codes declared by its bindings. Those codes make
coverage partial only when that decision emits them; a distinct decision's
ordinary finding with the same code does not acquire that prerequisite meaning.

### Isolated Policy Execution

Supply OPA only captured modules and phase facts. Exclude ambient state,
network access, randomness and wall-clock time. Follow the [policy execution limits](../../contract_validation/design.md#policy-execution-limits),
including the macOS memory limitation. Propagate tooling exceptions for
unusable OPA or schema configuration.

### Result Aggregation And Isolation

1. **Match scopes.** Check file and Perspective membership and uniqueness.
   Sort without modifying inputs. Reject results from different captures or scopes.
2. **Combine evidence.** Combine both phases with compiler status and
   diagnostics under the [coverage rules](../../../../contracts/continuous-assurance/corpus-interfaces.md#coverage-and-outcome).
   Keep execution, prerequisites and semantic findings distinct. Do not
   depend on compiler classes or infer permission to publish.
3. **Isolate reports.** Detach nested values so edits cannot affect a
   phase result or another report.

## Rule Ownership And Granularity

Universal Rego modules live together under
`contracts/continuous-assurance/validation-policy/integrity/`. Each rule family
has a colocated `_test.rego` suite. The shared suite manifest declares module
closures; runtime discovery does not load every Rego file in a directory.

| Module | Behavior and validity conditions |
| --- | --- |
| `kinds.rego` | V3: governing releases and usable kind/predicate registrations, including registered endpoint classifications. |
| `structure.rego` | V2, V7, V8: Claim identity conflicts, resolvable references, shared context content, typed references, and structural correspondence to declarations. |
| `relationships.rego` | V5: directed node, Facet-kind, and Aspect-kind endpoints, boundary permissions, universal endpoint pairs, and per-predicate cycles. |
| `dependencies.rego` | V6: area DAGs, direct Perspective authorization, and area accepted ranges, including the release governing an upstream Perspective. |
| `provenance.rego` | V7: evidence target kinds and selected source bindings. Python checks coordinate bounds against captured text. |
| `facts.rego` | Shared lookup and graph helpers. Ambiguous or unavailable prerequisites never select an arbitrary declaration. |
| `versions.rego` | Numeric triples and explicit half-open intervals used by dependency and context checks. |

The existing Python Facet validator retains containment, namespace, and file
ownership checks. Area policies retain V1 source forms, V4 content rules, and
predicate-specific cardinality or applicability constraints. Neither Python nor
universal Rego interprets free-form model prose as an executable rule.

## Failure And Verification Conditions

Graph completeness, phase completion, and validity remain separate. Missing or
ambiguous owners, targets, or registrations stop the checks that require them.
An incomplete graph remains available for local diagnostics, while checks that
infer absence from the whole graph require `complete: true`. A binding may name
`prerequisite_codes` when an otherwise executed policy could not check a dependent
condition. Error-free partial coverage cannot pass.

Area cycles are evaluated on area dependency edges. A failing version range does
not hide a cycle. Relationship cycles are evaluated separately for each predicate;
modeled loops remain permitted when that predicate allows them. Evidence and
navigation never supply dependency authorization.

Only Perspectives, Facets, and Aspects have Perspective containment. The
cross-Perspective predicate restriction compares endpoints within that hierarchy.
Source References and other context nodes have no inferred Perspective owner;
their permitted endpoint kinds and repository boundaries are still checked.
Duplicate area edges retain their own structural diagnostic. Equal ranges do not
change authorization, while conflicting ranges block the dependent comparison.

Colocated Rego suites use synthetic facts independent of the compiler. They
exercise accepted inputs and ownership, kind, endpoint, dependency, version,
cycle, and provenance hazards at the relevant owner. Python runtime tests cover
capability restrictions, malformed output, timeouts, capture, and aggregation.
Fresh Git fixtures exercise package interoperability, complete failure versus
partial coverage, changed inputs, policy failures, and corpus immutability.
