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

`corpus_sources` captures the optional shared suite and its explicit module
inventory before parsing fixes the input record. `ResolvedArea.members` and
`ResolvedPolicySuite.members` preserve requested member names and resolved file
bindings, including symlink resolution. The loader rejects paths outside their
owning package or tooling root.

`policies.prepare_policies` checks the decoded manifests against captured bytes
and builds `PolicyBundle` values. Each universal check gets its defining module
and declared dependency closure. Each area phase gets its bound modules and the
shared libraries. Missing modules block their consumers while usable bundles
remain available. The suite ships with the software; area bundles share their
Semantic Area release.

`policy_contract.qualify_bindings` supplies the same metadata checks used by
package validation and direct policy evaluation. Preparation retains usable
decisions after reporting an invalid entry at its manifest pointer. Bindings that
name the same entrypoint share one OPA decision, so invalid metadata on any of
them blocks that decision. The phase's
modules remain one compilation closure, so an unusable shared module still
blocks the entries that require that closure.

Each bundle records its owning manifest as the origin for execution failures.
Preparation diagnostics keep their original location in both evaluation phases;
the engine adds candidate source locations only to findings produced by that
phase. Combining results therefore retains one copy of a shared preparation
finding, even when its subject has different source and graph locations.

### Input Agreement And Check Prerequisites

`engine.evaluate_source` checks captured Markdown and system metadata bytes, then
passes the plan's resolved model bindings to the structural source decoder. It
consumes the decoder's located declarations and evaluates area source policies.
`engine.evaluate_graph` composes the existing Facet ownership
validator, captured-input checks, and universal and area graph policies.
`bindings` verifies input agreement, source bytes, graph source coordinates,
and area dependency records against captured declarations. The engine validates exchanges against its shipped schemas and records the
installed software release as the shared policy suite's execution provenance.
The native `content-references` check uses the shared contract validator to
compare projected references with typed node fields and their source bindings.
Snapshot validation reuses that check and checks reference coordinates before
a consumer can request their captured context. This consistency check does not
recompile Markdown or rerun the selected semantic policies.

`checks.GRAPH_CHECKS` binds each native operation to its name and prerequisite
codes. Both native and Rego findings contribute to the same phase accounting.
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

`contract_validation.policy_runtime` supplies only the captured modules and the
phase's fact envelope to OPA. Restricted capabilities exclude ambient state,
network access, randomness, and wall-clock time. A timeout or malformed response
blocks that entrypoint; independent entrypoints continue while the shared
[policy execution budget](../../contract_validation/design.md#policy-execution-limits)
permits them. That contract also records the unresolved macOS memory boundary.
Unusable OPA or schema
configuration raises its existing tooling exception.

### Result Aggregation And Isolation

`PhaseResult` carries execution and prerequisite status separately from semantic
findings. `results.validation_result` combines the two phases with the caller's
compiler status and diagnostics using the existing result schema. It rejects
results covering different inputs or scopes. This boundary does not import
compiler classes or authorize publication.

Caller-supplied scopes identify a set of files and Perspectives. The engine
validates membership and uniqueness, then orders them consistently without
modifying the supplied scope. Each constructed report owns its nested payloads,
so caller edits cannot change a phase result or a later report.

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
