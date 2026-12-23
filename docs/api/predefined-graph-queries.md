# Run predefined Design Graph queries

A **lens** is a predefined question about a particular part of a system model.
For example, “What tests target this?” follows explicit claims about the
intended targets of tests. The answer identifies tests to inspect. It cannot
establish that they ran, passed or checked the intended behavior.

Design Explorer uses the same Python service. To ask a question without a
browser or HTTP server, keep `graph`, `tooling_root` and a `focus_identity` from
[querying the graph](query-a-design-graph.md). The focus can be a Perspective,
Facet or Aspect in that snapshot.

| Question | Lens ID | What to inspect |
| --- | --- | --- |
| What does this depend on? | `what-does-this-depend-on` | Outgoing structural dependencies |
| What depends on this? | `what-depends-on-this` | Incoming structural dependencies |
| How is this realized? | `how-is-this-realized` | Stated subsystem contributions to a required capability |
| What tests target this? | `what-verifies-this` | Claims about intended test targets |
| What could be affected if this changes? | `what-could-be-affected` | Incoming dependencies that merit review, without predicting a failure |

## Discover and run a query

```python
from dataclasses import replace
from continuous_assurance.corpus_lenses import LensQuery, LensService

lenses = LensService(graph, tooling_root=tooling_root)
for item in lenses.catalog(focus_identity):
    print(item.lens.id, item.state, item.scope_complete)

request = LensQuery(graph.snapshot_id, focus_identity, "what-verifies-this")
while True:
    result = lenses.evaluate(request)
    print(result.state, result.scope_complete, result.graph.records)
    if result.next_cursor is None:
        break
    request = replace(request, cursor=result.next_cursor)
```

`catalog` probes the first page of each question, including reasons for omission.
Use `scope_complete` to distinguish missing coverage from records still to page
through. Keep the focus, snapshot, lens definition, aggregation and bounds fixed
across pages. Use `result.to_payload()` for the exchange representation.

## Interpret the answer

| State | Meaning |
| --- | --- |
| `matched` | Support was found. Check whether the search covered the full scope. |
| `empty` | The supported question exhausted its eligible scope without finding a match. |
| `unsupported` | No predicate bound to the question is registered. |
| `inapplicable` | Registered predicates cannot apply to the focus or its descendants. |
| `incomplete` | The search found no support and could not establish an exhaustive result. |

Missing support cannot establish absence in the system. Inspect authored
endpoints, conditions, context, evidence, source locations and provenance.
Incoming navigation preserves the direction of each claim. With `aggregate=True`,
derived Facet summaries retain the supporting records. Whole-Facet claims
remain authored. Ordinary content references are available through
[connection queries](query-a-design-graph.md#follow-connections) and cannot
satisfy a lens.

## Diagnose gaps

- **Check applicability.** The [question policy](../../contracts/continuous-assurance/lenses.yaml)
  binds predicates, direction and categories. Endpoint constraints and the
  focus’s owned units determine applicability. New units participate in a new
  snapshot. A new predicate needs an explicit reviewed binding.
- **Check registry coverage.** `missing_predicates` covers universal predicates
  and the Semantic Areas in the snapshot. Discovery inspects at most 50,000
  registry records. An incomplete registry leaves the list empty and signals
  incomplete coverage.
- **Check the bounds.** `limit` bounds records and `support_limit` nested
  supports. Set `max_work` on a catalog call or request to bound each underlying
  graph query. A rejected cursor requires the original request or a fresh query.
- **Reload the relevant inputs.** For `scope-unavailable`, check the selected
  identity and snapshot. Correct the model and prepare a new snapshot if needed.
  A service captures the policy and registry once. For a changed, invalid or
  duplicate policy definition, correct the installation, create a new service
  and discard old cursors.

The [lens exchange](../../contracts/continuous-assurance/corpus-interfaces.md#corpus-lens-exchange)
defines errors and applicability. The [component diagram](../../src/continuous_assurance/corpus_lenses/design.mmd)
shows how the service uses Graph Access. Queries leave the model unchanged.
