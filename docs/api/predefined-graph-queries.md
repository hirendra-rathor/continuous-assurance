# Querying Corpus Lenses

`continuous_assurance.corpus_lenses` answers reviewed conversational questions
through Graph Access. Design Explorer consumes the results and owns presentation;
the same service is usable without an HTTP server or browser. First construct
Graph Access with the [query guide](query-a-design-graph.md), choose a discovered
`focus_identity`, and retain the same `tooling_root` used for that snapshot.

```python
from continuous_assurance.corpus_lenses import LensService, LensQuery

lenses = LensService(graph, tooling_root=tooling_root)
result = lenses.evaluate(LensQuery(
    graph.snapshot_id, focus_identity, "what-verifies-this",
))
payload = result.to_payload()
```

The [policy](../../contracts/continuous-assurance/lenses.yaml) binds each question
to registered predicates, a direction, and permitted connection categories.
It contains no Perspective, Facet, Aspect, or semantic-kind inventory. The
service discovers the focus's owned units and uses the captured predicate
endpoint constraints to determine applicability. New corpus units therefore
participate after a new snapshot is loaded without application configuration.
A new predicate requires an explicit reviewed binding before it answers a
conversational question. Predicate names and prose do not imply a binding.

`catalog(focus_identity)` evaluates the first page of each question. It returns
omission reasons as well as matching questions. `matched` means the page has
support; `empty` means an eligible, supported query exhausted its scope without
matches. `unsupported` means no bound predicate is registered; `inapplicable`
means the registered predicates cannot apply to the focus or its descendants.
`incomplete` means no support was returned but the computation could not
establish an exhaustive answer. Matching answers may also be incomplete.
Unavailable explicit focuses retain Graph Access's `scope-unavailable` error.
Missing support never establishes absence of a relationship in the system.
`missing_predicates` reports absent bindings only for captured Semantic Areas
and universal predicates. Areas outside the snapshot's selected contracts do
not produce missing notices. An incomplete registry cannot establish absence
and leaves this list empty while propagating incomplete coverage.
`LensEvaluation.scope_complete` distinguishes exhausted query scope from
unreturned record pages. Catalog consumers can use it to qualify a question
without treating their one-record probe as missing graph coverage. Both
`catalog(..., max_work=...)` and individual queries accept an explicit work bound.

Results retain authored endpoints, context, conditions, evidence, source
locations, and capture provenance. Incoming navigation does not invert a claim.
`aggregate=True` delegates to Graph Access's Facet summaries. Derived records
retain their supporting relationships; whole-Facet claims remain authored.
References remain available through ordinary Graph Access connection queries
and cannot satisfy a lens rule.

Each service captures policy and registry definitions once. Schema validation
and duplicate-identity validation fail fast before policy use. A query's
`max_work` applies to each constituent graph query; policy size is bounded by
the schema. Registry capture inspects at most 50,000 records. Incomplete
discovery propagates into the result instead of treating undiscovered kinds as
absent. `limit` and `support_limit` bound result pages; a continuation binds the
focus, snapshot, complete lens definition, aggregation, and bounds. Follow
`next_cursor` with the unchanged `LensQuery`. No cursor or derived answer is
published in the corpus.

If the policy cannot load, correct the reported policy or installation problem
and create a new service. A changed policy requires new queries without old
continuations. For an unavailable focus, inspect snapshot availability and choose
an available identity or prepare a new snapshot after correcting the corpus.
A rejected cursor requires the original query or a new query without that cursor.

The [lens exchange](../../contracts/continuous-assurance/corpus-interfaces.md#corpus-lens-exchange)
defines question meaning, applicability, and failure codes. The
[component view](../../src/continuous_assurance/corpus_lenses/design.mmd) depicts the
current Graph Access boundary under that exchange.
