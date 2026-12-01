"""Check Design Explorer reading bounds and presentation fallbacks with query substitutes.

These units control byte-page splits and incomplete syntax without running
policies, and compare presentation, parser capacity, and evidence annotation
safety with real Markdown normalization. Capture availability and HTTP contracts
belong to corpus-reader integration tests.
"""

from base64 import b64encode
from concurrent.futures import ThreadPoolExecutor
from html import escape
from html.parser import HTMLParser
import json
from types import SimpleNamespace
from urllib.parse import quote

import pytest

from continuous_assurance.source_models import CapturedFile, FileSelection
from continuous_assurance.source_markdown import parse_document
from continuous_assurance.source_markdown.parser import ParseLimit
from continuous_assurance.graph_access import GraphAccessError, GraphSelection
from continuous_assurance_design_explorer.features.continuous_assurance.reading_queries import ReadingQueries
from continuous_assurance_design_explorer.features.continuous_assurance.reading_content import ReadingContent, ContentHandle
from continuous_assurance_design_explorer.features.continuous_assurance.reading_markdown import heading_anchors, plain_heading, render_article
from continuous_assurance_design_explorer.features.continuous_assurance.reading_queries import label
from continuous_assurance_design_explorer.features.continuous_assurance import reading_content


def test_text_joins_byte_pages_before_utf8_decoding():
    requests = []
    chunks = [b"Caf\xc3", b"\xa9"]
    def query(request):
        requests.append(request)
        index = len(requests) - 1
        return SimpleNamespace(records=[{"total_bytes": 5, "bytes": b64encode(chunks[index])}],
            next_cursor="continuation" if index == 0 else None)
    queries = ReadingQueries(SimpleNamespace(snapshot_id="capture", query=query))
    source, selection = FileSelection("repo:corpus", "notes.txt"), GraphSelection(perspective="system:area")
    assert queries.text(source, selection) == "Café"
    assert requests[1].cursor == "continuation"
    assert all(r.source == source and r.selection == selection for r in requests)


@pytest.mark.parametrize("total,data,detail", [(4 * 1024 * 1024 + 1, b"a", "4 MiB"), (1, b"\xff", "UTF-8")])
def test_text_rejects_oversize_and_non_utf8_content(total, data, detail):
    queries = ReadingQueries(SimpleNamespace(snapshot_id="capture", query=lambda _: SimpleNamespace(
        records=[{"total_bytes": total, "bytes": b64encode(data)}], next_cursor=None)))
    with pytest.raises(GraphAccessError, match=detail) as error:
        queries.text(FileSelection("repo:corpus", "notes.txt"), GraphSelection())
    assert error.value.code == "content-unavailable"


def test_incomplete_or_mismatched_syntax_does_not_manufacture_an_outline():
    source = FileSelection("repo:corpus", "notes.md")
    queries = SimpleNamespace(collect=lambda *a, **kw: ([], SimpleNamespace(complete=False)))
    content = ReadingContent(queries)
    with pytest.raises(GraphAccessError, match="bounded query") as error:
        content.metadata(source, "system:area")
    assert error.value.code == "content-unavailable"
    queries.text = lambda *a: "# Heading\n\nSafe content.\n"
    article = content.article(source, "system:area")
    assert article["html"].startswith("<pre><code># Heading")
    assert article["diagnostics"][0]["code"] == "reader.render-unavailable"
    queries.collect = lambda *a, **kw: ([], SimpleNamespace(complete=True))
    article = content.article(source, "system:area")
    assert article["outline"] == []
    assert article["html"].startswith("<h1>Heading</h1>")
    assert article["diagnostics"][0]["code"] == "reader.render-unavailable"
    with pytest.raises(GraphAccessError, match="Mermaid block is unavailable"):
        content.diagram(ContentHandle("system:area", source, "absent-fence"))


