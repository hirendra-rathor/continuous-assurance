"""Qualify Design Explorer readers against real captures, graph queries, and policies.

Temporary source workspaces exercise page contracts, navigation, and rendering.
The application consumes the shared snapshot and Graph Access services.
"""

from concurrent.futures import ThreadPoolExecutor
from binascii import Error as Base64Error
from html.parser import HTMLParser
import json
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlencode, urlsplit

import pytest
import yaml

from continuous_assurance.contract_validation.schemas import validate_payload
from continuous_assurance.corpus_markdown.section_content import without_declarations
from continuous_assurance.corpus_snapshots import build_corpus
from continuous_assurance.source_models import FileSelection
from continuous_assurance.graph_access import GraphAccessError
from continuous_assurance_design_explorer.features.continuous_assurance.reading import CorpusReader
from continuous_assurance_design_explorer.runtime import DesignExplorerRuntime
from tests.integration.corpus_cli.profile_support import profile_inputs
from tests.integration.runtime.reader_support import commit
from test_snapshot_store import KEY, compilation_inputs, validation_inputs, workspace_inputs, repository


@pytest.fixture
def reading_inputs(workspace_inputs):
    inputs = workspace_inputs
    root = inputs.model_root
    implementation = inputs.corpus / "src/queue_service"
    implementation.mkdir(parents=True)
    (implementation / "admission.py").write_text("def admit(pending, capacity):\n    return len(pending) < capacity\n")
    (implementation / "settings.py").write_text("capacity = 16\n")
    commit(inputs.corpus)
    context_path = root / "model/source-references.yaml"
    context = yaml.safe_load(context_path.read_text())
    source_repository = yaml.safe_load((root / "model/source.yaml").read_text())["binding"]["repository"]
    context["source_reference"].extend([
        {"id": "demo:evidence/admission", "title": "Admission implementation", "source": "local-files",
         "repository": source_repository, "path": "src/queue_service/admission.py", "lines": {"start": 1, "end": 2}},
        {"id": "demo:evidence/settings", "title": "Source configuration", "source": "local-files",
         "repository": source_repository, "path": "src/queue_service/settings.py"},
    ])
    context_path.write_text(yaml.safe_dump(context))
    (root / "reading.md").write_text(
        "# Supporting notes\n\n## Zebra first\n\nRésumé evidence.\n\n"
        "[Queue](model/architecture/subsystem/queue.md#responsibility-allocation)\n\n"
        "[Diagram](diagram.mmd)\n\n### Supporting detail\n\nDetail.\n\n"
        "#### Deep supporting detail\n\nStill readable.\n\n## Alpha later\n\n"
        "```mermaid\ngraph LR; A --> B\n```\n\n"
        '<script>window.readerAttack = true</script>\n\n[unsafe](javascript:alert(1))\n\n'
        "[missing](absent.md)\n\n![Request flow](diagram.mmd)\n\n![Deployment overview](deploy.png)\n\n"
        "Before <script>suppressedInlineScript()</script> after <style>suppressedInlineStyle</style> end.\n"
    )
    facet = root / "model/architecture/decision/queue-capacity.md"
    text = facet.read_text()
    text = text.replace("### Evidence\n", "### Evidence\n\n"
        "- [Admission implementation](corpus:demo:evidence/admission)\n"
        "- [Source configuration](corpus:demo:evidence/settings)\n", 1)
    # The model's explanatory field accepts ordinary supporting navigation.
    text = text.replace("### Rationale\n", "### Rationale\n\n[Supporting notes](../../../reading.md#zebra-first).\n\n[Back to rationale](#rationale).\n\n"
        "```mermaid\ngraph LR; Queue --> Capacity\n```\n\n")
    assert "[Supporting notes]" in text
    (facet.parent / "another-capacity.md").write_text(text.replace("# Queue capacity", "# Another capacity").split("## Relationships")[0])
    facet.write_text(text.replace("# Queue capacity choice", "# Queue **capacity** choice"))
    subsystem = root / "model/architecture/subsystem/queue.md"
    text = subsystem.read_text()
    title, body = text.split("## Boundary", 1)
    boundary, allocation = body.split("## Responsibility Allocation", 1)
    subsystem.write_text(title + "## Responsibility Allocation" + allocation.rstrip() + "\n\n## Boundary" + boundary)
    inputs.record_validation()
    return inputs


