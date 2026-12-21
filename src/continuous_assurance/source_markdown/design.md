# Markdown Syntax Adapter Requirements

The [Markdown front end](../../../product/design/architecture-specification.md#markdown-front-end)
MUST preserve captured source for declarations and diagnostics. Expose
parser-independent [source facts](../../../contracts/continuous-assurance/corpus-interfaces.md#source-facts).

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

1. **Isolate presentation.** Share the grammar and capacity guards. Keep
   capture instrumentation, cached heading formatting and request-local
   article rendering separate. Presentation must never mutate the capture
   parser or reinterpret facts.
2. **Bound extraction.** Advance by token index without copying link suffixes.
   Search nonoverlapping comment delimiters and stop at an unclosed opener.
   Retain the end of following whitespace for adjacency checks without
   repeated prefix copies. Preserve code exclusions.

Verification MUST cover Unicode coordinates, original line endings, heading
ancestry, escaped and excess table cells, deterministic output, and compatibility
with registry and policy consumers. The source and authoring suites exercise
those boundaries without making syntax conformance a claim of semantic validity.
