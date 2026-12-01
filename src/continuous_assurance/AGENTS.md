# AGENTS.md - src/continuous_assurance/

Read the affected component requirements and shared contracts through
[README.md](README.md#requirements-and-contracts). Follow the
[diagram maintenance instructions](../../DEVELOPMENT.md#review-diagrams) when
changing behavior represented in a review diagram.

## Verification

`uv run --locked pytest -m scope_layouts` checks declarative layout reading,
format evolution, malformed inputs, and maintained Semantic Area structures.
The production integration cases in
`tests/integration/compiler/test_production_layouts.py` also compile changed
directory and Markdown rules, reject unusable selections and malformed members,
and add declared kinds without changing the readers. Semantic and graph checks
remain covered by their owning suites.

`make validate-authoring` runs the source, Markdown, and command tests, plus
integration checks with the existing example areas. Tests use disposable local
Git repositories and the prepared Python environment; the graph-policy
integration tests also require OPA. The test boundaries cover:

- Input identity and containment: local commits, symlinks, missing files and
  revisions, area versions and dependencies, and rejection of dirty or changed corpus checkouts.
  Local tooling and filesystem corpus fixtures require no Git metadata and preserve captured inputs.
- Normalization and source fidelity: all supported syntax facts, Unicode
  coordinates, original line endings, heading ancestry, escaped table cells,
  deterministic JSON, and compatibility with registry and policy consumers.
- Declaration errors: malformed context, missing or unknown fields, misplaced
  declarations, invalid table headers and rows, and typed cell decoding.
- Failure handling and command behavior: independent diagnostics aggregate;
  unusable documents retain usable siblings; fatal boundary failures stop
  dependent checks; report coverage and exit status remain distinct.

Integrated validation tests selected by `make validate-corpus` use bounded
example area packages with independently stated expectations. Create corpus
fixtures under pytest's temporary directory and use its normal retention and
cleanup; the tests must not depend on a personal checkout or a legacy product
corpus.

Choose other component checks from the
[development guide](../../DEVELOPMENT.md#focused-development-checks), and complete
its local pre-PR checkpoint before opening or updating the PR. Read the affected operating
guide when changing CLI arguments, result handling, or public Python calls.