def test_reader_shows_original_source_for_an_oversized_multiline_paragraph():
    from continuous_assurance.source_markdown.parser import MAX_INLINE_BYTES

    text = ("a" * (MAX_INLINE_BYTES // 2) + "\n") * 2
    queries = SimpleNamespace(text=lambda *args: text,
                              collect=lambda *args, **kwargs: ([], SimpleNamespace(complete=True)))
    article = ReadingContent(queries).article(FileSelection("repo:corpus", "large.md"), "system:area")
    assert article["html"] == f"<pre><code>{text}</code></pre>"
    assert article["diagnostics"][0]["code"] == "reader.render-unavailable"
    assert "32 KiB" in article["diagnostics"][0]["message"]


def captured_article(text):
    source = FileSelection("repo:corpus", "notes.md")
    facts = parse_document(CapturedFile(source, text.encode()))["facts"]
    queries = SimpleNamespace(text=lambda *a: text, collect=lambda *a, **kw: (
        [{"fact": f} for f in facts if f["kind"] in {"heading", "link", "code"}], SimpleNamespace(complete=True)))
    content = ReadingContent(queries)
    content.link = lambda target, *a: "https://example.invalid/resolved"
    return content.article(source, "system:area"), facts


@pytest.mark.parametrize("text,missing,expected", [
    ("## A\n### a1\n## B\n### b1\n## C\n", "B", ["A", "a1", "C"]),
    ("## B\n### b1\n### b2\n", "B", []),
    ("## A\n### a1\n#### detail\n### a2\n## B\n", "a1", ["A", "a2", "B"]),
    ("# Part I\n## Intro\n# Part II\n## Appendix\n", "Part I", ["Part II", "Appendix"]),
])
def test_unanchored_parent_excludes_its_descendants_without_hiding_article(monkeypatch, text, missing, expected):
    render = reading_content.render_article

    def missing_anchor(text, headings, resolver, **options):
        html, matched, _ = render(text, headings, resolver, **options)
        line = next(f["span"]["start"]["line"] for f in headings if f["text"] == missing)
        return html.replace(f' id="line-{line}"', ""), matched - {line}, True

    monkeypatch.setattr(reading_content, "render_article", missing_anchor)
    article, facts = captured_article(text)
    assert [h["label"] for h in article["outline"]] == expected
    assert article["diagnostics"][0]["code"] == "reader.render-unavailable"
    for fact in facts:
        if fact["kind"] == "heading":
            assert f'>{fact["text"]}</h{fact["level"]}>' in article["html"]


@pytest.mark.parametrize("extra", ["#123 tracked upstream", "#include <stdio.h>", '<h2 id="line-1">HTML heading</h2>'])
def test_commonmark_rendering_preserves_article_with_non_markdown_headings(extra):
    article, _ = captured_article(f"# Title\n\n{extra}\n\n## Details\n\n[Safe](https://example.invalid)\n")
    assert article["diagnostics"] == []
    assert '<h1 id="line-1">Title</h1>' in article["html"]
    assert '<h2 id="line-5">Details</h2>' in article["html"]
    assert article["html"].count('id="line-1"') == 1
    assert '<a href="https://example.invalid/resolved">Safe</a>' in article["html"]
    assert [h["label"] for h in article["outline"]] == ["Title", "Details"]


def test_unicode_and_space_destinations_match_the_captured_link_keys():
    article, _ = captured_article("# Title\n\n[Unicode](./über.md)\n\n[Space](<./doc name.md>)")
    assert article["html"].count('href="https://example.invalid/resolved"') == 2
    assert [link["target"] for link in article["links"]] == ["./%C3%BCber.md", "./doc%20name.md"]
    assert article["diagnostics"] == []


def test_evidence_annotations_escape_metadata_and_discard_authored_attributes():
    text = ('[Implementation](corpus:demo:evidence/code)\n\n'
            '<a href="https://example.invalid" data-source-reference=\'{"path":"forged.py"}\'>Forged</a>\n\n'
            '<a href="corpus:demo:evidence/code">Borrowed identity</a>\n\n'
            '[Ordinary](https://example.invalid)')
    metadata = {"source": "local-files", "repository": "repo:source", "path": 'src/<worker>&".py',
                "lines": {"start": 12, "end": 28}}
    html, _, _ = render_article(text, [], lambda target: "https://example.invalid", link_metadata={
        "corpus:demo:evidence/code": json.dumps(metadata),
    })
    links = []

    class Links(HTMLParser):
        def handle_starttag(self, tag, attrs):
            if tag == "a":
                links.append(dict(attrs))

    Links().feed(html)
    assert json.loads(links[0]["data-source-reference"]) == metadata
    assert all("data-source-reference" not in link for link in links[1:])
    assert links[2] == {}, "Raw HTML cannot borrow a captured Markdown link's metadata or destination"
    assert all(links[index]["href"] == "https://example.invalid" for index in (0, 1, 3))
    assert "forged.py" not in html and "<worker>" not in html


@pytest.mark.parametrize("unavailable", [False, True])
def test_identity_annotation_requires_lookup_but_not_document_navigation(unavailable):
    source = FileSelection("repo:corpus", "notes.md")
    text = "[Implementation](corpus:demo:evidence/code)"
    facts = parse_document(CapturedFile(source, text.encode()))["facts"]
    lookups = []
    locator = {"source": "local-files", "repository": "repo:source", "path": "src/worker.py"}

    def lookup(identity):
        lookups.append(identity)
        if unavailable:
            raise GraphAccessError("identity-not-found", "Reference unavailable")
        return {"id": identity, "node_kind": "source-reference",
                "content": {**locator, "id": identity, "title": "Implementation"},
                "location": {"repository": "repo:corpus", "path": "context.yaml"}}

    queries = SimpleNamespace(access=SimpleNamespace(snapshot_id="capture"), node=lookup,
        text=lambda *a: text, collect=lambda *a, **kw: (
            [{"fact": fact, "target_identity": "demo:evidence/code"} for fact in facts if fact["kind"] == "link"],
            SimpleNamespace(complete=True)))
    content = ReadingContent(queries)
    article = content.article(source, "system:area")
    assert lookups == ["demo:evidence/code"]
    if unavailable:
        assert "data-source-reference" not in article["html"]
        assert article["links"] == []
        assert article["diagnostics"][0]["code"] == "reader.link-unavailable"
    else:
        annotations = []

        class Links(HTMLParser):
            def handle_starttag(self, tag, attrs):
                if tag == "a":
                    annotations.append(json.loads(dict(attrs)["data-source-reference"]))

        Links().feed(article["html"])
        assert annotations == [locator]
        assert "href=" not in article["html"]
        assert article["links"] == []
        assert content.handles == {}
        assert article["diagnostics"] == []


def test_formatted_labels_and_duplicate_fragments_use_display_text():
    article, facts = captured_article("# The `retry` policy\n\n## See [docs](x.md) now\n\n"
        "## Overview\n\n## Overview\n\n## Overview-1\n\n## Overview")
    assert label({"heading": {"text": "The `retry` policy"}}) == "The retry policy"
    assert [h["label"] for h in article["outline"]][:2] == ["The retry policy", "See docs now"]
    assert heading_anchors(facts) == {"the-retry-policy": 1, "see-docs-now": 3,
        "overview": 5, "overview-1": 7, "overview-1-1": 9, "overview-2": 11}


@pytest.mark.parametrize("title", [True, {"target": "repo:other"}, ["one", "two"], "", None])
def test_full_node_labels_fall_back_to_identity_for_non_text_titles(title):
    assert label({"id": "repo:example", "content": {"title": title}}) == "repo:example"
    assert label({"id": "repo:example", "content": {"title": "Named repository"}}) == "Named repository"
    assert label({"id": "repo:example", "label": "Summary label"}) == "Summary label"


@pytest.mark.parametrize("heading", ["![](logo.png)", "<script>hidden</script>", " "])
def test_empty_display_headings_use_the_existing_label_title_or_identity(heading):
    node = {"id": "repo:example", "heading": {"text": heading}}
    assert label(node) == "repo:example"
    assert label({**node, "label": heading, "content": {"title": heading}}) == "repo:example"
    assert label({**node, "content": {"title": "Authored title"}}) == "Authored title"
    assert label({**node, "label": "Summary label", "content": {"title": "Authored title"}}) == "Summary label"


def test_heading_capacity_failure_preserves_the_identity_label(monkeypatch):
    def capacity_failure(value):
        raise ParseLimit("Inline Markdown nesting exceeds the parser's capacity.")
    monkeypatch.setattr("continuous_assurance_design_explorer.features.continuous_assurance.reading_queries.plain_heading", capacity_failure)
    assert label({"id": "facet:example", "heading": {"text": "Deep title"}}) == "facet:example"


@pytest.mark.parametrize("source,display", [
    ("participant-role", "Participant role"),
    ("scope-and-conditions", "Scope and conditions"),
    ("configuration", "Configuration"),
    ("HTTP behavior", "HTTP behavior"),
    ("OAuth2", "OAuth2"),
    ("Already sentence case", "Already sentence case"),
    ("`retry-count`", "`retry-count`"),
    ("HTTP-timeout", "HTTP-timeout"),
    ("", ""),
])
def test_structural_labels_use_sentence_case_without_rewriting_authored_spelling(source, display):
    from continuous_assurance_design_explorer.labels import structural_label
    assert structural_label(source) == display
    if source:
        assert label({"node_kind": "aspect", "label": source}) == display
        assert label({"node_kind": "facet", "label": source}) == source


def test_supporting_document_slug_headings_remain_authored():
    article, facts = captured_article("# service-name\n\n## retry-policy\n\n### max-attempts\n")
    assert [h["label"] for h in article["outline"]] == ["service-name", "retry-policy", "max-attempts"]
    assert '<h2 id="line-3">retry-policy</h2>' in article["html"]
    assert heading_anchors(facts)["retry-policy"] == 3


@pytest.mark.parametrize("source,slug", [
    ("Use &amp;nbsp; here", "use-nbsp-here"),
    ("परिचय", "परिचय"),
    ("Cafe\u0301 menu", "cafe\u0301-menu"),
    ("a‿b⁀c⁔d︳e︴f﹍g﹎h﹏i＿j", "a‿b⁀c⁔d︳e︴f﹍g﹎h﹏i＿j"),
    ("x²½Ⅳ", "xⅳ"),
    ("ⓔⓣⓘⓨ🄺🅙🅨🅻 ☀", "ⓔⓣⓘⓨ🄺🅙🅨🅻-"),
    ("می\u200cخواهم", "میخواهم"),
    ("क्\u200dष", "क्ष"),
    ("Step&nbsp;1", "step1"),
    ("A  B", "a--b"),
])
def test_fragments_preserve_displayed_unicode_without_decoding_twice(source, slug):
    _, facts = captured_article(f"# {source}\n\n## {source}\n")
    assert heading_anchors(facts) == {slug: 1, slug + "-1": 3}
    content = ReadingContent(SimpleNamespace(access=SimpleNamespace(snapshot_id="capture"), check_text=lambda *a: None))
    content._facets = lambda: {}
    content.metadata = lambda *a: facts
    assert content.link("#" + quote(slug), FileSelection("repo:corpus", "notes.md"), "system:area").endswith("#line-1")


@pytest.mark.parametrize("local", ["> # Warning", "- # Warning"])
def test_local_headings_keep_anchors_without_changing_document_outline(local):
    article, facts = captured_article(f"# Runbook\n\n## Install\n\n{local}\n\n## Operate\n\n### Monitor\n")
    assert [h["label"] for h in article["outline"]] == ["Runbook", "Install", "Operate", "Monitor"]
    assert '<h1 id="line-5">Warning</h1>' in article["html"]
    assert heading_anchors(facts)["warning"] == 5
    assert article["diagnostics"] == []


@pytest.mark.parametrize("tag", ["script", "style", "svg", "math", "iframe", "object", "template"])
def test_suppression_spans_html_tokens_and_all_markdown_rendering(tag):
    calls = []
    text = f"Before <{tag}>hidden **strong** `code` ![image](x.md) [link](x.md)</{tag}> after."
    html, _, _ = render_article(text, [], lambda target: calls.append(target) or target)
    assert html == "<p>Before  after.</p>\n"
    assert plain_heading(text) == "Before after."
    assert calls == []


def test_mismatched_blocked_end_tags_do_not_release_suppressed_content():
    text = "Before <template>hidden</svg>still hidden</template> after."
    assert render_article(text, [], lambda target: target)[0] == "<p>Before  after.</p>\n"
    assert plain_heading(text) == "Before after."


def test_suppressed_html_spanning_blocks_hides_code_and_images():
    text = "Before <template>\n\n```text\nhidden fence\n```\n\n![hidden image](x.md)\n\n</template> after.\n"
    calls = []
    html, _, _ = render_article(text, [], lambda target: calls.append(target) or target)
    assert "Before" in html and "after." in html
    assert "hidden" not in html and "<code" not in html
    assert calls == []


@pytest.mark.parametrize("tag", ["script", "style", "svg", "math", "iframe", "object", "template"])
def test_unclosed_blocked_html_retains_complete_source_and_reports_render_failure(tag):
    text = f"# Install\n\nLoad the library with a <{tag}> tag.\n\n## Configure\n\nSet the queue size.\n"
    article, _ = captured_article(text)
    assert article["html"] == f"<pre><code>{escape(text, quote=False)}</code></pre>"
    assert article["outline"] == article["links"] == article["diagrams"] == []
    assert article["diagnostics"] == [{"code": "reader.render-unavailable",
        "message": "An HTML element is not closed; showing the captured source without article formatting or heading navigation."}]


def test_unclosed_html_without_headings_still_reports_render_failure():
    text = "Before <template> retained content."
    article, _ = captured_article(text)
    assert escape(text, quote=False) in article["html"]
    assert article["diagnostics"][0]["code"] == "reader.render-unavailable"


def test_a_suppressed_link_start_does_not_break_a_visible_link_end():
    html, _, _ = render_article("Before <template>[hidden</template>visible](target) after.", [], lambda target: target)
    assert "visible" in html and "hidden" not in html and "after." in html
    assert "href=" not in html


def test_a_suppressed_link_end_closes_its_anchor_before_a_later_image():
    calls = []
    html, _, _ = render_article("[Before <template>hidden](outer.md)</template> ![Later](figure.md)",
        [], lambda target: target, image_resolver=lambda target: calls.append(target) or target)
    assert html == '<p><a href="outer.md">Before </a> <a href="figure.md">Later</a></p>\n'
    assert calls == ["figure.md"]


@pytest.mark.parametrize("source", [
    "[![Build &amp; `test` status](https://ci.example/badge.svg)](https://ci.example/runs)",
    '<a href="https://ci.example/runs">![Build &amp; `test` status](https://ci.example/badge.svg)</a>',
])
def test_linked_images_keep_the_enclosing_destination_without_resolving_the_asset(source):
    resolved_images = []
    html, _, _ = render_article(source, [], lambda target: target,
        image_resolver=lambda target: resolved_images.append(target))
    assert html == '<p><a href="https://ci.example/runs">Build &amp; test status</a></p>\n'
    assert resolved_images == []


def test_unlinked_images_accept_safe_external_navigation_and_escaped_alt_text():
    html, _, _ = render_article("![Build & status](https://ci.example/badge.svg)", [], lambda target: target)
    assert html == '<p><a href="https://ci.example/badge.svg">Build &amp; status</a></p>\n'


@pytest.mark.parametrize("source,expected", [
    ("Q&amp;A escalation", "Q&A escalation"),
    (r"Request \& response flow", "Request & response flow"),
    (r"Array \[0\] layout", "Array [0] layout"),
    ("The `retry` loop", "The retry loop"),
    (r"C:\Program Files layout", r"C:\Program Files layout"),
    (r"\*", "*"),
    ("&lt;script&gt;", "<script>"),
    ("Outer ![nested &amp; `code`](inner.png)", "Outer nested & code"),
    ("First\nsecond", "First second"),
    ("First  \nsecond", "First second"),
])
def test_image_alt_text_preserves_inline_text_and_breaks_without_rendering_markup(source, expected):
    calls = []
    html, _, _ = render_article(f"![{source}](flow.mmd)", [], lambda target: target,
        image_resolver=lambda target: calls.append(target) or target)
    assert html == f'<p><a href="flow.mmd">{escape(expected)}</a></p>\n'
    assert calls == ["flow.mmd"]


def test_images_keep_alt_text_and_reuse_only_their_resolved_destination():
    calls = []
    def resolve(target):
        calls.append(target)
        return "/continuous-assurance/diagram/?diagram_id=one" if target == "flow.mmd" else None
    html, _, _ = render_article("![Flow & state](flow.mmd) ![Again](flow.mmd) ![Missing &amp; `code`](absent.png) ![](absent.png)",
        [], lambda target: None, image_resolver=resolve)
    assert html.count('href="/continuous-assurance/diagram/?diagram_id=one"') == 2
    assert "Flow &amp; state</a>" in html and "Again</a>" in html
    assert "Missing &amp; code Image" in html and "<img" not in html
    assert calls == ["flow.mmd", "absent.png"]


@pytest.mark.parametrize("depth", [99, 100])
def test_capture_and_presentation_share_capacity_guards(depth):
    source = "> " * depth + "nested\n"
    captured = CapturedFile(FileSelection("repo:corpus", "nested.md"), source.encode())
    if depth == 100:
        with pytest.raises(ParseLimit):
            parse_document(captured)
        with pytest.raises(ParseLimit):
            render_article(source, [], lambda target: target)
    else:
        assert parse_document(captured)["text"] == source
        assert "nested" in render_article(source, [], lambda target: target)[0]


def test_concurrent_articles_keep_separate_rendering_state_and_capture_spans():
    def render(index):
        text = f"# Title {index}\n\n![Figure](figure.md)\n"
        document = parse_document(CapturedFile(FileSelection("repo:corpus", "notes.md"), text.encode()))
        headings = [f for f in document["facts"] if f["kind"] == "heading"]
        html, matched, mismatch = render_article(text, headings, lambda target: f"https://example.invalid/{index}",
                                                labels={1: f"Label {index}"})
        assert f'>Label {index}</h1>' in html
        assert f'href="https://example.invalid/{index}"' in html
        assert matched == {1} and not mismatch
        assert document["facts"][0]["span"]["start"] == {"line": 1, "column": 1}
        assert plain_heading(f"Title **{index}**") == f"Title {index}"
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(render, range(20)))
