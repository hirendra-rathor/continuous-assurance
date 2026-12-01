# Markdown Syntax Adapter Requirements

The adapter implements the product's
[Markdown Front End](../../../product/design/architecture-specification.md#markdown-front-end)
and produces the [source-fact exchange](../../../contracts/continuous-assurance/corpus-interfaces.md#source-facts).
It MUST preserve the captured source needed for declarations and diagnostics.
The source-fact exchange exposes no parser-specific tokens to its consumers.

Use the pinned `markdown-it-py` parser with CommonMark and pipe tables. The
adapter adds original source locations and retains extra table cells so malformed
rows cannot disappear through padding or truncation. Reuse heading, table, and
label normalization for definition readers and corpus decoding. Parser state
belongs to each invocation; consumers receive parser-independent syntax facts.
Keep the explicit nesting limit of 100 when configuring the parser's replacement
rule chains. Reaching that limit raises `ParseLimit` before content can be omitted.
Parser levels count both a list and its item, so 49 nested list levels or 99
nested blockquotes remain readable; the next level is rejected.

Before inline parsing begins, check the complete runs produced by the block
parser, including multiline paragraphs and individual table cells. Each run
may contain up to 32 KiB of UTF-8 text. A document has a 1 MiB work budget.
Charge each inline parse its byte length, with a minimum of 64 bytes so many
small cells also consume the budget. Nested image text and capture's repeat
reads of table cells consume the same allowance. Fenced code bypasses inline
parsing and retains its original text and spans.

`create_markdown_parser` owns that grammar and its capacity guards. Capture adds
source-location instrumentation to its cached instance. Design Explorer presentation
uses the same factory with separate instances: a cached heading formatter and a
fresh article parser whose rendering rules hold request-local state. Presentation
must not mutate the capture parser or reinterpret its source facts.

Link extraction advances through token indices without copying the remaining
tokens for each link. Declaration-comment discovery uses nonoverlapping opener
and closer searches and stops at an unterminated opener, preserving the existing
adjacency and code-exclusion rules without rescanning every later opener.
Each comment also records where its following whitespace ends, so adjacency
checks do not copy the growing prefix before each later heading.

Verification MUST cover Unicode coordinates, original line endings, heading
ancestry, escaped and excess table cells, deterministic output, and compatibility
with registry and policy consumers. The source and authoring suites exercise
those boundaries without making syntax conformance a claim of semantic validity.
