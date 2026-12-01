# Corpus Compilation And Validation Criteria

This design gives compiler implementers and reviewers explicit
conditions for judging a graph projection. It distinguishes whether compilation
finished, whether validation covered the requested scope, and whether that
scope conforms.

The conditions specialize the [compilation lifecycle](../../../../product/design/architecture-specification.md#compilation-and-validation-lifecycle),
[integrity requirements](../../../../product/design/domain-specification.md#integrity-and-quality),
and [exchange interfaces](../../../../contracts/continuous-assurance/corpus-interfaces.md).
Those contracts remain authoritative. The condition identifiers below support
design review and test traceability; diagnostic codes identify particular
failures and do not replace these conditions.

## Scope And Responsibility

A run has a declared scope: selected corpus commits or filesystem captures, corpus
files, Semantic Area releases and their captured members, registry sources,
selected layouts, and the executing software release. Completeness is relative
to that scope. It does not claim that the corpus describes every behavior of
the modeled system.
The run must not narrow its scope after encountering an error to report success.

The source loader selects commits or current corpus files, resolves area
releases, and captures bytes. The Markdown front end emits documents, syntax facts, locations, and
decoded declarations. The compiler consumes these upstream values, constructs
registries and graph records, and resolves semantic identities. A convenience
entry point may coordinate these components, but the graph-construction code
does not acquire repositories, reread corpus files, or implement another parser.
The integrity engine evaluates the applicable source and graph rules.

Local tooling and filesystem corpus inputs retain their `source: local-files`
provenance. A run may finish compilation using their captured bytes, but their
version labels do not
establish immutable production provenance. The [versioning rules](../../../../product/design/versioning-specification.md#digests-and-operator-facing-identity)
govern that separate limitation.

## Projection Completeness

Set graph-fact `complete: true` only when every condition below holds. A failure
leaves the projection diagnostic-only with `complete: false`. Conditions that
depend on unavailable or ambiguous input remain unestablished; they do not pass
because the compiler skipped them.

| Condition | Required property | Responsible component |
| --- | --- | --- |
| C1 — Bound inputs | Every required selected input is available under its declared repository/path binding. Corpus bytes come from the selected commits or filesystem capture. Source facts and graph facts identify the same captured inputs and supported layouts; execution provenance records the software release. | Loader establishes capture; compiler checks the supplied bindings. |
| C2 — Usable source facts | Every selected Markdown document was parsed. Document facts have usable identities, heading ancestry, and spans within captured text; the source-fact envelope conforms to its schema. | Front end and shared source-fact validator. |
| C3 — Accounted declarations | Every context node, path-derived Facet, layout-designated Aspect, and Relationship Claim row has a usable decoded declaration. Record-table rows remain typed content within their owning Aspect. No malformed declaration or row disappears without a failure. | Shared declaration decoder and compiler. |
| C4 — Available registries | Selected governing model and universal registry declarations can be projected without ambiguous definitions. Each used node kind, Facet Kind, Aspect Kind, and Claim predicate resolves to its governing registration. Required registry definitions are not invented from explanatory prose or templates. | Registry projection and compiler. |
| C5 — Unambiguous identities | Each node and authored Relationship Claim has one declaration for its identity. Repeated declarations fail even when their content matches. No first- or last-declaration-wins rule chooses meaning. | Compiler identity indexes. |
| C6 — Resolved references | Every declared owner, system, area, dependency target, evidence identity, Claim endpoint, and nested `$ref` target resolves uniquely within the selected inputs. The decoder checks the model-declared target kind and dependency scope; the integrity engine checks further semantic uses. | Compiler reference resolution. |
| C7 — Faithful materialization | Every usable declaration produces its specified graph record. The compiler preserves typed content, array order, conditions, evidence, and model-defined Markdown fields. It derives structural edges only from the convention's explicit fields and retains area dependency ranges and direct Perspective dependency identities. | Compiler materialization. |
| C8 — Traceable output | Nodes and Claims retain declaration or row locations; structural edges identify their origin; registry records identify their definition locations. The graph envelope conforms to its schema and its collections use the prescribed deterministic ordering. | Compiler and shared schema validator. |

Apply the [Corpus Markdown Convention](../../../../contracts/continuous-assurance/corpus-markdown-convention.md)
when checking C3 and C7. The [definition guide](../../../../contracts/continuous-assurance/authoring/semantic-area/main.md#semantic-model-declarations)
governs the reusable definitions used by C4, and the
[exchange contract](../../../../contracts/continuous-assurance/corpus-interfaces.md#graph-facts)
governs their graph records.

Completeness does not require an error-free semantic policy result. For example,
a transition whose source is a terminal state can be represented and checked by
the integrity engine. A missing target fails C6; an unregistered kind fails C4.
Missing required fields, unsupported encodings, and prohibited typed-reference
kinds prevent complete decoding under C3.

## Validity Conditions

The integrity engine must establish the applicable conditions below over the
requested scope. Shared validators retain ownership of their existing rules;
the compiler does not duplicate area policy logic or alter facts to pass a
check. Area-specific field definitions, thresholds, and predicate rules come
from the selected releases rather than this review document.

| Condition | Required property |
| --- | --- |
| V1 — Authoring conformance | Corpus documents satisfy the shared declaration convention and applicable Representation Profile and source-policy rules, including title, declaration placement, and table structure. |
| V2 — Identity and ownership | Identities are unique and match their declared namespaces. Each Facet belongs to one Perspective; each Aspect belongs to one Facet. A facet file contains one Facet and all its Aspects, with context nodes in the selected system metadata. |
| V3 — Governing kinds and releases | Each Perspective uses one selected area release throughout and mirrors that release in its version. Facet and Aspect classifications belong to the governing area and Facet Kind. Registered extensions are used only within their authorized scope. |
| V4 — Aspect content | Content supplies required fields, contains only permitted fields, and meets the kind's scalar types, structures, multiplicities, value memberships, reference-target constraints, and knowledge-state rules. No coercion or substitution makes an invalid value pass. |
| V5 — Relationship semantics | Each Claim uses its registered predicate, direction, permitted node, Facet, and Aspect endpoint kinds, cardinality, applicability, boundary rules, and cycle behavior. Structural edges match the permitted subject/object kinds for their predicates. |
| V6 — Dependency integrity | Area dependencies resolve and satisfy their accepted release ranges. Perspective dependencies resolve by identity within the selected corpus contexts; they select no independent version or revision. Both preserve consuming-to-upstream direction. Area dependencies form a DAG; Perspective dependencies are authorized by the governing area dependencies. Modeled-system relationships use their own predicate cycle rules. |
| V7 — Evidence and provenance | Required evidence resolves to permitted Source Reference nodes, with the evidence fields required by the governing contract. Locations and recorded inputs support the facts being checked. Passing this condition does not establish that the evidence proves the Claim. |
| V8 — Source/graph consistency | Validation evaluates the candidate and governing inputs used for compilation. Nodes, Claims, structural edges, typed references, and registries preserve the authored meaning, with no omitted required or invented semantic facts. |

Unknown, absent, deferred, and not applicable remain distinct knowledge states.
A state permitted by its Aspect Kind may satisfy V4 and does not by itself make
the projection incomplete. A missing required field also prevents complete structural decoding under C3. Quality measurements remain advisory unless the area
defines a hard threshold.

## Coverage And Outcomes

`SourceFacts.complete` reports loading/parsing completeness. Graph-fact
`complete` reports C1–C8. Validation-result `coverage` reports whether every
applicable source, compilation, and graph check finished over the stated scope.
These values answer different questions; none substitutes for another.

| Observed state | Validation result |
| --- | --- |
| The projection is incomplete, or any applicable check cannot finish. | `coverage: partial`; outcome `fail` when an error is established, otherwise `incomplete`. |
| The projection is complete, but source or graph policy evaluation has not finished. | `coverage: partial`; outcome `fail` when an error is established, otherwise `incomplete`. |
| The projection is complete and all applicable checks finished, with one or more error diagnostics. | `coverage: complete`, outcome `fail`. |
| The projection is complete and all applicable checks finished, with no error diagnostics. | `coverage: complete`, outcome `pass`; warnings may remain. |

A `pass` records all three completed phases: source, compilation, and graph.
An unavailable or unusable governing schema is a tooling prerequisite failure,
not proof that the corpus is invalid. The caller reports the failure and cannot
claim a validation pass. Independent checks aggregate findings only while their
prerequisites remain usable.

Neither a complete projection nor an integrity pass alone authorizes
publication. Publication additionally requires the applicable review acceptance,
production provenance, reconciliation of affected knowledge, and reconciliation
of the candidate with the shared publication branch. The producer publishes
changes and their required reconciliation together under the governing lifecycle.

## Verification Obligations

Tests should identify the conditions they exercise, using independent expected
facts instead of deriving their expectations with the compiler under test.

| Conditions | Required evidence |
| --- | --- |
| C1–C4 | A real loader/front-end/compiler run over disposable Git fixtures uses committed sources or explicitly supplied local area assets, with their distinct provenance. Missing inputs, malformed declarations, unusable models, and unsupported layouts cannot produce a complete projection. |
| C5–C6 | Forward and cross-file references resolve. Duplicate declarations, missing targets, and ambiguous targets produce source-linked failures; unrelated usable declarations remain inspectable. |
| C7–C8 | Multiple Perspectives and distinct Aspect Kinds produce the expected nodes, Claims, structural edges, registries, typed values, model-defined Markdown content, and provenance. Templates and navigation do not create instance facts. |
| C1, C5, C7–C8 | Repeating a run with the same captured inputs, including reordered selection requests, produces identical canonical graph JSON and diagnostics. Moving a selected system root preserves identities when its namespace and relative Facet paths stay the same; subsequent filesystem edits do not alter already captured inputs. |
| V1–V8 | Integrity-engine tests pair accepted inputs with negative cases for each rule family. Include a complete graph with an invalid content value or prohibited endpoint kind, and distinguish allowed modeled cycles from prohibited area cycles. |
| Coverage and outcomes | Consumer tests cover every outcome row, multiple independent failures, and a fatal prerequisite failure. No incomplete projection or skipped required check can contribute to a pass. A permitted unknown value can remain compatible with complete compilation and successful validation. |

## Universal Predicate Registry Boundary

The [predicate registry schema](../../../../contracts/continuous-assurance/schemas/graph-facts.schema.yaml)
represents universal predicates with explicit source/target kind pairs and the
location of each defining row. This preserves the Perspective-to-Facet and
Facet-to-Aspect cases of `contains` without permitting unintended combinations
or fabricating Aspect classifications. Area-qualified predicates retain their
Facet or Aspect endpoint constraints. Registry projection establishes C4; the
integrity engine uses the registrations when evaluating V5.
