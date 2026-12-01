"""Present captured CommonMark without interpreting corpus declarations.

The renderer uses markdown-it's CommonMark and table grammar, as does source
capture. Only headings matched by source line and level receive captured anchors;
raw HTML headings do not participate in the corpus outline.
"""

from functools import lru_cache
from html import escape

from continuous_assurance.semantic_areas.names import VARIABLE_TITLE
from continuous_assurance.source_markdown.parser import create_markdown_parser
from ...labels import structural_label

from .rendering import _AllowlistSanitizer, _PlainTextExtractor, github_heading_slug, sanitize_html


class ArticleRenderError(ValueError):
    """The caller must show retained source instead of a partial article."""


@lru_cache(maxsize=1)
def _heading_parser():
    return create_markdown_parser()


def _heading_text(value):
    extractor = _PlainTextExtractor()
    extractor.feed(_heading_parser().renderInline(value))
    extractor.close()
    return extractor.text


def plain_heading(value):
    return " ".join(_heading_text(value).split())


def heading_anchors(facts):
    """Interpret authored fragments using plain labels and GitHub suffixes."""
    anchors, suffixes = {}, {}
    for fact in facts:
        if fact["kind"] != "heading":
            continue
        base = github_heading_slug(_heading_text(fact["text"]))
        suffix = suffixes.get(base, -1) + 1
        slug = base if suffix == 0 else f"{base}-{suffix}"
        while slug in anchors:
            suffix += 1
            slug = f"{base}-{suffix}"
        suffixes[base] = suffix
        anchors[slug] = fact["span"]["start"]["line"]
    return anchors


def article_labels(aspects, headings, aspect_fields):
    """Locate structural headings and closed classification fields in the article."""
    labels = {}
    choices = {}

    def add(text, location):
        display = structural_label(text)
        if display != text:
            labels[location["span"]["start"]["line"]] = display

    def sections(content, fields):
        declared = {field["name"]: field for field in fields}
        for name, value in content.items():
            definition = declared.get(name)
            if definition is not None:
                add(value["_heading"], value["_location"])
                if definition.get("values") and definition["type"] in {"string", "strings"}:
                    choices[value["_location"]["span"]["start"]["line"]] = definition["values"]
            else:
                definition = declared.get(VARIABLE_TITLE)
            if definition is not None:
                sections(value.get("_sections", {}), definition["fields"])

    for aspect in aspects:
        heading = aspect["heading"]
        add(heading["text"], heading["location"])
        sections(aspect["content"], aspect_fields.get(aspect["aspect_kind"], ()))
    if aspects:
        for fact in headings:
            if (fact["level"], fact["text"]) in {(2, "relationships"), (3, "evidence")}:
                add(fact["text"], fact)
    return labels, choices


def _image_alt_text(tokens):
    """Keep image text that the library's plain text renderer omits."""
    parts = []
    for token in tokens:
        if token.type in {"text", "text_special", "code_inline"}:
            parts.append(token.content)
        elif token.type in {"softbreak", "hardbreak"}:
            parts.append(" ")
        elif token.type == "image":
            parts.append(_image_alt_text(token.children or []))
    return "".join(parts)


def render_article(text, headings, href_resolver, *, labels=None, choices=None, link_metadata=None,
                   image_resolver=None):
    """Return safe HTML, anchored source lines, and any heading mismatch."""
    # Rule closures and tokens belong to this article, never to the cached
    # capture or heading parser used by concurrent requests.
    parser = create_markdown_parser()
    expected = {f["span"]["start"]["line"]: f for f in headings}
    matched, unanchored = set(), set()
    authored_html = _AllowlistSanitizer(href_resolver=None, document_headings=True, heading_ids=False)
    images, image_destinations = {}, set()
    open_links = []

    render_text = parser.renderer.rules["text"]
    render_token = parser.renderer.renderToken

    def classification_text(tokens, index, options, env):
        value = tokens[index].content
        if value in env.get("field_choices", ()):
            tokens[index].content = value[:1].upper() + value[1:]
        return render_text(tokens, index, options, env)

    def heading(tokens, index, options, env):
        token = tokens[index]
        line = token.map[0] + 1
        fact = expected.get(line)
        env["field_choices"] = ()
        if fact is not None and token.tag == f"h{fact['level']}":
            token.attrSet("id", f"line-{line}")
            matched.add(line)
            if labels and line in labels:
                inline = tokens[index + 1]
                inline.content = labels[line]
                inline.children = parser.parseInline(labels[line])[0].children
        else:
            unanchored.add(line)
        return parser.renderer.renderToken(tokens, index, options, env)

    def after_heading(tokens, index, options, env):
        # The preceding inline title has rendered; only the field body uses its choices.
        opening = tokens[index - 2]
        if choices and opening.type == "heading_open" and opening.map[0] + 1 in matched:
            env["field_choices"] = choices.get(opening.map[0] + 1, ())
        return parser.renderer.renderToken(tokens, index, options, env)

    def raw_html(tokens, index, options, env):
        # One parser spans raw tokens so a blocked inline element also hides
        # intervening Markdown. Authored IDs and corpus metadata stay excluded.
        authored_html.feed(tokens[index].content)
        return authored_html.take_html()

    def image(tokens, index, options, env):
        token = tokens[index]
        target = token.attrGet("src") or ""
        alt = _image_alt_text(token.children or []) or "Image"
        if open_links or authored_html.in_link:
            return escape(alt)
        if target not in images:
            images[target] = (image_resolver or href_resolver)(target)
        href = images[target]
        if not href:
            return escape(alt)
        image_destinations.add(href)
        # Use the resolved destination so an image cannot borrow corpus-link
        # metadata from another Markdown link with the same authored target.
        return f'<a href="{escape(href, quote=True)}">{escape(alt)}</a>'

    def link_open(tokens, index, options, env):
        visible = not authored_html.suppressed
        open_links.append(visible)
        return render_token(tokens, index, options, env) if visible else ""

    def link_close(tokens, index, options, env):
        visible = open_links.pop()
        return render_token(tokens, index, options, env) if visible else ""

    def visible(rule):
        def render(tokens, index, options, env):
            return "" if authored_html.suppressed else rule(tokens, index, options, env)
        return render

    parser.renderer.rules.update(heading_open=heading, heading_close=after_heading, text=classification_text,
                                 image=image)
    parser.renderer.rules = {name: visible(rule) for name, rule in parser.renderer.rules.items()}
    parser.renderer.renderToken = visible(parser.renderer.renderToken)
    # Track both ends even when blocked HTML spans a Markdown link boundary,
    # and always close an emitted anchor without exposing the hidden body.
    parser.renderer.rules.update(html_block=raw_html, html_inline=raw_html,
                                 link_open=link_open, link_close=link_close)
    rendered = parser.render(text)
    authored_html.close()
    if authored_html.suppressed:
        raise ArticleRenderError("An HTML element is not closed; showing the captured source without article formatting or heading navigation.")
    rendered += authored_html.take_html()
    html = sanitize_html(rendered, document_headings=True,
                         href_resolver=lambda target: target if target in image_destinations else href_resolver(target),
                         link_metadata=link_metadata)
    return html, matched, bool(unanchored or matched != set(expected))
