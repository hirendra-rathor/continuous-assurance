# Graph Quality

Use this profile with `representation-quality` after selecting a graph. Add any
specialized graph profiles whose conditions apply.

## Modeling Units And Predicates

Each node `SHOULD` represent one independently meaningful modeling unit, and
each edge `SHOULD` represent one predicate claim. Node metadata may carry attributes
that share the node's identity, evidence boundary, and lifecycle. Split a node
when combined content can vary or be reviewed independently; split an edge when
it contains independently supportable predicates. When
`modeling-and-representation` applies, use its concept- and
relationship-boundary tests rather than fragmenting elements merely to make them
smaller.

Place execution, decision, validation, observation, and control-effect edges on
the most specific modeled source responsible for the action. Keep a coarser edge
when that abstraction is the intended claim, the lower-level unit has not been
modeled, or the available support establishes only the coarse claim.

## Traversal And Reuse

Document the traversal questions, review surfaces, or downstream answers the
graph must support. Use direction, hierarchy, specialization, shard membership,
projected views, and presentation layers only when they support those questions.
Derive equivalent fan-out relationships instead of storing duplicates.

Do not create reusable graph content for a mechanical Cartesian product of
independent axes. Model the axes and let bounded scenario artifacts compose a
specific tuple. Promote a tuple to reusable graph content only when the
combination has supported semantics beyond the sum of its parts, such as a
distinct name, lifecycle, behavior, provenance, or review consequence.

Mechanical edge expansion makes exceptions harder to find and evidence more
expensive to maintain. When one relationship applies to a family, prefer a
precise shared abstraction plus specialization edges. Keep member-specific
edges when source support, behavior, assumptions, or the downstream answer
differs for that member.

## Rendered Graph

When a rendered graph is a review surface, make it legible and free of clipping,
ambiguous edge direction, misleading grouping, unexplained disconnected
elements, and unsupported visual implications of order, causality, ownership,
or acceptance.

When one graph contains nodes of different semantic kinds, make each node's
kind apparent before the reader follows its edges. Prefer labeled groups when
grouping does not imply unsupported containment or ownership; otherwise use a
consistent shape, label qualifier, or legend. A reader should not have to infer
from nearby prose that one unqualified node is an invariant while another is a
state element. A single-kind graph does not need redundant kind decoration
when its governing context already makes that kind unambiguous.

A labeled group may supply the semantic kind for every node it contains. When
the group remains visible in the review surface and contains only that kind,
keep each node label to the concept name or proposition and do not repeat the
group name as a prefix such as `Invariant —` or `State element —`. Repeat a
kind qualifier only when a group intentionally mixes kinds, a node is also
rendered outside the group, or the rendered surface can otherwise lose the
group context.
