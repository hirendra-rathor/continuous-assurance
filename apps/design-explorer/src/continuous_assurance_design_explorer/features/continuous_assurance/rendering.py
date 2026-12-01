"""Shared Markdown presentation and HTML allowlist for Design Explorer readers.

These helpers format display content; they do not interpret corpus semantics.
"""

from __future__ import annotations

from collections.abc import Callable
from html import escape
from html.parser import HTMLParser
import re
from unicodedata import category
from urllib.parse import urlsplit


def github_heading_slug(value: str) -> str:
    """Derive the configured GitHub-style fragment for current corpus labels."""

    # The caller supplies displayed text, so character references are already
    # decoded. Keep combining marks and alphabetic enclosed symbols, as well
    # as letters, decimal/letter numbers and connector punctuation. Other
    # numbers (such as superscripts) and non-alphabetic symbols are omitted.
    def retained(character):
        kind = category(character)
        code = ord(character)
        return (character in " -" or kind[0] in "LM" or kind in {"Nd", "Nl", "Pc"}
                or 0x24B6 <= code <= 0x24E9 or 0x1F130 <= code <= 0x1F149
                or 0x1F150 <= code <= 0x1F169 or 0x1F170 <= code <= 0x1F189)

    return "".join(c for c in value.lower() if retained(c)).replace(" ", "-")


HrefResolver = Callable[[str], str | None]


def sanitize_html(rendered: str, *, href_resolver: HrefResolver | None = None,
                  document_headings: bool = False, heading_ids: bool = True,
                  link_metadata: dict[str, str] | None = None) -> str:
    """Apply the shared allowlist to HTML produced by a presentation parser."""
    sanitizer = _AllowlistSanitizer(
        href_resolver=href_resolver,
        document_headings=document_headings,
        heading_ids=heading_ids,
        link_metadata=link_metadata,
    )
    sanitizer.feed(rendered)
    sanitizer.close()
    return sanitizer.html


def render_sanitized_text(source: str) -> str:
    return f"<pre><code>{escape(source, quote=False)}</code></pre>"


class _SuppressingHTMLParser(HTMLParser):
    """Keep blocked element bodies suppressed across successive input tokens."""

    _SUPPRESSED_TAGS = frozenset(
        {"iframe", "math", "object", "script", "style", "svg", "template"}
    )

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._suppressed: list[str] = []

    @property
    def suppressed(self) -> bool:
        return bool(self._suppressed)

    def _suppress_start(self, tag: str) -> bool:
        if tag in self._SUPPRESSED_TAGS:
            self._suppressed.append(tag)
        return self.suppressed

    def _suppress_end(self, tag: str) -> bool:
        if not self.suppressed:
            return False
        if tag == self._suppressed[-1]:
            self._suppressed.pop()
        return True

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)


class _AllowlistSanitizer(_SuppressingHTMLParser):
    _BASE_ALLOWED_TAGS = frozenset(
        {
            "a",
            "blockquote",
            "br",
            "code",
            "dd",
            "dl",
            "dt",
            "em",
            "h3",
            "h4",
            "h5",
            "h6",
            "hr",
            "li",
            "ol",
            "p",
            "pre",
            "strong",
            "table",
            "tbody",
            "td",
            "th",
            "thead",
            "tr",
            "ul",
        }
    )
    _VOID_TAGS = frozenset({"br", "hr"})
    _SAFE_SCHEMES = frozenset({"", "http", "https", "mailto"})
    _SAFE_ID = re.compile(r"[\w-]+", flags=re.UNICODE)

    def __init__(
        self,
        *,
        href_resolver: HrefResolver | None,
        document_headings: bool,
        heading_ids: bool = True,
        link_metadata: dict[str, str] | None = None,
    ) -> None:
        super().__init__()
        self._parts: list[str] = []
        self._link_depth = 0
        self._href_resolver = href_resolver
        self._heading_ids = heading_ids
        self._link_metadata = link_metadata or {}
        self._allowed_tags = (
            self._BASE_ALLOWED_TAGS | {"h1", "h2"}
            if document_headings
            else self._BASE_ALLOWED_TAGS
        )

    @property
    def html(self) -> str:
        return "".join(self._parts)

    @property
    def in_link(self) -> bool:
        return self._link_depth > 0

    def take_html(self) -> str:
        """Drain one rendered fragment while retaining suppression state."""
        html = self.html
        self._parts.clear()
        return html

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if self._suppress_start(tag):
            return
        if tag not in self._allowed_tags:
            return
        safe_attrs: list[tuple[str, str]] = []
        # Only the caller's captured metadata can annotate a link. Authored
        # data attributes are never admitted by the HTML allowlist.
        if tag == "a":
            self._link_depth += 1
            target = next((value for name, value in attrs if name.lower() == "href"), None)
            if target in self._link_metadata:
                safe_attrs.append(("data-source-reference", self._link_metadata[target]))
        for name, value in attrs:
            if value is None:
                continue
            name = name.lower()
            if tag == "a" and name in {"href", "title"}:
                if name == "href":
                    if self._href_resolver is not None:
                        value = self._href_resolver(value) or ""
                    if not value or not self._safe_href(value):
                        continue
                safe_attrs.append((name, value))
            elif (
                tag in {"h1", "h2", "h3", "h4", "h5", "h6"}
                and self._heading_ids
                and name == "id"
                and self._SAFE_ID.fullmatch(value)
            ):
                safe_attrs.append((name, value))
            elif tag == "code" and name == "class" and re.fullmatch(
                r"language-[A-Za-z0-9_+.-]+", value
            ):
                safe_attrs.append((name, value))
        rendered_attrs = "".join(
            f' {name}="{escape(value, quote=True)}"'
            for name, value in safe_attrs
        )
        self._parts.append(f"<{tag}{rendered_attrs}>")

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if self._suppress_end(tag):
            return
        if tag == "a":
            self._link_depth = max(0, self._link_depth - 1)
        if tag in self._allowed_tags and tag not in self._VOID_TAGS:
            self._parts.append(f"</{tag}>")

    def handle_data(self, data: str) -> None:
        if not self.suppressed:
            self._parts.append(escape(data, quote=False))

    @classmethod
    def _safe_href(cls, value: str) -> bool:
        if any(
            ord(character) < 32 or ord(character) == 127
            for character in value
        ):
            return False
        try:
            parsed = urlsplit(value.strip())
        except ValueError:
            return False
        return parsed.scheme.lower() in cls._SAFE_SCHEMES


class _PlainTextExtractor(_SuppressingHTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._parts: list[str] = []

    @property
    def text(self) -> str:
        return "".join(self._parts)

    def handle_starttag(
        self,
        tag: str,
        attrs: list[tuple[str, str | None]],
    ) -> None:
        tag = tag.lower()
        if self._suppress_start(tag):
            return
        if tag == "img":
            alt = next(
                (
                    value
                    for name, value in attrs
                    if name.lower() == "alt" and value is not None
                ),
                None,
            )
            if alt:
                self._parts.append(alt)
        elif tag == "br":
            self._parts.append(" ")

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if self._suppress_end(tag):
            return
        if tag in {"p", "div", "li", "blockquote"}:
            self._parts.append(" ")

    def handle_data(self, data: str) -> None:
        if not self.suppressed:
            self._parts.append(data)
