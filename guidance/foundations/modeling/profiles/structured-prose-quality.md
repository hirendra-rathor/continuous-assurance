# Structured Prose Quality

Use this profile with `representation-quality` after selecting structured
prose. Add `decision-record-quality` when the artifact is a durable decision
record.

## Decision Structure

Structured prose `SHOULD` satisfy these checks:

- section order follows the reader's decision surface;
- base context appears before derived claims, implications, or advanced layers
  that depend on it;
- an embedded section states its local claim boundary instead of relying on
  unstated context from the parent document;
- claims, rationale, evidence, assumptions, uncertainty, and implications can
  be distinguished during review;
- headings name the question, decision, claim type, or artifact responsibility
  fulfilled by each section; and
- summaries do not erase disagreement, weak support, or residual risk.

Structured prose can carry synthesis that other representations cannot express
compactly. It `SHOULD NOT` hide reusable concepts or relationships that downstream
workflows must traverse, validate, or compose.

When a compact label is also the reference handle for an entity, resource,
artifact, or other identity-bearing unit, use a noun phrase. When the handle
instead names a proposition—such as an invariant, condition, transition rule,
or prohibited inference—use a short clause with an explicit subject and
predicate. The clause should say what holds or happens without making the
reader reconstruct a compressed noun phrase; adjacent fields can carry its
scope, evidence, rationale, and consequences.

## Structured Companion Content

When a named consumer requires deterministic extraction, schema validation, or
cross-reference checks, move the relevant fields or relationships into an
identified structured representation. Use prose around that structure for
explanation and synthesis rather than repeating the same semantic claims in two
independent authorities.

If most sections have become bundles of repeated fields, comparisons, sequence
steps, or relationship claims, rerun representation fit and retain prose only
for the judgment that remains.
