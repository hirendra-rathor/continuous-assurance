# Hierarchy And Taxonomy Quality

Use this profile with `representation-quality` after selecting a hierarchy or
taxonomy. Apply hierarchy-specific checks only when parent/child structure is
part of the representation; a taxonomy may instead be flat or use multiple
classification axes.

## Classification Quality

A hierarchy or taxonomy `SHOULD` satisfy these checks:

- each classification axis has one declared meaning and a named set or family
  of allowed values;
- members classified on one axis use the same classification basis;
- aliases, canonical values, examples, occurrences, and specializations remain
  distinguishable;
- single-value, multi-value, and mutually exclusive membership semantics are
  explicit when they change interpretation or validation;
- independent axes remain independent instead of being forced into an
  artificial parent/child tree;
- an open vocabulary identifies how new values are admitted, while a closed
  vocabulary makes its exhaustive boundary explicit; and
- top-level groupings improve review and reuse rather than mirror discovery
  order.

When the representation is hierarchical, every parent/child edge `SHOULD` use one
declared relationship meaning, and members of a sibling group `SHOULD` use the
same classification basis. Distinguish type/subtype, whole/part,
category/member, and navigation grouping rather than mixing them in one tree.

When consumer queries routinely cross branches, require multiple parents, or
depend on relationships other than the declared classification predicate, use a
graph or a linked secondary representation for those relationships. Do not
overload the hierarchy or taxonomy with cross-links that change its
classification meaning.