def test_facet_articles_annotate_recorded_file_evidence(reader_runtime):
    status = system(reader_runtime)
    perspective = get_link(reader_runtime, next(p["href"] for p in status.payload["reading"] if p["id"].endswith(":architecture")))
    facet = get_link(reader_runtime, next(g for g in perspective.payload["groups"] if g["id"] == "architecture:decision")["facets"][0]["href"])
    assert facet.status == 200, facet.payload
    annotations = []

    class Links(HTMLParser):
        def handle_starttag(self, tag, attrs):
            attrs = dict(attrs)
            if tag == "a" and "data-source-reference" in attrs:
                annotations.append(json.loads(attrs["data-source-reference"]))

    Links().feed(facet.payload["article"]["html"])
    assert [(item["path"], item.get("lines")) for item in annotations] == [
        ("src/queue_service/admission.py", {"start": 1, "end": 2}), ("src/queue_service/settings.py", None),
    ]
    assert all(item["source"] == "local-files" for item in annotations)
    assert "Fictional design assumption" in facet.payload["article"]["html"]
    assert "Admission implementation</a>" in facet.payload["article"]["html"]
    assert not any(link["target"] in {"corpus:demo:evidence/admission", "corpus:demo:evidence/settings"}
                   for link in facet.payload["article"]["links"])
    for link in facet.payload["article"]["links"]:
        if link["href"].startswith("/continuous-assurance/"):
            assert get_link(reader_runtime, link["href"]).status == 200, link


def test_empty_facet_display_title_keeps_all_owning_pages_readable(reading_inputs):
    facet = reading_inputs.model_root / "model/architecture/decision/queue-capacity.md"
    text = facet.read_text()
    assert "# Queue **capacity** choice" in text
    facet.write_text(text.replace("# Queue **capacity** choice", "# ![](queue-logo.png)", 1))
    _, report = reading_inputs.record_validation()
    assert report["outcome"] == "pass", report["diagnostics"]
    runtime = DesignExplorerRuntime(reading_inputs.tooling, source_root=reading_inputs.corpus)
    status = system(runtime)
    perspective = get_link(runtime, next(p["href"] for p in status.payload["reading"] if p["id"].endswith(":architecture")))
    assert perspective.status == 200, perspective.payload
    selected = next(f for g in perspective.payload["groups"] for f in g["facets"] if f["id"].endswith("/queue-capacity"))
    assert selected["label"] == selected["id"]
    page = get_link(runtime, selected["href"])
    assert page.status == 200 and page.payload["label"] == selected["id"]
    for route, params in (("facet-connection", {"focus_id": selected["id"]}), ("system-map", {})):
        result = runtime.continuous_assurance_get("/api/design-explorer/continuous-assurance/" + route,
            urlencode({"snapshot_id": status.payload["snapshot_id"], **params}))
        assert result.status == 200, result.payload


