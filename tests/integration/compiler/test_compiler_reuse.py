"""Increasing record rows must not repeat whole-document setup."""

from continuous_assurance.corpus_markdown import normalization
from continuous_assurance.source_markdown import parser


def test_large_record_table_reuses_document_work(compilation_inputs, monkeypatch):
    scenario = compilation_inputs
    path = scenario.corpus / "architecture/subsystem/queue.md"
    text = path.read_text()
    row = next(
        line for line in text.splitlines(keepends=True) if line.startswith("| Admit")
    )
    text = text.replace(
        row, row + "".join(row.replace("Admit", f"Admit {i}") for i in range(300))
    )
    path.write_text(text)
    scenario.commit()

    source_calls, parser_calls = [], []
    parse, markdown_it = normalization.parse_document, parser.MarkdownIt

    def document(captured):
        source_calls.append(captured.content)
        return parse(captured)

    def construct(*args, **kwargs):
        parser_calls.append(1)
        return markdown_it(*args, **kwargs)

    parser.markdown_parser.cache_clear()
    monkeypatch.setattr(normalization, "parse_document", document)
    monkeypatch.setattr(parser, "MarkdownIt", construct)
    result = scenario.run()
    assert result.graph_facts["complete"] and not result.diagnostics
    allocations = [
        n
        for n in result.graph_facts["nodes"]
        if n.get("aspect_kind") == "architecture:subsystem:responsibility-allocation"
    ]
    assert len(allocations) == 1
    records = allocations[0]["content"]["responsibilities"]["_rows"]
    assert len(records) == 302
    assert records[1]["responsibility"].startswith("Admit 0")
    assert records[300]["responsibility"].startswith("Admit 299")
    assert source_calls.count(text.encode()) == 1
    assert len(parser_calls) == 1
