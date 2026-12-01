"""Check how the Markdown front end normalizes text into located source facts.

The suite uses real schemas and parser behavior, including source coordinates,
JSON copying, diagnostics, and bounded link/comment scans. Declaration
interpretation has separate suites.
"""

from copy import deepcopy

import pytest

from continuous_assurance.corpus_markdown import parse_sources
from continuous_assurance.source_markdown import parse_document
from continuous_assurance.source_markdown.parser import ParseLimit
from continuous_assurance.source_markdown.positions import SourceText
from continuous_assurance.source_models import CapturedFile, FileSelection
from continuous_assurance.corpus_sources import LoadedSources
from continuous_assurance.contract_validation.corpus.source_facts import (
    validate_source_facts,
)
from continuous_assurance.semantic_areas.value_sets import project_value_sets
from continuous_assurance.diagnostics import canonical_json


def nested_blocks(kind, depth):
    if kind == "list":
        return "".join("  " * level + f"- item {level}\n" for level in range(depth))
    return "> " * depth + "deep\n"


@pytest.mark.parametrize("kind,line", [("paragraph", 3), ("multiline", 3), ("cell", 5), ("extra-cell", 5)])
def test_oversized_utf8_runs_are_located_before_inline_parsing(monkeypatch, kind, line):
    from markdown_it.parser_inline import ParserInline
    from continuous_assurance.source_markdown.parser import MAX_INLINE_BYTES

    half = "é" * (MAX_INLINE_BYTES // 4)
    text = half + ("\r\n" if kind == "multiline" else " ") + half
    if kind in {"cell", "extra-cell"}:
        text = "| Header |\r\n| --- |\r\n| " + ("ok | " if kind == "extra-cell" else "") + text + " |"
    raw = "# Intro\r\n\r\n" + text
    original = ParserInline.parse
    def measured(self, src, *args):
        assert len(src.encode("utf-8")) <= MAX_INLINE_BYTES
        return original(self, src, *args)
    monkeypatch.setattr(ParserInline, "parse", measured)
    files = (CapturedFile(FileSelection("repo:example", "limit.md"), raw.encode()),
             CapturedFile(FileSelection("repo:example", "other.md"), b"# Other\r\n"))
    loaded = LoadedSources((("repo:example", "a" * 40),), files, (), (), ())
    payload, errors = parse_sources(loaded)
    assert [doc["source"]["path"] for doc in payload["documents"]] == ["other.md"]
    error, = errors
    assert error["code"] == "corpus.markdown-unusable" and "32 KiB" in error["message"]
    assert error["location"]["path"] == "limit.md" and error["location"]["span"]["start"]["line"] == line


def test_document_budget_precedes_inline_work_and_resets_for_each_document(monkeypatch):
    from markdown_it.parser_inline import ParserInline
    from continuous_assurance.source_markdown import parser

    monkeypatch.setattr(parser, "DOCUMENT_INLINE_BUDGET", 256)
    md, env = parser.create_markdown_parser(), {}
    with monkeypatch.context() as patch:
        patch.setattr(ParserInline, "parse", lambda *args: pytest.fail("ran inline parser before preflight"))
        with pytest.raises(ParseLimit, match="document-wide"):
            md.parse("short\n\n" * 5, env)
    for _ in range(2):
        assert md.parse("short\n\n" * 4, env)
    monkeypatch.setattr(parser, "DOCUMENT_INLINE_BUDGET", 128)
    with pytest.raises(ParseLimit, match="document-wide") as nested:
        md.parse("short\n\n![caption](image)", env)
    assert nested.value.span["start"] == {"line": 3, "column": 1}
    # Capture parses header and body cells again to retain excess cells and spans.
    monkeypatch.setattr(parser, "DOCUMENT_INLINE_BUDGET", 192)
    with pytest.raises(ParseLimit, match="document-wide") as rejected:
        parse_document(CapturedFile(FileSelection("repo:test", "table.md"), b"| H |\n|---|\n| V |\n"))
    assert rejected.value.span["start"] == {"line": 3, "column": 3}


def test_boundary_run_and_long_fenced_code_preserve_source_spans():
    from continuous_assurance.source_markdown.parser import MAX_INLINE_BYTES

    paragraph = "é" * (MAX_INLINE_BYTES // 2)
    code = "x" * (MAX_INLINE_BYTES + 1) + "\r\n"
    raw = paragraph + "\r\n\r\n~~~text\r\n" + code + "~~~\r\n\r\n[a](b)\r\n"
    document = parse_document(CapturedFile(FileSelection("repo:test", "boundary.md"), raw.encode()))
    facts = document["facts"]
    assert next(f for f in facts if f["kind"] == "paragraph")["text"] == paragraph
    assert next(f for f in facts if f["kind"] == "code")["text"] == code
    assert SourceText(raw).slice(next(f for f in facts if f["kind"] == "link")["span"]) == "[a](b)"


@pytest.mark.parametrize("kind,depth", [("list", 10), ("list", 49), ("quote", 99)])
def test_parser_retains_nested_blocks_below_its_capacity(kind, depth):
    text = nested_blocks(kind, depth)
    document = parse_document(CapturedFile(FileSelection("repo:example", "nested.md"), text.encode()))
    assert document["text"] == text
    if kind == "list":
        assert sum(fact["kind"] == "list" for fact in document["facts"]) == depth
        assert any(fact.get("text") == f"item {depth - 1}" for fact in document["facts"])
    else:
        assert [fact["text"] for fact in document["facts"]] == ["deep"]


@pytest.mark.parametrize("kind,depth", [("list", 50), ("list", 1000), ("quote", 100), ("quote", 1000)])
def test_parser_rejects_nested_blocks_at_capacity_without_recursion_escape(kind, depth):
    captured = CapturedFile(FileSelection("repo:example", "nested.md"), nested_blocks(kind, depth).encode())
    with pytest.raises(ParseLimit, match="Markdown nesting exceeds the parser's capacity"):
        parse_document(captured)


def test_source_fact_copies_do_not_carry_parser_runtime_indexes(source_facts_from_text, monkeypatch):
    def reject_runtime_copy(self, memo):
        raise AssertionError("A source-fact exchange must contain only JSON values")

    monkeypatch.setattr(SourceText, "__deepcopy__", reject_runtime_copy, raising=False)
    payload = source_facts_from_text("# Example\n\nA captured paragraph.\n")
    copied = deepcopy(payload)
    assert canonical_json(copied) == canonical_json(payload)


@pytest.mark.parametrize("ending", ["\n", "\r\n", "\r"])
def test_unicode_positions_and_original_line_endings(
    source_facts_from_text, tooling_root, ending
):
    text = ending.join(
        [
            "# Title",
            "",
            "π🙂 [**label**](guide.md)",
            "",
            "## Declaration",
            "```corpus",
            "form: relationships",
            "```",
            "",
        ]
    )
    payload = source_facts_from_text(text)
    assert validate_source_facts(tooling_root, payload) == []
    document = payload["documents"][0]
    assert document["text"] == text
    source = SourceText(text)
    facts = document["facts"]
    assert facts[0] == {
        "kind": "heading",
        "id": "f1",
        "text": "Title",
        "level": 1,
        "document_level": True,
        "heading_path": [],
        "span": {"start": {"line": 1, "column": 1}, "end": {"line": 2, "column": 1}},
    }
    link = next(fact for fact in facts if fact["kind"] == "link")
    assert link["label"] == "label"
    assert link["target"] == "guide.md"
    assert link["span"]["start"] == {"line": 3, "column": 4}
    assert source.slice(link["span"]) == "[**label**](guide.md)"
    code = next(fact for fact in facts if fact["kind"] == "code")
    assert code["text"] == "form: relationships" + ending
    assert len(code["heading_path"]) == 2
    assert canonical_json(payload) == canonical_json(source_facts_from_text(text))


def test_heading_facts_retain_document_level_selection(source_facts_from_text, tooling_root):
    from continuous_assurance.source_markdown.headings import document_headings

    payload = source_facts_from_text(
        "# Title\n\n  ## Section\n\n> ## Quoted\n\n- ## Listed\n\n"
        "```markdown\n## Literal\n```\n\n### Nested section\n")
    assert validate_source_facts(tooling_root, payload) == []
    document = payload["documents"][0]
    headings = [f for f in document["facts"] if f["kind"] == "heading"]
    assert {f["text"]: f["document_level"] for f in headings} == {
        "Title": True, "Section": True, "Quoted": False, "Listed": False, "Nested section": True,
    }
    assert [f for f in headings if f["document_level"]] == document_headings(document)


def test_nested_headings_cannot_change_document_ownership(source_facts_from_text, tooling_root):
    payload = source_facts_from_text(
        "# Title\n\n## Section\n\n> # Quoted\n> Quoted text\n\n"
        "- ### Listed\n\n  List text\n\nAfterwards\n\n"
        "| Name |\n| --- |\n| Value |\n\n### Child\n\nChild text\n"
    )
    assert validate_source_facts(tooling_root, payload) == []
    facts = payload["documents"][0]["facts"]
    title, section, child = [f for f in facts if f.get("document_level")]
    for fact in facts:
        if fact is title:
            expected = []
        elif fact is section:
            expected = [title["id"]]
        elif fact.get("text") == "Child text":
            expected = [title["id"], section["id"], child["id"]]
        else:
            expected = [title["id"], section["id"]]
        assert fact["heading_path"] == expected


@pytest.mark.parametrize("note", ["> ### Note\n> Questions evolve.", "- ### Note\n\n  Questions evolve."])
def test_nested_heading_notes_do_not_hide_competency_questions(source_facts_from_text, note):
    from continuous_assurance.semantic_areas.explanations import read_explanation

    document = source_facts_from_text(
        "# Model\n\n## Purpose And Scope\n\nExplain the system.\n\n## Competency Questions\n\n"
        + note + "\n\n| Question | Concepts And Relationships Used To Answer It |\n"
        "| --- | --- |\n| What runs? | Subsystems. |\n"
    )["documents"][0]
    explanation, errors = read_explanation(document)
    assert errors == []
    assert explanation["competency_questions"][0]["question"] == "What runs?"


@pytest.mark.parametrize("blank", ["", "\n\n", "\r\n\r\n"])
def test_bom_preserves_original_coordinates_and_serialized_reparsing(
    source_facts_from_text, tooling_root, blank
):
    from continuous_assurance.source_markdown.normalization import document_tokens

    text = "\ufeff" + blank + "# Title\r\n\r\n[link](target)\r\n"
    payload = source_facts_from_text(text)
    assert validate_source_facts(tooling_root, payload) == []
    document = payload["documents"][0]
    assert document["text"] == text
    title = document["facts"][0]
    assert title["kind"] == "heading" and title["text"] == "Title"
    assert title["span"]["start"]["column"] == (1 if blank else 2)
    assert SourceText(text).slice(title["span"]) == "# Title\r\n"
    assert [(t.type, t.content, t.meta) for t in document_tokens(dict(document))] == [
        (t.type, t.content, t.meta) for t in document_tokens(document)
    ]


def test_all_fact_kinds_and_reference_links(source_facts_from_text, tooling_root):
    text = """Title
=====

## Details

First paragraph with [a reference][target].

1. First item
2. Second item with <https://example.test/a>.

```python
print('ordinary code')
```

| Name | Content |
| --- | --- |
| Row | A [link](item.md) |

[target]: docs.md "Documentation"
"""
    payload = source_facts_from_text(text)
    assert validate_source_facts(tooling_root, payload) == []
    facts = payload["documents"][0]["facts"]
    assert {fact["kind"] for fact in facts} == {
        "heading",
        "paragraph",
        "code",
        "list",
        "table",
        "link",
    }
    assert [fact["target"] for fact in facts if fact["kind"] == "link"] == [
        "docs.md",
        "https://example.test/a",
        "item.md",
    ]
    source = SourceText(text)
    assert [source.slice(fact["span"]) for fact in facts if fact["kind"] == "link"] == [
        "[a reference][target]",
        "<https://example.test/a>",
        "[link](item.md)",
    ]
    assert all("parser_node" not in fact for fact in facts)


@pytest.mark.parametrize("marker,ordered", [("-", False), ("1.", True)])
def test_empty_list_items_have_no_marker_in_their_text(
    source_facts_from_text, tooling_root, marker, ordered
):
    # Exercise an empty item before content and another at EOF without a newline.
    text = f"# Title\n\n{marker}\n{marker} -literal *content*\n{marker}"
    payload = source_facts_from_text(text)
    assert validate_source_facts(tooling_root, payload) == []
    listing = next(
        fact for fact in payload["documents"][0]["facts"] if fact["kind"] == "list"
    )
    assert listing["ordered"] is ordered
    assert [item["text"] for item in listing["items"]] == ["", "-literal *content*", ""]
    source = SourceText(text)
    assert source.slice(listing["items"][0]["span"]) == marker + "\n"
    assert source.slice(listing["items"][-1]["span"]) == marker


def test_table_cells_preserve_escaped_pipes_and_all_authored_rows(
    source_facts_from_text, tooling_root
):
    payload = source_facts_from_text(
        '# Title\n\n| a | b |\n|---|---|\n| `"a\\|b"` | [one](x) | [extra](y) |\n| short |\n'
    )
    assert validate_source_facts(tooling_root, payload) == []
    facts = payload["documents"][0]["facts"]
    table = next(fact for fact in facts if fact["kind"] == "table")
    assert [len(row["cells"]) for row in table["rows"]] == [3, 1]
    assert table["rows"][0]["cells"][0]["text"] == '`"a|b"`'
    assert [fact["target"] for fact in facts if fact["kind"] == "link"] == ["x", "y"]


@pytest.mark.parametrize("prefix,indent", [("- ", "  "), ("1. ", "   "), ("> - ", ">   ")])
def test_tables_starting_list_items_keep_cells_within_the_table(
    source_facts_from_text, tooling_root, prefix, indent
):
    text = f"# Title\n\n{prefix}| Note | Value |\n{indent}| --- | --- |\n{indent}| a | [b](target) |\n"
    payload = source_facts_from_text(text)
    assert validate_source_facts(tooling_root, payload) == []
    facts = payload["documents"][0]["facts"]
    table = next(f for f in facts if f["kind"] == "table")
    assert [cell["text"] for cell in table["columns"]] == ["Note", "Value"]
    link = next(f for f in facts if f["kind"] == "link")
    assert SourceText(text).slice(link["span"]) == "[b](target)"


@pytest.mark.parametrize(
    "text",
    [
        "# Title\n\n- First\n  - nested [link](item)\n\n> Quoted [link](other)\n",
        "# Title\n\n- 1 [one](target)\n\n  ```corpus\n  form: relationships\n  ```\n",
        "# Title\n\n\tcode\n\t\tmore\n",
        "# Title\n\nA\u2028B\u0085C [link](item)\n",
        "# Title\n\n```text\nNo final newline",
        "# Title\n\n- Executing\n\t the [work](target)\n",
        "# Title\n\n1. a\n\t b [link](target)\n",
        "# Title\n\n- a\n\n  ```text\n\t x\n\t \n  ```\n",
        "# Title\n\n>\t\t r\n",
    ],
)
def test_nested_blocks_tabs_and_unusual_code_points_keep_valid_spans(
    source_facts_from_text, tooling_root, text
):
    payload = source_facts_from_text(text)
    assert validate_source_facts(tooling_root, payload) == []
    for fact in payload["documents"][0]["facts"]:
        if fact["kind"] == "link":
            assert SourceText(text).slice(fact["span"]).startswith("[")


def test_unusable_document_keeps_other_documents_and_marks_partial():
    files = (
        CapturedFile(FileSelection("repo:example", "bad.md"), b"\xff"),
        CapturedFile(
            FileSelection("repo:example", "deep.md"), ("> " * 110 + "deep").encode()
        ),
        CapturedFile(FileSelection("repo:example", "deep-list.md"), nested_blocks("list", 50).encode()),
        CapturedFile(FileSelection("repo:example", "good.md"), b"# Good\n"),
    )
    loaded = LoadedSources((("repo:example", "a" * 40),), files, (), (), ())
    payload, errors = parse_sources(loaded)
    assert not payload["complete"]
    assert [document["source"]["path"] for document in payload["documents"]] == [
        "good.md"
    ]
    assert len(errors) == 3
    assert {error["code"] for error in errors} == {"corpus.markdown-unusable"}


@pytest.mark.parametrize(
    "fault", ["uncaptured", "duplicate", "span", "ancestry", "nested-span"]
)
def test_source_boundary_rejects_unusable_provenance_and_coordinates(
    source_facts_from_text, tooling_root, fault
):
    payload = source_facts_from_text("# Title\n\n- item\n")
    document = payload["documents"][0]
    if fault == "uncaptured":
        payload["inputs"]["files"] = []
    elif fault == "duplicate":
        document["facts"].append(deepcopy(document["facts"][0]))
    elif fault == "span":
        document["facts"][0]["span"]["end"]["line"] = 100
    elif fault == "ancestry":
        document["facts"][0]["heading_path"] = ["f1"]
    else:
        listing = next(fact for fact in document["facts"] if fact["kind"] == "list")
        listing["items"][0]["span"]["start"] = {"line": 1, "column": 1}
    assert {
        error["code"] for error in validate_source_facts(tooling_root, payload)
    } == {"corpus.source-facts-invalid"}


def test_real_source_facts_feed_the_existing_registry_consumer(
    source_facts_from_text, tooling_root
):
    text = '# Model\n\n## Value Definitions\n\n### example:states\n\n| Value | Meaning |\n|---|---|\n| `"ready"` | Ready to work. |\n| `"done"` | Complete. |\n'
    payload = source_facts_from_text(text)
    records, errors = project_value_sets(tooling_root, payload["documents"][0], "area:example")
    assert errors == []
    assert records[0]["values"] == ["ready", "done"]
    assert records[0]["location"]["span"]["start"]["line"] == 5


@pytest.mark.parametrize("fault", ["area", "registry", "row-cell"])
def test_source_boundary_rejects_ambiguous_selections_and_row_locations(
    source_facts_from_text, tooling_root, fault
):
    payload = source_facts_from_text("# Title\n\n| id |\n|---|\n| one |\n| two |\n")
    binding = payload["inputs"]["files"][0]
    if fault == "area":
        payload["inputs"]["areas"] = [
            {"id": "area:example", "version": version, "layout_version": "0.1.0",
             "manifest": binding, "members": []}
            for version in ("0.1.0", "0.2.0")
        ]
    elif fault == "registry":
        payload["inputs"]["registries"] = [binding, binding]
    else:
        table = next(
            fact for fact in payload["documents"][0]["facts"] if fact["kind"] == "table"
        )
        table["rows"][0]["cells"][0]["span"] = deepcopy(
            table["rows"][1]["cells"][0]["span"]
        )
    assert {item["code"] for item in validate_source_facts(tooling_root, payload)} == {
        "corpus.source-facts-invalid"
    }


def test_link_destinations_are_captured_without_rendering_or_url_access(
    source_facts_from_text, tooling_root
):
    payload = source_facts_from_text(
        "# Title\n\n[local]() [scheme](javascript:alert(1))\n"
    )
    assert validate_source_facts(tooling_root, payload) == []
    assert [
        fact["target"]
        for fact in payload["documents"][0]["facts"]
        if fact["kind"] == "link"
    ] == ["", "javascript:alert(1)"]


def test_reused_parser_keeps_reference_definitions_within_their_document(
    source_facts_from_text,
):
    first = source_facts_from_text(
        "# First\n\n[link][shared]\n\n[shared]: https://example.invalid\n"
    )
    second = source_facts_from_text("# Second\n\n[link][shared]\n")
    assert any(f["kind"] == "link" for f in first["documents"][0]["facts"])
    assert not any(f["kind"] == "link" for f in second["documents"][0]["facts"])


@pytest.mark.parametrize('count', [100, 200])
def test_link_extraction_never_copies_the_token_suffix(count):
    from continuous_assurance.source_markdown.normalization import _links
    from continuous_assurance.source_markdown.parser import markdown_parser
    from continuous_assurance.source_markdown.positions import SourceText

    class CountedTokens(list):
        reads = 0

        def __getitem__(self, index):
            assert not isinstance(index, slice), 'Link extraction copied the remaining tokens'
            self.reads += 1
            return super().__getitem__(index)

    text = '[label](target) ' * count
    source = SourceText(text)
    tokens = CountedTokens(markdown_parser().parseInline(text)[0].children)
    links = list(_links(tokens, list(range(len(text) + 1)), source))
    assert len(links) == count
    assert all(link['label'] == 'label' and link['target'] == 'target' for link in links)
    assert tokens.reads <= len(tokens)


@pytest.mark.parametrize('count', [1000, 2000])
def test_unterminated_comments_stop_after_one_unsuccessful_closer_search(count):
    from continuous_assurance.source_markdown.comments import _comment_ranges

    class CountedText(str):
        searches = 0

        def find(self, *args):
            self.searches += 1
            return super().find(*args)

    text = CountedText('<!--' * count)
    assert list(_comment_ranges(text, 0, len(text))) == []
    assert text.searches == 2
    text = '<!-- first <!-- nested --> x <!-- second -->'
    assert [text[start + 4:end - 3] for start, end in _comment_ranges(text, 0, len(text))] == [
        ' first <!-- nested ', ' second ']