def test_supporting_links_require_displayable_captured_text(reading_inputs, tmp_path):
    root = reading_inputs.model_root
    (root / "plan.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    (root / "malformed.txt").write_bytes(b"\xff")
    (root / "oversized.txt").write_bytes(b"a" * (4 * 1024 * 1024 + 1))
    (root / "notes.txt").write_text("Readable supporting text.\n")
    context = yaml.safe_load((root / "model/corpus-context.yaml").read_text())
    target = "corpus:" + context["system"]
    with (root / "reading.md").open("a") as file:
        file.write("\n[Binary](plan.png)\n\n[Malformed](malformed.txt)\n\n[Too large](oversized.txt)\n\n[Text](notes.txt)\n"
                   f"\n[System]({target})\n\n![Text alternative](notes.txt)\n")
    reading_inputs.record_validation()
    runtime = DesignExplorerRuntime(reading_inputs.tooling, source_root=reading_inputs.corpus)
    status = system(runtime)
    reader = runtime.snapshots.reader(status.payload["snapshot_id"])
    article = reader.content.article(FileSelection("repo:corpus", "reading.md"), "queue-system:architecture")
    assert not any(link["target"] in {"plan.png", "malformed.txt", "oversized.txt"} for link in article["links"])
    assert any("plan.png" in d["message"] and "not captured" in d["message"] for d in article["diagnostics"])
    assert any("malformed.txt" in d["message"] and "UTF-8" in d["message"] for d in article["diagnostics"])
    assert any("oversized.txt" in d["message"] and "4 MiB" in d["message"] for d in article["diagnostics"])
    assert any(target in d["message"] and d["code"] == "reader.link-unavailable" for d in article["diagnostics"])
    assert not any(link["target"] == target for link in article["links"])
    text_link = next(link for link in article["links"] if link["target"] == "notes.txt")
    assert get_link(runtime, text_link["href"]).status == 200
    assert "Text alternative</a>" in article["html"]


def test_unused_repository_does_not_mark_perspective_pages_incomplete(reading_inputs, tmp_path):
    context_path = reading_inputs.model_root / "model/source.yaml"
    context = yaml.safe_load(context_path.read_text())
    context["repository"].append({"id": "repo:extra", "name": "extra", "title": "Unused repository", "url": "https://example.invalid/extra"})
    context_path.write_text(yaml.safe_dump(context, sort_keys=False))
    reading_inputs.record_validation()
    runtime = DesignExplorerRuntime(reading_inputs.tooling, source_root=reading_inputs.corpus)
    status = system(runtime)
    assert status.payload["validation"]["outcome"] == "pass"
    for perspective in status.payload["reading"]:
        page = get_link(runtime, perspective["href"])
        assert page.status == 200
        assert page.payload["complete"] is True
        assert page.payload["diagnostics"] == []


def test_failed_recorded_validation_blocks_reading(reading_inputs, tmp_path):
    context_path = reading_inputs.model_root / "model/source-references.yaml"
    context = yaml.safe_load(context_path.read_text())
    context["source_reference"] = []
    context_path.write_text(yaml.safe_dump(context, sort_keys=False))
    reading_inputs.record_validation()
    runtime = DesignExplorerRuntime(reading_inputs.tooling, source_root=reading_inputs.corpus)
    status = system(runtime)
    assert status.status == 503
    assert "lifecycle.not-qualified" in status.payload["error"]["message"]
    assert not runtime.snapshots.has_snapshot()


@pytest.fixture
def reader_runtime(reading_inputs, tmp_path):
    return DesignExplorerRuntime(reading_inputs.tooling, source_root=reading_inputs.corpus)


def system(runtime):
    return runtime.continuous_assurance_get("/api/design-explorer/continuous-assurance/system",
        "")


def get_link(runtime, href):
    parsed = urlsplit(href)
    path = parsed.path.replace("/continuous-assurance/", "/api/design-explorer/continuous-assurance/").rstrip("/")
    return runtime.continuous_assurance_get(path, parsed.query)


def test_corpus_diagram_keeps_source_when_only_a_checkout_tool_is_selected(reader_runtime, monkeypatch):
    status = system(reader_runtime).payload
    reader = reader_runtime.snapshots.reader(status["snapshot_id"])
    link = reader.content.link("diagram.mmd", FileSelection("repo:corpus", "reading.md"), "queue-system:architecture")
    checkout_tool = reader_runtime.source_root / "mmdc.exe"
    checkout_tool.touch()
    checkout_tool.chmod(0o755)
    monkeypatch.setenv("MMDC", str(checkout_tool))
    diagram = get_link(reader_runtime, link).payload["diagram"]
    assert diagram["source"] and diagram["svg"] is None
    assert diagram["diagnostics"][0]["code"] == "reader.diagram-unavailable"
    assert "outside the selected workspace" in diagram["diagnostics"][0]["message"]
    assert get_link(reader_runtime, status["reading"][0]["href"]).status == 200


def test_workflow_layout_serves_facets_supporting_documents_and_diagrams(reading_inputs, tmp_path):
    payload_root = reading_inputs.model_root
    (payload_root / "construction").mkdir(exist_ok=True)
    (payload_root / "construction/handoff.md").write_text("# Construction record\n")
    reading_inputs.record_validation()
    runtime = DesignExplorerRuntime(reading_inputs.tooling, source_root=reading_inputs.corpus)
    status = system(runtime)
    assert status.payload["validation"]["outcome"] == "pass", status.payload["validation"]["diagnostics"]
    perspective = get_link(runtime, next(p["href"] for p in status.payload["reading"] if p["id"].endswith(":architecture")))
    facets = next(g for g in perspective.payload["groups"] if g["id"] == "architecture:decision")["facets"]
    facet = get_link(runtime, facets[1]["href"])
    assert facet.status == 200
    assert facet.payload["source_location"]["path"].startswith("model/")
    supporting = get_link(runtime, next(link["href"] for link in facet.payload["article"]["links"] if "reading.md" in link["target"]))
    assert supporting.status == 200
    assert "Deep supporting detail" in supporting.payload["article"]["html"]
    diagram = get_link(runtime, supporting.payload["article"]["diagrams"][0]["href"])
    assert diagram.status == 200
    assert diagram.payload["diagram"]["source_file"]["path"] == "reading.md"


def test_readers_preserve_facet_kind_multiplicity_and_captured_content(reader_runtime, reading_inputs, monkeypatch):
    status = system(reader_runtime)
    assert status.status == 200, status.payload
    assert status.payload["validation"]["outcome"] == "pass", status.payload["validation"]["diagnostics"]
    assert len(status.payload["reading"]) == 2
    # Shared area names follow the packaged navigation order.
    expected_order = ["queue-system:domain", "queue-system:architecture"]
    assert [p["id"] for p in status.payload["reading"]] == expected_order
    assert sorted(status.payload["validation"]["scope"]["perspectives"]) == sorted(expected_order)
    href = next(p["href"] for p in status.payload["reading"] if p["id"].endswith(":architecture"))
    perspective = get_link(reader_runtime, href)
    assert perspective.status == 200, perspective.payload
    assert perspective.payload["navigation"] == status.payload["reading"]
    assert perspective.payload["workspace"] == status.payload["workspace"]
    for entry in perspective.payload["navigation"]:
        node = reader_runtime.snapshots.reader(status.payload["snapshot_id"]).queries.node(entry["id"])
        assert entry["system"]["id"] == node["content"]["system"]
        assert entry["area_id"] == node["content"]["semantic_area"]
        assert entry["version"] == node["content"]["version"]
    groups = perspective.payload["groups"]
    decisions = next(g for g in groups if g["id"] == "architecture:decision")
    assert len(decisions["facets"]) == 2
    queue = next(g for g in groups if g["id"] == "architecture:subsystem")["facets"][0]
    assert [a["label"] for a in queue["aspects"]] == ["Responsibility Allocation", "Boundary"]
    access = reader_runtime.snapshots.reader(status.payload["snapshot_id"]).queries.access
    queries, original = [], access.query
    def record_query(query):
        queries.append(query)
        return original(query)
    with monkeypatch.context() as capture:
        capture.setattr(access, "query", record_query)
        queue_page = get_link(reader_runtime, queue["href"])
    assert queue_page.status == 200 and len(queue_page.payload["aspects"]) == 2
    assert len([q for q in queries if q.operation == "containment" and q.detail == "full"]) == 1
    # The connection endpoint can still need lookup. The unrelated Aspect's
    # evidence and navigation arrive in the same bounded containment request.
    assert not any(q.operation == "lookup" and q.identity == queue["id"] + ":boundary" for q in queries)
    facet = get_link(reader_runtime, decisions["facets"][1]["href"])
    assert facet.status == 200, facet.payload
    assert validate_payload(reading_inputs.tooling, "design-explorer-reading", facet.payload) == []
    article = facet.payload["article"]
    support = next(link for link in article["links"] if link["target"].endswith("reading.md#zebra-first"))
    assert "#line-" in support["href"]
    document = get_link(reader_runtime, support["href"])
    assert document.status == 200, document.payload
    assert document.payload["source_file"] == {"repository": "repo:corpus", "path": "reading.md"}
    assert [f["label"] for f in document.payload["article"]["outline"]] == [
        "Supporting notes", "Zebra first", "Supporting detail", "Deep supporting detail", "Alpha later",
    ]
    assert "<script>" not in document.payload["article"]["html"]
    assert "javascript:" not in document.payload["article"]["html"]
    assert len(document.payload["article"]["diagnostics"]) == 3
    assert any("deploy.png" in d["message"] and d["code"] == "reader.link-unavailable"
               for d in document.payload["article"]["diagnostics"])
    assert "Deployment overview" in document.payload["article"]["html"]
    assert "suppressedInline" not in document.payload["article"]["html"]
    image_links = []
    class ImageLinks(HTMLParser):
        def handle_starttag(self, tag, attrs):
            if tag == "a" and "diagram_id=" in dict(attrs).get("href", ""):
                image_links.append(dict(attrs)["href"])
    ImageLinks().feed(document.payload["article"]["html"])
    assert len(image_links) == 2, "Both the authored link and diagram image remain navigable"
    assert all(get_link(reader_runtime, href).status == 200 for href in image_links)
    assert document.payload["article"]["diagrams"]
    assert facet.payload["aspects"][0]["evidence"]
    assert {r["category"] for r in facet.payload["connections"]} == {"relationship-claim", "content-reference"}
    claim = next(r["claim"] for r in facet.payload["connections"] if r["category"] == "relationship-claim")
    assert claim["predicate"] == "architecture:governs" and claim["evidence"]
    assert claim["source"].endswith(":choice")
    assert claim["target"].endswith(":responsibility-allocation")
    assert claim["location"]["path"].endswith("queue-capacity.md")
    before = document.payload
    (reading_inputs.model_root / "reading.md").write_text("Uncommitted replacement")
    assert get_link(reader_runtime, support["href"]).payload == before
    assert "Résumé evidence" in before["article"]["html"]


def test_reader_cache_is_shared_and_reload_expires_handles(reader_runtime, reading_inputs, monkeypatch):
    from continuous_assurance import corpus_markdown
    from continuous_assurance.semantic_areas import SemanticAreaCatalog, resolution

    result = reader_runtime.snapshots.load(*KEY)
    identity = result.snapshot.id
    access = reader_runtime.snapshots.access(identity).graph
    def forbidden(*args, **kwargs):
        pytest.fail("Readers must reuse prepared syntax and Semantic Area definitions")
    with monkeypatch.context() as consumption:
        consumption.setattr(corpus_markdown, "parse_sources", forbidden)
        consumption.setattr(SemanticAreaCatalog, "from_captured", forbidden)
        consumption.setattr(resolution, "resolve_model_definition", forbidden)
        status = system(reader_runtime).payload
        with ThreadPoolExecutor(max_workers=4) as pool:
            readers = list(pool.map(lambda _: reader_runtime.snapshots.reader(identity), range(8)))
        assert all(reader is readers[0] for reader in readers)
        assert readers[0].queries.access is access
        assert readers[0].system_map.page({})["facet_kinds"]
        href = status["reading"][0]["href"]
        assert get_link(reader_runtime, href).status == 200
    reader_runtime.reload_model()
    assert get_link(reader_runtime, href).payload["error"]["code"] == "snapshot-unavailable"


@pytest.mark.parametrize("slug_headings", [False, True])
def test_profile_reader_preserves_nested_sections_and_typed_references(profile_inputs, slug_headings):
    source = profile_inputs.corpus / "architecture/subsystem/queue.md"
    if slug_headings:
        lines = source.read_text().splitlines(keepends=True)
        source.write_text("".join(
            line.split(" ", 1)[0] + " " + line.split(" ", 1)[1].lower().replace(" ", "-")
            if line.startswith("##") else line for line in lines
        ))
        profile_inputs.commit()
    build = build_corpus(profile_inputs.selection, tooling_root=profile_inputs.tooling)
    assert build.validation_result["outcome"] == "pass"
    reader = CorpusReader(build.snapshot, tooling_root=profile_inputs.tooling)
    facet = reader.get("facet", "queue-system:architecture:subsystem/queue")
    assert validate_payload(profile_inputs.tooling, "design-explorer-reading", facet) == []
    article = facet["article"]
    assert any(h["level"] == 6 and h["label"] == "Enabled" for h in article["outline"])
    assert "<td>false</td>" in article["html"] and "<h6 id=" in article["html"]
    assert "first paragraph explains" in article["html"] and "second paragraph records" in article["html"]
    assert any(r["category"] == "content-reference" for r in facet["connections"])
    typed = next(link for link in article["links"] if link["target"].startswith("corpus:/"))
    authored = (profile_inputs.corpus / "architecture/subsystem/queue.md").read_text()
    line = authored.splitlines().index("## boundary" if slug_headings else "## Boundary") + 1
    boundary = reader.queries.node("queue-system:architecture:subsystem/queue:boundary")
    assert boundary["heading"]["text"] == ("boundary" if slug_headings else "Boundary")
    assert boundary["content"]["details"]["_sections"]["failure-and-recovery"]["_heading"] == (
        "failure-and-recovery" if slug_headings else "Failure And Recovery")
    assert facet["aspects"][0]["label"] == "Boundary"
    assert {h["label"] for h in article["outline"]} >= (
        {"Failure and recovery", "Retry policy", "Enabled"} if slug_headings else
        {"Failure And Recovery", "Retry Policy", "Enabled"})
    assert typed["href"].endswith(f"#line-{line}")
    assert facet["context"]["version"] == "0.2.1"
    assert any(r.get("source") == "local-files" for r in facet["context"]["provenance"]["repositories"])
    assert "inputs" not in facet["context"]


def test_reader_preserves_variable_titles_and_formats_their_declared_children(profile_inputs):
    template = profile_inputs.tooling / "modelers/compact/semantic-areas/architecture/representation-profile/subsystem-record.template.md"
    extension = """<!--
The implementation's own source account.

Type: object
-->
#### {{source_account_title}}

[Return to the source account](#pre-commit-hook).

<!--
Behavior observed in the named source account.

Type: string
-->
##### observed-behavior

The hook validates the staged files.

"""
    marker = "<!--\nFailure handling for the selected boundary."
    text = template.read_text()
    assert marker in text
    template.write_text(text.replace(marker, extension + marker, 1))
    source = profile_inputs.corpus / "architecture/subsystem/queue.md"
    authored = source.read_text().replace("#### Failure And Recovery",
        without_declarations(extension) + "#### Failure And Recovery", 1)
    authored = authored.replace("{{source_account_title}}", "pre-commit-hook")
    source.write_text(authored)
    profile_inputs.commit()
    build = build_corpus(profile_inputs.selection, tooling_root=profile_inputs.tooling)
    assert build.validation_result["outcome"] == "pass", build.validation_result["diagnostics"]
    reader = CorpusReader(build.snapshot, tooling_root=profile_inputs.tooling)
    facet = reader.get("facet", "queue-system:architecture:subsystem/queue")
    article = facet["article"]
    line = authored.splitlines().index("#### pre-commit-hook") + 1
    heading = next(h for h in article["outline"] if h["anchor"] == f"line-{line}")
    assert heading["label"] == "pre-commit-hook"
    assert f'<h4 id="line-{line}">pre-commit-hook</h4>' in article["html"]
    assert any(h["level"] == 5 and h["label"] == "Observed behavior" for h in article["outline"])
    assert ">Observed behavior</h5>" in article["html"]
    link = next(link for link in article["links"] if link["target"] == "#pre-commit-hook")
    assert link["href"].endswith(f"#line-{line}")
    boundary = reader.queries.node("queue-system:architecture:subsystem/queue:boundary")
    account = boundary["content"]["details"]["_sections"]["pre-commit-hook"]
    assert account["_heading"] == "pre-commit-hook"
    assert account["_sections"]["observed-behavior"]["_heading"] == "observed-behavior"
    assert source.read_text() == authored
    assert article["diagnostics"] == []


def test_invalid_replacement_keeps_previous_perspective_readers_open(reading_inputs, tmp_path):
    from continuous_assurance_design_explorer.runtime import DesignExplorerRuntimeError
    runtime = DesignExplorerRuntime(reading_inputs.tooling, source_root=reading_inputs.corpus)
    first = system(runtime).payload
    facet = reading_inputs.model_root / "model/architecture/decision/queue-capacity.md"
    facet.write_text(facet.read_text().replace("## Choice", "## Undeclared Aspect", 1))
    reading_inputs.record_validation()
    with pytest.raises(DesignExplorerRuntimeError, match="lifecycle.not-qualified"):
        runtime.reload_model()
    payload = system(runtime).payload
    assert payload["snapshot_id"] == first["snapshot_id"]
    assert payload["validation"] == first["validation"]
    assert payload["qualification"] == first["qualification"]
    assert len(payload["reading"]) == 2
    for perspective in payload["reading"]:
        assert get_link(runtime, perspective["href"]).status == 200


def test_support_boundaries_diagram_failures_and_response_validation(reader_runtime, monkeypatch):
    from continuous_assurance_design_explorer.features.continuous_assurance import reading_content
    from continuous_assurance._tools.visualizers.mermaid.errors import MermaidRenderError

    status = system(reader_runtime).payload
    reader = reader_runtime.snapshots.reader(status["snapshot_id"])
    source = FileSelection("repo:corpus", "reading.md")
    perspective = "queue-system:architecture"
    for target in ("javascript:alert(1)", "data:text/html,hi", "//outside.invalid", "/etc/passwd", "../../../../../../etc/passwd", "bad%5Cpath", "#absent", "absent.md", "a.md?path=b", "https://user:secret@example.invalid", "bad\x00path"):
        with pytest.raises(GraphAccessError):
            reader.content.link(target, source, perspective)
    assert reader.content.link("https://example.invalid/guide", source, perspective) == "https://example.invalid/guide"
    with pytest.raises(GraphAccessError, match="not part of the active reader"):
        reader.get("source_document", "invented")

    seen = []
    def rendered(text, executable, content_roots):
        seen.append(text)
        return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><script>alert(1)</script><a href="javascript:alert(1)" onclick="alert(1)"><text>Safe label</text></a></svg>'
    monkeypatch.setattr(reading_content, "render_mermaid_source", rendered)
    article = reader.content.article(source, perspective)
    handle = reader.content.target(article["diagrams"][0]["id"])
    diagram = reader.content.diagram(handle)
    assert seen == ["graph LR; A --> B\n"]
    assert "Safe label" in diagram["svg"]
    assert all(value not in diagram["svg"] for value in ("script", "onclick", "javascript:"))
    def unavailable(*args):
        raise MermaidRenderError("Mermaid rendering timed out")
    monkeypatch.setattr(reading_content, "render_mermaid_source", unavailable)
    failed = reader.content.diagram(handle)
    assert failed["source"] == seen[0] and failed["svg"] is None
    assert failed["diagnostics"][0]["code"] == "reader.diagram-unavailable"
    # A malformed page never crosses the HTTP boundary; unexpected failures are sanitized.
    monkeypatch.setattr(reader, "get", lambda *args: {"kind": "continuous-assurance-reading"})
    assert get_link(reader_runtime, status["reading"][0]["href"]).payload["error"]["code"] == "invalid-response"
    def broken(*args):
        raise RuntimeError("private detail")
    monkeypatch.setattr(reader, "get", broken)
    response = get_link(reader_runtime, status["reading"][0]["href"])
    assert response.status == 500 and "private detail" not in str(response.payload)


@pytest.mark.parametrize("error", [ValueError("private detail"), Base64Error("private decode detail")])
def test_internal_value_errors_are_sanitized(reader_runtime, monkeypatch, error):
    status = system(reader_runtime).payload
    reader = reader_runtime.snapshots.reader(status["snapshot_id"])
    def broken(*args):
        raise error
    monkeypatch.setattr(reader, "get", broken)
    response = get_link(reader_runtime, status["reading"][0]["href"])
    assert response.status == 500
    assert response.payload["error"]["code"] == "invalid-response"
    assert str(error) not in str(response.payload)


@pytest.mark.parametrize("failure", ["construction", "overview"])
def test_system_status_survives_reader_failures(reader_runtime, monkeypatch, failure):
    from continuous_assurance_design_explorer import snapshots
    calls = []
    def broken(*args, **kwargs):
        calls.append(1)
        raise GraphAccessError("invalid-snapshot", "private failure detail")
    if failure == "construction":
        monkeypatch.setattr(snapshots, "CorpusReader", broken)
    else:
        monkeypatch.setattr(CorpusReader, "overview", broken)
    for _ in range(2):
        response = system(reader_runtime)
        assert response.status == 200
        assert response.payload["validation"]["outcome"] == "pass"
        assert "reading" not in response.payload
        assert response.payload["reading_diagnostics"][0]["code"] == "reader.navigation-unavailable"
        assert "private failure detail" not in str(response.payload)
    assert len(calls) == (1 if failure == "construction" else 2)


def test_reading_survives_navigation_failure(reader_runtime, monkeypatch, caplog):
    status = system(reader_runtime).payload
    reader = reader_runtime.snapshots.reader(status["snapshot_id"])
    def broken():
        raise GraphAccessError("invalid-snapshot", "private navigation detail")
    monkeypatch.setattr(reader, "overview", broken)
    response = get_link(reader_runtime, status["reading"][0]["href"])
    assert response.status == 200
    assert response.payload["groups"]
    assert response.payload["complete"] is True
    assert "navigation" not in response.payload
    assert response.payload["navigation_diagnostics"][0]["code"] == "reader.navigation-unavailable"
    assert "private navigation detail" not in str(response.payload)
    record = next(record for record in caplog.records if "Could not compose navigation" in record.message)
    assert status["snapshot_id"] in record.message
    assert record.exc_info is not None
    assert "private navigation detail" in str(record.exc_info[1])


@pytest.mark.parametrize("field", ["source_root", "model_root", "modeler"])
def test_reading_workspace_requires_the_fixed_binding(reader_runtime, field):
    status = system(reader_runtime).payload
    payload = get_link(reader_runtime, status["reading"][0]["href"]).payload
    del payload["workspace"][field]
    assert validate_payload(reader_runtime.application_root, "design-explorer-reading", payload)


@pytest.mark.parametrize("field", ["href", "system", "area_id", "version"])
def test_navigation_contract_requires_captured_ownership_and_versions(reader_runtime, field):
    overview = system(reader_runtime).payload["reading"]
    assert validate_payload(reader_runtime.application_root, "design-explorer-reading", overview, definition="overview") == []
    del overview[0][field]
    assert validate_payload(reader_runtime.application_root, "design-explorer-reading", overview, definition="overview")


def test_retired_views_and_malformed_requests_do_not_construct_readers(reader_runtime, monkeypatch):
    from continuous_assurance_design_explorer import snapshots
    # Loading the capture is separate from preparing its presentation reader.
    snapshot = reader_runtime.snapshots.load(*KEY).snapshot
    def forbidden(*args, **kwargs):
        raise AssertionError("This route must not construct a reader")
    monkeypatch.setattr(snapshots, "CorpusReader", forbidden)
    for route in ("model-item",):
        path = "/api/design-explorer/continuous-assurance/" + route
        response = reader_runtime.continuous_assurance_get(path, urlencode({"snapshot_id": snapshot.id}))
        assert response.status == 404 and response.payload["error"]["code"] == "resource-not-found"
        response = reader_runtime.continuous_assurance_get(path, "snapshot_id=retired")
        assert response.status == 404 and response.payload["error"]["code"] == "resource-not-found"
    response = reader_runtime.continuous_assurance_get("/api/design-explorer/continuous-assurance/facet",
        urlencode({"snapshot_id": snapshot.id, "unexpected": "value"}))
    assert response.status == 400 and response.payload["error"]["code"] == "invalid-request"


@pytest.mark.parametrize("reload_first", [True, False])
def test_reader_retries_a_previously_failed_mermaid_render(reader_runtime, monkeypatch, reload_first):
    from continuous_assurance._tools.visualizers.mermaid import renderer
    calls = []
    def render(args, **kwargs):
        calls.append(args)
        if len(calls) == 1:
            raise FileNotFoundError()
        Path(args[args.index("-o") + 1]).write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><text>Recovered</text></svg>')
        return SimpleNamespace(returncode=0)
    monkeypatch.setattr(renderer, "run_bounded", render)
    renderer._render_source_cached.cache_clear()
    def diagram_link():
        status = system(reader_runtime).payload
        reader = reader_runtime.snapshots.reader(status["snapshot_id"])
        return reader.content.link("diagram.mmd", FileSelection("repo:corpus", "reading.md"),
                                   "queue-system:architecture")
    try:
        first = diagram_link()
        failed = get_link(reader_runtime, first).payload["diagram"]
        assert failed["svg"] is None and failed["source"]
        assert failed["diagnostics"][0]["code"] == "reader.diagram-unavailable"
        assert len(calls) == 1
        if reload_first:
            reader_runtime.reload_model()
        second = diagram_link() if reload_first else first
        assert (second != first) == reload_first
        response = get_link(reader_runtime, second)
        assert response.status == 200 and "Recovered" in response.payload["diagram"]["svg"]
        assert response.payload["diagram"]["diagnostics"] == []
        assert len(calls) == 2
    finally:
        renderer._render_source_cached.cache_clear()


@pytest.mark.parametrize("extra", ["&path=/etc/passwd", "&perspective_id=duplicate", "&unknown=value"])
def test_reader_requests_reject_paths_and_duplicate_selection(reader_runtime, extra):
    href = system(reader_runtime).payload["reading"][0]["href"]
    result = get_link(reader_runtime, href + extra)
    assert result.status == 400
    assert result.payload["error"]["code"] == "invalid-request"
