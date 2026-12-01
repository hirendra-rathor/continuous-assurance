# Tabular And Collection Quality

Use this profile with `representation-quality` after selecting a comparison
table, matrix, or list/register whose ordering is not the semantic review
surface. Apply only the subsection for each independently reviewed
representation kind.

## Comparison Tables

A comparison table `SHOULD` satisfy these checks:

- rows represent comparable units;
- columns represent stable attributes or review dimensions;
- a cell that carries a claim can be reviewed without reconstructing an
  unrelated prose argument;
- blank, unknown, not applicable, adjacent support, and contradiction remain
  distinguishable when collapsing them could change interpretation or action;
  and
- temporal, causal, or relationship-heavy knowledge is represented separately
  when it carries the primary meaning.

If a cell contains multiple independently supportable claims or requires an
extended rationale, move those claims into identified prose or structured
records and link them from the table. If temporal or causal relationships carry
the primary meaning, use a sequence, state machine, or graph and retain the
table only when a derived comparison view still serves a consumer.

## Matrices

A matrix is a specialized tabular representation whose modeled concept is the
relationship between two axes, not a general comparison across row attributes.
It `SHOULD` satisfy these checks:

- each axis is stable, meaningful, and named, and its members share a coherent
  type and abstraction level;
- row and column axes may represent different kinds only when the cell
  relationship between them is well defined;
- every cell has a declared interpretation;
- absence, unknown, contradiction, no coverage, not applicable, and not tested
  remain distinguishable when they change a finding or downstream action;
- sparsity is explained as meaningful rather than left ambiguous; and
- a matrix cell is not the only identity for a load-bearing claim that another
  workflow must reference directly.

Do not create a matrix merely because two lists exist. If the relationship
between the axes is not itself the review surface, retain separate lists or
choose the representation selected by the fit test.

## Lists And Registers

A list or register `SHOULD` satisfy these checks:

- items share a coherent primary type;
- item identity remains stable enough for review, update, and reference;
- ordering is declared when it carries meaning; and
- status, owner, evidence, freshness, or review state is explicit when changing
  that value can alter routing or downstream action.

If comparison across stable attributes is the primary job, use a comparison
table. If order is semantic, use a sequence. If parent/child classification or
many-to-many relationships carry the meaning, use the corresponding hierarchy,
taxonomy, or graph representation.

A register is a list with a stable identity and lifecycle contract. When future
workflows update entries, define identity, allowed status values, freshness
semantics, and removal or retirement behavior.
