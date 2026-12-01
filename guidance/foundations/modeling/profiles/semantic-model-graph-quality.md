# Semantic Model Graph Quality

Use this specialized profile with `representation-quality`, `graph-quality`,
and `modeling-and-representation` when a graph is a projection of an
authoritative semantic model or a cross-model integration map.

## Semantic Projection

Visible styles or labels `SHOULD` distinguish concepts and relationships owned by
the current model, referenced from another model, provisional, unresolved, or
derived when those distinctions affect review. A derived navigation edge must
not look like a directly authored predicate claim. Keep conceptual-attribute
detail outside node labels unless it is necessary to understand an identity
boundary.

A projection may omit semantic detail to focus review, but it must preserve the
authority, uncertainty, and reconciliation boundaries required by
`modeling-and-representation`. It must not establish a competing definition of
the projected concepts or relationships.

## Cross-Model Integration Maps

A high-quality integration map makes the load-bearing relationships needed for
integration review easy to inspect. Show concept ownership, provisional
assumptions, unresolved term mappings, and compatibility conflicts rather than
the union of every node and relationship in the participating models.
