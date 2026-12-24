# Run predefined Design Graph queries

A **lens** is a predefined **Design Graph** query for a selected part of a
**system model**. Each lens specifies which relationships to examine and in
which direction. Design Explorer displays the questions below and uses
the same Python service to evaluate them.

| Question | Lens ID | What to inspect |
| --- | --- | --- |
| What does this depend on? | `what-does-this-depend-on` | Outgoing structural dependencies |
| What depends on this? | `what-depends-on-this` | Incoming structural dependencies |
| How is this realized? | `how-is-this-realized` | Stated subsystem contributions to a required capability |
| What tests target this? | `what-verifies-this` | Claims about intended test targets |
| What could be affected if this changes? | `what-could-be-affected` | Incoming dependencies that merit review, without predicting a failure |

## Discover and run a query

The Python service runs without a browser or HTTP server. Reuse `graph`,
`tooling_root` and `focus_identity` from [querying the graph](query-a-design-graph.md).
The focus can be a Perspective, Facet or Aspect in that snapshot.

The example lists the available lenses and retrieves all pages of
`what-verifies-this`. This lens identifies the intended targets recorded
for tests. It cannot establish that a test ran, passed or checked the
intended behavior.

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

In the [queue example](../../contracts/continuous-assurance/examples/corpus/corpus-context.yaml),
the model covers Architecture and Domain. Neither defines
`verification:targets-for-testing`, so this query returns `unsupported`.
That result says nothing about whether the software has tests.

The `catalog` method probes the first page of each lens and reports reasons
for omissions. When reading the result, distinguish coverage from pagination.

- **`scope_complete`** indicates whether the query covered the eligible
  scope. A partial search can still find matching records.
- **`next_cursor`** identifies another page of records. Only the cursor
  changes between pages. The focus, snapshot, lens definition, aggregation
  and bounds must stay fixed.

For the exchange representation of a page, call `result.to_payload()`.

## Interpret the answer

| State | Meaning |
| --- | --- |
| `matched` | Support was found. Check whether the search covered the full scope. |
| `empty` | The supported question exhausted its eligible scope without finding a match. |
| `unsupported` | No predicate bound to the question is registered. |
| `inapplicable` | Registered predicates cannot apply to the focus or its descendants. |
| `incomplete` | The search found no support and could not establish an exhaustive result. |

Even an exhaustive query can establish absence only within the snapshot.

- **Check the claim.** Inspect both endpoints, conditions, context, evidence,
  source locations and provenance. Incoming navigation preserves the
  direction of the original claim.
- **Inspect the supporting records.** With `aggregate=True`, derived Facet
  summaries retain their support. Claims authored about a whole Facet
  remain separate from these summaries.
- **Look up ordinary references separately.** Content references are
  available through [connection queries](query-a-design-graph.md#follow-connections).
  They cannot satisfy a lens.

## Diagnose gaps

- **Check applicability.** The [question policy](../../contracts/continuous-assurance/lenses.yaml)
  defines which predicates, directions and categories a lens can follow.
  Its endpoint constraints must apply to the focus or its descendants.
  Added units appear in the next snapshot. A new predicate requires an
  explicit, reviewed policy binding.
- **Check registry coverage.** `missing_predicates` covers universal predicates
  and the Semantic Areas in the snapshot. Discovery inspects at most 50,000
  registry records. An incomplete registry leaves the list empty and signals
  incomplete coverage.
- **Check the bounds.** The `limit` parameter caps records and `support_limit`
  caps nested support. On a catalog call or request, `max_work` limits each
  underlying graph query. If the service rejects a cursor, restore the
  original request or start a new query.
- **Reload the relevant inputs.** For `scope-unavailable`, check the selected
  identity and snapshot. Correct the model and prepare a new snapshot if needed.
  A service captures the policy and registry once. For a changed, invalid or
  duplicate policy definition, correct the installation, create a new service
  and discard old cursors.

The [lens exchange](../../contracts/continuous-assurance/corpus-interfaces.md#corpus-lens-exchange)
defines errors and applicability. The [component diagram](../../src/continuous_assurance/corpus_lenses/design.mmd)
shows how the service uses Graph Access. Queries leave the model unchanged.
