"""Check local evidence bindings and supported pinned source URLs."""

from html.parser import HTMLParser
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit

from continuous_assurance.source_markdown import parse_document
from continuous_assurance.source_markdown.headings import document_headings
from continuous_assurance.source_markdown.normalization import document_tokens
from continuous_assurance.source_models import CapturedFile, FileSelection
from continuous_assurance.contract_validation.schemas import validate_payload
from continuous_assurance.model_workspace.source_revision import canonical_repository_url
from continuous_assurance.repository_files import InputError, bounded_file_read

from ..errors import ToolError
from ..paths import RepositoryNames, open_file, physical_member, read_bytes
from .context import TOOLING


def markdown(path: Path):
    return parse_document(CapturedFile(FileSelection("construction", path.name), read_bytes(path)))


def tokens(document):
    for token in document_tokens(document):
        yield token
        yield from token.children or []


class _Anchors(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()

    def handle_starttag(self, tag, attrs):
        self.ids.update(value for key, value in attrs if key == "id" and value)


def anchors(document):
    result, occurrences = set(), {}
    for heading in document_headings(document):
        slug = re.sub(r"[^\w\- ]", "", heading["text"].lower()).replace(" ", "-")
        index = occurrences.get(slug, 0)
        occurrences[slug] = index + 1
        result.add(slug if not index else f"{slug}-{index}")
    html = _Anchors()
    for token in tokens(document):
        if token.type in ("html_inline", "html_block"):
            html.feed(token.content)
    return result | html.ids


def local_locator(invocation, locator: str, *, documents):
    path, separator, fragment = locator.partition("#")
    if not path or Path(path).is_absolute() or urlsplit(locator).scheme:
        raise ToolError("invalid-record-locator", locator)
    target = physical_member(invocation.corpus, unquote(path))
    if not target.is_file():
        raise ToolError("missing-record-locator", locator)
    if separator:
        if target.suffix != ".md" or not fragment:
            raise ToolError("unsupported-record-fragment", locator)
        if target not in documents:
            documents[target] = markdown(target)
        if unquote(fragment) not in anchors(documents[target]):
            raise ToolError("missing-record-anchor", locator)
    return "resolved"


def _source_lines(target, fragment, locator, *, require_read=False):
    if not fragment and not require_read:
        return "resolved"
    lines = re.fullmatch(r"L([1-9][0-9]*)(?:-L([1-9][0-9]*))?", fragment) if fragment else None
    if fragment and not lines:
        return "unsupported-source-fragment"
    with open_file(target) as stream:
        if not fragment:
            return "resolved"
        # LF-delimited byte lines do not require UTF-8; a bare CR remains on its line.
        try:
            raw = bounded_file_read(stream)
        except InputError as exc:
            if exc.code == "corpus.input-limit-exceeded":
                return exc.code
            raise
    total = raw.count(b"\n") + int(bool(raw) and not raw.endswith(b"\n"))
    first, last = int(lines[1]), int(lines[2] or lines[1])
    if last < first or last > total:
        raise ToolError("source-line-out-of-range", locator)
    return "resolved"


def _require_committed_spelling(invocation, target, path):
    committed = invocation.require_source_file(target)
    if committed is not None and committed != path:
        raise ToolError("source-spelling-mismatch", f"Use the committed Git path {committed!r} instead of {path!r}.")


def _local_source_reference(invocation, reference, repositories, files_by_path):
    errors = validate_payload(TOOLING, "corpus-context", reference, definition="local_source_reference")
    if errors:
        raise ToolError("invalid-source-reference", "; ".join(error["message"] for error in errors))
    identity = reference["repository"]
    if (not invocation.local_source or identity != invocation.values["source"]["repository"]
            or not any(isinstance(r, dict) and r.get("id") == identity for r in repositories)):
        raise ToolError("source-repository-mismatch", reference["id"])
    target = physical_member(invocation.repository, reference["path"])
    if not target.is_relative_to(invocation.source):
        raise ToolError("source-outside-boundary", reference["path"])
    if invocation.excludes_source(target):
        raise ToolError("source-excluded", reference["path"])
    selected = RepositoryNames(invocation.source, files_by_path).match(target.relative_to(invocation.source).as_posix())
    entry = files_by_path.get(selected)
    if not entry or entry.get("selection") != "included" or not target.is_file():
        raise ToolError("source-not-included", reference["path"])
    _require_committed_spelling(invocation, target, reference["path"])
    lines = reference.get("lines")
    fragment = f"L{int(lines['start'])}-L{int(lines['end'])}" if lines is not None else ""
    return _source_lines(target, fragment, reference["path"], require_read=True)


def source_reference(invocation, reference, repositories, files_by_path):
    """Check current-file references without using Git context as byte identity."""
    if "source" in reference:
        return _local_source_reference(invocation, reference, repositories, files_by_path)
    uri = reference.get("uri", "")
    if not isinstance(uri, str) or not uri:
        raise ToolError("invalid-source-reference", "Expected a source URI")
    if invocation.local_source:
        return "unsupported-immutable-source-verification"
    if reference.get("revision") != invocation.values["source"]["revision"]:
        raise ToolError("source-revision-mismatch", reference.get("id", uri))
    parsed = urlsplit(uri)
    base = next((url for r in repositories if isinstance(r, dict)
                 if (url := canonical_repository_url(r.get("url"))) and uri.startswith(url + "/blob/")), None)
    if parsed.scheme != "https" or parsed.netloc != "github.com" or not base or parsed.query:
        return "unsupported-source-locator"
    suffix = uri[len(base) + len("/blob/"):].split("#", 1)[0]
    revision, separator, relative = suffix.partition("/")
    if not separator or revision != reference["revision"]:
        raise ToolError("source-url-revision-mismatch", uri)
    target = physical_member(invocation.repository, unquote(relative))
    try:
        selected = target.relative_to(invocation.source).as_posix()
    except ValueError as exc:
        raise ToolError("source-outside-boundary", uri) from exc
    if invocation.excludes_source(target):
        raise ToolError("source-excluded", uri)
    selected = RepositoryNames(invocation.source, files_by_path).match(selected)
    entry = files_by_path.get(selected)
    if not entry or entry["selection"] != "included" or not target.is_file():
        raise ToolError("source-not-included", uri)
    _require_committed_spelling(invocation, target, unquote(relative))
    return _source_lines(target, parsed.fragment, uri)
