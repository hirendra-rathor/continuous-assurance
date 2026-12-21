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

1. **Policy inputs.** The loader MUST capture the optional shared suite and its
   explicit inventory before parsing. It MUST retain requested names and
   resolved bindings, including links, within the package or tooling root.
   Policy preparation checks manifests against those bytes. The software
   supplies the shared suite. Area policies follow their area release.
2. **Policy closure.** Each universal check is limited to its module and
   declared dependencies. Each area phase uses bound modules and shared
   libraries. The engine MUST apply [binding qualification](../../contract_validation/design.md#definition-and-policy-boundaries)
   at each manifest pointer. An unusable module blocks every decision that needs
   its closure. Independent bundles MUST continue.
3. **Diagnostic origins.** Each execution failure MUST identify the owning
   manifest. Preparation diagnostics keep their locations across phases so
   shared findings appear once. Each phase adds candidate source locations only
   to its own findings.

### Input Agreement And Check Prerequisites

1. **Source.** The engine MUST check captured Markdown and system metadata bytes
   and evaluate source policies on located declarations decoded under the
   resolved models.
2. **Graph.** The engine MUST validate Facet ownership, input agreement, source
   coordinates and dependency records against the capture and apply universal
   and area graph policies. Snapshot validation MUST reuse the shared
   `content-references` check for typed fields and source bindings. Coordinate
   checks precede context reads without reparsing or rerunning policies.
3. **Both phases.** The engine MUST validate exchanges against shipped schemas
   and record the installed software release for shared policies. It accounts
   for native and Rego findings together, retaining each check's name and
   prerequisite codes.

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

OPA MUST receive only captured modules and phase facts. Execution MUST exclude
ambient state, network access, randomness and wall-clock time and respect the
[policy execution limits](../../contract_validation/design.md#policy-execution-limits),
including the macOS memory limitation. The engine MUST propagate tooling
exceptions for unusable OPA or schema configuration.

### Result Aggregation And Isolation

1. **Scope agreement.** The engine MUST check file and Perspective membership
   and uniqueness, sort without modifying inputs and reject results from
   different captures or scopes.
2. **Combined evidence.** The engine MUST combine both phases with compiler
   status and diagnostics under the [coverage rules](../../../../contracts/continuous-assurance/corpus-interfaces.md#coverage-and-outcome).
   Execution, prerequisites and semantic findings remain distinct. The engine
   MUST NOT depend on compiler classes or infer permission to publish.
3. **Report isolation.** Reports MUST contain detached nested values so edits
   cannot affect a phase result or another report.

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
