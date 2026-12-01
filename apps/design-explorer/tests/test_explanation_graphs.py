"""Area explanation discovery, rendering adaptation, and HTTP navigation.

Both maintained packages exercise real Markdown interpretation. Small temporary
packages isolate path and acquisition failures; only expensive Mermaid rendering
is substituted here, with real renderer integration in the browser smoke test.
"""

import json
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
from urllib.error import HTTPError
from urllib.parse import urlencode

import pytest

from continuous_assurance.source_models import FileSelection
from continuous_assurance_design_explorer.config import DesignExplorerConfig
from continuous_assurance_design_explorer.features.semantic_areas.explanation_graphs import ExplanationGraphs
from continuous_assurance_design_explorer.features.semantic_areas.explanation_sources import AreaExplanations, ExplanationGraphError
from continuous_assurance._tools.visualizers.mermaid.errors import MermaidRenderError
from design_explorer_test_support import REPO_ROOT, compact_config, running_server


def fixture_service(tmp_path):
    area = tmp_path / "semantic-areas/example"
    (area / "explanations").mkdir(parents=True)
    metadata = SimpleNamespace(describe=lambda area_id: {"version": "0.1.0"},
        sources=SimpleNamespace(areas=[SimpleNamespace(id="area:example", definition={},
            manifest=FileSelection("repo:semantic-areas", "example/manifest.yaml"))]))
    config = SimpleNamespace(repo_root=tmp_path, semantic_area_root=tmp_path / "semantic-areas",
        semantic_sources=[SimpleNamespace(id="area:example")], definition_catalog=metadata, content_roots=(tmp_path,))
    return ExplanationGraphs(config), area


@pytest.mark.parametrize("modeler", ["compact"])
def test_maintained_graph_catalogs_include_shared_views_and_authored_labels(modeler):
    config = DesignExplorerConfig.load(REPO_ROOT, modeler_root=REPO_ROOT / "modelers" / modeler)
    graphs = config.explanation_graphs
    catalogs = {area.id: graphs.catalog(area.id) for area in config.definition_catalog.sources.areas}
    for area in config.definition_catalog.sources.areas:
        catalog = catalogs[area.id]
        directory = config.semantic_area_root / Path(area.manifest.path).parent / "explanations"
        assert {graph["id"] for graph in catalog["graphs"]} == {
            path.relative_to(directory).with_suffix("").as_posix()
            for path in directory.rglob("*.mmd")
        } | {"../artifact-topology", "../facet-traceability"}
        assert [g["id"] for g in catalog["graphs"][:4]] == [
            "../artifact-topology", "../facet-traceability", "facet-traceability", "aspect-traceability"
        ]
        assert all(g["group"] == "overview" for g in catalog["graphs"][:4])
        assert all(g["group"] == "area-specific" for g in catalog["graphs"][4:])
        assert catalog["graphs"][1]["label"] == "Shared Facet traceability"
        assert catalog["diagnostics"] == []
        assert all(g["diagnostics"] == [] for g in catalog["graphs"])
    if modeler == "compact":
        purpose = next(g for g in catalogs["area:domain"]["graphs"] if g["id"] == "purpose-and-scope")
        assert purpose["label"] == "Purpose and Scope"
        assert purpose["question"] == "Which registered connections involve purpose and scope?"
        assert purpose["basis"][0]["href"].endswith("document=semantic-model.md#relationships")
        checking = next(g for g in catalogs["area:verification"]["graphs"] if g["id"] == "tests")
        assert checking["label"] == "Tests"
        return
    behavior = next(g for g in catalogs["area:domain"]["graphs"] if g["id"] == "activities")
    assert behavior["label"] == "Activities"
    assert "within and across Perspectives" in behavior["question"]
    assert behavior["basis"][0]["href"] == (
        "/semantic-areas/area:domain/?view=graphs&graph=activities"
        "&document=semantic-model.md#activities"
    )
    verification = {g["id"]: g for g in catalogs["area:verification"]["graphs"]}
    assert verification["obligations"]["label"] == "Verification obligations"
    assert verification["evidence"]["label"] == "Evidence"
    assert not verification["facet-traceability"]["question"].startswith("Follow the reasoning view")


def test_only_the_first_view_cell_defines_graph_metadata(tmp_path):
    service, area = fixture_service(tmp_path)
    for name in ("first", "other"):
        (area / f"explanations/{name}.mmd").write_text("%% Question: Source question\nflowchart LR\n A-->B\n")
    (area / "meaning.md").write_text("# Meaning\n")
    (area / "explanations/main.md").write_text(
        "[prose label](first.mmd)\n\n"
        "| View | Question | Basis |\n| --- | --- | --- |\n"
        "| [Authored title](first.mmd) | Keep this question | [Other view](other.mmd), [Meaning](../meaning.md) |\n"
        "| [Later title](first.mmd) | Ignore this duplicate | |\n"
        "| Reader's purpose | Follow [another route](other.mmd) | |\n\n"
        "[last prose label](first.mmd)\n"
    )
    graphs = {g["id"]: g for g in service.catalog("area:example")["graphs"]}
    assert graphs["first"]["label"] == "Authored title"
    assert graphs["first"]["question"] == "Keep this question"
    assert [link["label"] for link in graphs["first"]["basis"]] == ["Other view", "Meaning"]
    assert graphs["other"]["label"] == "Other"
    assert graphs["other"]["question"] == "Source question"
    assert graphs["other"]["basis"] == []


@pytest.mark.parametrize("authored_title", ["Authored **overview**", ""])
def test_common_graph_titles_keep_authored_text_or_the_common_fallback(tmp_path, authored_title):
    service, area = fixture_service(tmp_path)
    common = [("../artifact-topology", "Artifact topology"), ("../facet-traceability", "Cross-Perspective Facets"),
              ("facet-traceability", "Facet traceability"), ("aspect-traceability", "Aspect traceability")]
    rows = []
    for identity, _ in common:
        path = (area.parent / (identity.removeprefix("../") + ".mmd") if identity.startswith("../")
                else area / "explanations" / (identity + ".mmd"))
        path.write_text("flowchart LR\n A-->B\n")
        target = "../" + identity + ".mmd" if identity.startswith("../") else identity + ".mmd"
        rows.append(f"| [{authored_title}]({target}) | Authored question |")
    (area / "explanations/main.md").write_text("| View | Question |\n| --- | --- |\n" + "\n".join(rows) + "\n")
    catalog = service.catalog("area:example")
    assert catalog["diagnostics"] == []
    assert [g["id"] for g in catalog["graphs"]] == [identity for identity, _ in common]
    assert [g["label"] for g in catalog["graphs"]] == ["Authored overview" if authored_title else fallback for _, fallback in common]
    assert all(g["group"] == "overview" and g["question"] == "Authored question" for g in catalog["graphs"])


def test_unlinked_graphs_are_discovered_and_failed_sources_remain_independent(tmp_path):
    service, area = fixture_service(tmp_path)
    (area / "explanations/unlinked-view.mmd").write_text("flowchart LR\n A-->B\n")
    (area / "explanations/bad.mmd").write_bytes(b"\xff")
    catalog = service.catalog("area:example")
    by_id = {g["id"]: g for g in catalog["graphs"]}
    assert by_id["unlinked-view"]["label"] == "Unlinked view"
    assert by_id["unlinked-view"]["diagnostics"] == []
    assert by_id["bad"]["diagnostics"][0]["code"] == "design-explorer.graph-source-unavailable"
    (area / "explanations/bad.mmd").write_text("flowchart LR\n X-->Y\n")
    assert all(not g["diagnostics"] for g in service.catalog("area:example")["graphs"])


@pytest.mark.parametrize("path", ["../secret.md", "/secret.md", "explanations/../secret.md", "C:/secret.md", "bad\\path.md", "explanations/graph.mmd"])
def test_documents_reject_invalid_paths_and_non_markdown(tmp_path, path):
    service, _ = fixture_service(tmp_path)
    with pytest.raises(ExplanationGraphError):
        service.document("area:example", path)


def test_symlink_targets_cannot_leave_the_area_and_bad_catalogs_are_visible(tmp_path):
    service, area = fixture_service(tmp_path)
    (tmp_path / "secret.md").write_text("private material")
    (area / "escape.md").symlink_to("../../secret.md")
    with pytest.raises(ExplanationGraphError, match="outside|Invalid repository-relative path"):
        service.document("area:example", "escape.md")
    (area / "explanations").rmdir()
    (area / "explanations").symlink_to(tmp_path)
    result = service.catalog("area:example")
    assert result["graphs"] == []
    assert result["diagnostics"][0]["code"] == "design-explorer.graph-catalog-unavailable"


def test_empty_catalog_and_unknown_selections(tmp_path):
    service, area = fixture_service(tmp_path)
    (area / "explanations").rmdir()
    assert service.catalog("area:example")["graphs"] == []
    with pytest.raises(ExplanationGraphError, match="unavailable"):
        service.catalog("area:unknown")
    with pytest.raises(ExplanationGraphError, match="not in"):
        service.diagram("area:example", "missing")


@pytest.mark.parametrize("local_directory", ["missing", "not-directory", "outside-area", "unreadable"])
def test_shared_views_remain_available_without_local_discovery(tmp_path, monkeypatch, local_directory):
    service, area = fixture_service(tmp_path)
    directory = area / "explanations"
    if local_directory == "unreadable":
        original = type(directory).rglob

        def scan(path, pattern):
            if path == directory:
                raise PermissionError("Cannot enumerate local explanations")
            return original(path, pattern)

        monkeypatch.setattr(type(directory), "rglob", scan)
    else:
        directory.rmdir()
        if local_directory == "not-directory":
            directory.write_text("Not a directory")
        elif local_directory == "outside-area":
            directory.symlink_to(tmp_path)
    for name in ("artifact-topology", "facet-traceability"):
        (area.parent / f"{name}.mmd").write_text("flowchart LR\n A-->B\n")
    (area / "semantic-model.md").write_text(
        "# Meaning\n\n[Shared Facets](../facet-traceability.mmd)\n"
    )
    catalog = service.catalog("area:example")
    assert [graph["id"] for graph in catalog["graphs"]] == ["../artifact-topology", "../facet-traceability"]
    assert all(graph["group"] == "overview" and not graph["diagnostics"] for graph in catalog["graphs"])
    assert [diagnostic["code"] for diagnostic in catalog["diagnostics"]] == (
        [] if local_directory == "missing" else ["design-explorer.graph-catalog-unavailable"]
    )
    article = service.document("area:example", "semantic-model.md")
    assert "graph=..%2Ffacet-traceability" in article["html"]
    assert article["diagnostics"] == []


def test_shared_views_use_one_source_and_resolve_configured_neighbor_links(tmp_path):
    service, area = fixture_service(tmp_path)
    neighbor = tmp_path / "semantic-areas/neighbor"
    (neighbor / "explanations").mkdir(parents=True)
    (neighbor / "semantic-model.md").write_text("# Neighbor\n\n## Claim\n\nOwned meaning.\n")
    (neighbor / "explanations/facet-traceability.mmd").write_text("flowchart LR\n A-->B\n")
    service.config.definition_catalog.sources.areas.append(SimpleNamespace(id="area:neighbor", definition={},
        manifest=FileSelection("repo:semantic-areas", "neighbor/manifest.yaml")))
    shared = tmp_path / "semantic-areas"
    (shared / "artifact-topology.mmd").write_text("%% Question: Shared boundaries\nflowchart LR\n A-->B\n")
    (shared / "artifact-topology.md").write_text(
        "# Shared topology\n\n[Claim](neighbor/semantic-model.md#claim)\n\n"
        "[Graph](neighbor/explanations/facet-traceability.mmd)\n"
    )
    (area / "explanations/main.md").write_text(
        "| View | Question | Basis |\n| --- | --- | --- |\n"
        "| [Shared](../../artifact-topology.mmd) | Where does knowledge live? | [Basis](../../artifact-topology.md) |\n"
    )
    catalog = service.catalog("area:example")
    assert catalog["diagnostics"] == []
    assert len(catalog["graphs"]) == 1
    graph = catalog["graphs"][0]
    assert graph["path"] == "../artifact-topology.mmd"
    assert graph["question"] == "Where does knowledge live?"
    assert "document=..%2Fartifact-topology.md" in graph["basis"][0]["href"]
    article = service.document("area:example", "../artifact-topology.md", "../artifact-topology")
    assert article["diagnostics"] == []
    assert "/semantic-areas/area:neighbor/" in article["html"]
    assert "document=semantic-model.md#claim" in article["html"]
    assert "graph=facet-traceability" in article["html"]
    assert service._area("area:example").read("../artifact-topology.md").source.path == "artifact-topology.md"


def test_maintained_shared_articles_link_to_the_compact_shared_profile():
    graphs = compact_config().explanation_graphs
    for page in ("../artifact-topology.md", "../README.md"):
        article = graphs.document("area:domain", page)
        assert "document=..%2Fshared-fields.profile.md" in article["html"]
        assert all("shared-fields.profile.md" not in d["message"] for d in article["diagnostics"])
    assert graphs.document("area:domain", "../shared-fields.profile.md")["label"] == "Shared Aspect Fields"


def test_only_the_selected_areas_bound_shared_profile_is_readable(tmp_path):
    service, area = fixture_service(tmp_path)
    selected = service.config.definition_catalog.sources.areas[0]
    selected.definition["shared_profile"] = {"path": "alternate.profile.md", "fields": ["evidence"]}
    for name in ("alternate.profile.md", "unbound.profile.md"):
        (area.parent / name).write_text("# Shared definitions\n")
    (area / "meaning.md").write_text("# Meaning\n\n[Fields](../alternate.profile.md)\n")
    assert "document=..%2Falternate.profile.md" in service.document("area:example", "meaning.md")["html"]
    assert service.document("area:example", "../alternate.profile.md")["label"] == "Shared definitions"
    with pytest.raises(ExplanationGraphError):
        service.document("area:example", "../unbound.profile.md")


@pytest.mark.parametrize("surface", ["catalog", "document", "diagram"])
def test_graph_links_reuse_catalogs_with_reciprocal_area_links(tmp_path, monkeypatch, surface):
    service, area = fixture_service(tmp_path)
    neighbor = area.parent / "neighbor"
    (neighbor / "explanations").mkdir(parents=True)
    service.config.definition_catalog.sources.areas.append(SimpleNamespace(id="area:neighbor", definition={},
        manifest=FileSelection("repo:semantic-areas", "neighbor/manifest.yaml")))
    for package, other in ((area, "neighbor"), (neighbor, "example")):
        (package / "explanations/one.mmd").write_text(
            f'flowchart LR\n A[Alpha]\n click A "../../{other}/explanations/one.mmd"\n'
        )
        (package / "explanations/main.md").write_text(
            "| View | Question | Basis |\n| --- | --- | --- |\n"
            f"| [One](one.mmd) | Why? | [Other](../../{other}/explanations/one.mmd) |\n"
        )
    (area.parent / "artifact-topology.mmd").write_text("flowchart LR\n A-->B\n")
    (area / "meaning.md").write_text(
        "# Meaning\n\n[Other](../neighbor/explanations/one.mmd)\n\n"
        "[Other again](../neighbor/explanations/one.mmd)\n\n"
        "[Shared](../artifact-topology.mmd)\n"
    )
    calls = Counter()
    original = AreaExplanations.catalog

    def catalog(source):
        calls[source.area_id] += 1
        return original(source)

    monkeypatch.setattr(AreaExplanations, "catalog", catalog)
    if surface == "catalog":
        result = service.catalog("area:example")
        graph = next(graph for graph in result["graphs"] if graph["id"] == "one")
        assert graph["basis"][0]["href"] == service.href("area:neighbor", "one")
    elif surface == "document":
        result = service.document("area:example", "meaning.md")
        assert result["html"].count("/semantic-areas/area:neighbor/") == 2
        assert "graph=..%2Fartifact-topology" in result["html"]
    else:
        svg = '<svg xmlns="http://www.w3.org/2000/svg" id="test" class="flowchart" aria-roledescription="flowchart-v2" viewBox="0 0 200 100"><a href="../../neighbor/explanations/one.mmd"><g class="node" id="test-flowchart-A-0" transform="translate(10,20)"><rect width="50" height="30"/><text class="nodeLabel">Alpha</text></g></a></svg>'
        monkeypatch.setattr("continuous_assurance_design_explorer.features.semantic_areas.explanation_graphs.render_mermaid_source", lambda *args: svg)
        result = service.diagram("area:example", "one")
        assert result["node_links"][0]["href"] == service.href("area:neighbor", "one")
    assert result["diagnostics"] == []
    assert calls == {"area:example": 1, "area:neighbor": 1}
    reverse = next(graph for graph in service.catalog("area:neighbor")["graphs"] if graph["id"] == "one")
    assert reverse["basis"][0]["href"] == service.href("area:example", "one")
    assert reverse["diagnostics"] == []
    assert calls == {"area:example": 1, "area:neighbor": 1}


@pytest.mark.parametrize("target", [
    "../../private.md", "../../unconfigured/semantic-model.md",
    "../../neighbor/escape.md", "../../neighbor/outside.mmd",
])
def test_cross_area_links_reject_unlisted_files_areas_and_symlink_escapes(tmp_path, target):
    service, area = fixture_service(tmp_path)
    (tmp_path / "semantic-areas/private.md").write_text("private")
    for name in ("neighbor", "unconfigured"):
        neighbor = tmp_path / "semantic-areas" / name
        neighbor.mkdir()
        (neighbor / "semantic-model.md").write_text("# Meaning\n")
        (neighbor / "outside.mmd").write_text("flowchart LR\n A-->B\n")
        (neighbor / "escape.md").symlink_to("../private.md")
    service.config.definition_catalog.sources.areas.append(SimpleNamespace(id="area:neighbor", definition={},
        manifest=FileSelection("repo:semantic-areas", "neighbor/manifest.yaml")))
    (area / "explanations/main.md").write_text(f"# Index\n\n[Unavailable]({target})\n")
    result = service.document("area:example", "explanations/main.md")
    assert '<a>Unavailable</a>' in result["html"]
    assert result["diagnostics"][0]["code"] == "design-explorer.explanation-link-unavailable"


def test_shared_symlink_cannot_redirect_to_another_repository_file(tmp_path):
    service, area = fixture_service(tmp_path)
    (area / "meaning.md").write_text("# Not a shared explanation\n")
    (tmp_path / "semantic-areas/artifact-topology.md").symlink_to("example/meaning.md")
    message = "Shared explanations must not redirect through symbolic links."
    with pytest.raises(ExplanationGraphError, match="Shared explanations must not redirect"):
        service.document("area:example", "../artifact-topology.md")
    (area / "explanations/one.mmd").write_text("flowchart LR\n A-->B\n")
    (tmp_path / "semantic-areas/facet-traceability.mmd").symlink_to("example/explanations/one.mmd")
    graph = service.catalog("area:example")["graphs"][0]
    assert graph["diagnostics"] == [{"code": "design-explorer.graph-source-unavailable", "message": message}]


@pytest.mark.parametrize("name", ["artifact-topology", "facet-traceability"])
def test_local_and_shared_graphs_with_the_same_filename_remain_distinct(tmp_path, name):
    service, area = fixture_service(tmp_path)
    (area / f"explanations/{name}.mmd").write_text("flowchart LR\n A-->B\n")
    (area.parent / f"{name}.mmd").write_text("flowchart LR\n X-->Y\n")
    (area / "explanations/main.md").write_text(
        f"# Index\n\n[Shared](../../{name}.mmd)\n\n[Local]({name}.mmd)\n"
    )
    catalog = service.catalog("area:example")
    assert {g["id"]: g["path"] for g in catalog["graphs"]} == {
        name: f"explanations/{name}.mmd", f"../{name}": f"../{name}.mmd"
    }
    article = service.document("area:example", "explanations/main.md")
    assert f"graph=..%2F{name}" in article["html"]
    assert f"graph={name}" in article["html"]
    assert article["diagnostics"] == []


@pytest.mark.parametrize("broken_symlink", [False, True])
def test_unreadable_index_does_not_remove_graphs(tmp_path, broken_symlink):
    service, area = fixture_service(tmp_path)
    (area / "explanations/one.mmd").write_text("flowchart LR\n A-->B\n")
    index = area / "explanations/main.md"
    if broken_symlink:
        index.symlink_to("missing.md")
    else:
        index.write_bytes(b"\xff")
    catalog = service.catalog("area:example")
    assert [graph["id"] for graph in catalog["graphs"]] == ["one"]
    assert catalog["diagnostics"][0]["code"] == "design-explorer.graph-index-unavailable"


def test_graph_links_require_readable_catalog_members_in_each_surface(tmp_path, monkeypatch):
    service, area = fixture_service(tmp_path)
    (area / "explanations/one.mmd").write_text("flowchart LR\n A[Alpha]\n")
    (area / "outside.mmd").write_text("flowchart LR\n A-->B\n")
    (area / "explanations/main.md").write_text(
        "| View | Question | Basis |\n| --- | --- | --- |\n"
        "| [One](one.mmd) | Why? | [Missing](deleted.mmd) |\n"
    )
    (area / "meaning.md").write_text(
        "# Meaning\n\n[Known](explanations/one.mmd)\n\n"
        "[Missing](explanations/deleted.mmd)\n\n[Not a catalog member](outside.mmd)\n"
    )
    graph = service.catalog("area:example")["graphs"][0]
    assert graph["basis"] == []
    assert graph["diagnostics"][0]["code"] == "design-explorer.explanation-link-unavailable"
    article = service.document("area:example", "meaning.md", "one")
    assert 'graph=one' in article["html"]
    assert '<a>Missing</a>' in article["html"]
    assert len(article["diagnostics"]) == 2
    assert all(d["code"] == "design-explorer.explanation-link-unavailable" for d in article["diagnostics"])
    svg = '<svg xmlns="http://www.w3.org/2000/svg" id="test" class="flowchart" aria-roledescription="flowchart-v2" viewBox="0 0 200 100"><a href="deleted.mmd"><g class="node" id="test-flowchart-A-0" transform="translate(10,20)"><rect width="50" height="30"/><text class="nodeLabel">Alpha</text></g></a></svg>'
    monkeypatch.setattr("continuous_assurance_design_explorer.features.semantic_areas.explanation_graphs.render_mermaid_source", lambda *args: svg)
    rendered = service.diagram("area:example", "one")
    assert rendered["diagram"] is not None
    assert rendered["node_links"] == []
    assert len(rendered["diagnostics"]) == 2
    assert all(d["code"] == "design-explorer.explanation-link-unavailable" for d in rendered["diagnostics"])


def test_unmatched_article_headings_report_the_navigation_limit(tmp_path, monkeypatch):
    service, area = fixture_service(tmp_path)
    (area / "meaning.md").write_text("# Meaning\n")
    monkeypatch.setattr("continuous_assurance_design_explorer.features.semantic_areas.explanation_graphs.render_article",
                        lambda *args: ("<h1>Meaning</h1>", set(), True))
    result = service.document("area:example", "meaning.md")
    assert result["anchors"] == {}
    assert result["diagnostics"][0]["code"] == "design-explorer.explanation-anchor-unavailable"


def test_supporting_articles_keep_anchors_links_and_captured_text(tmp_path):
    service, area = fixture_service(tmp_path)
    doc = area / "meaning.md"
    doc.write_text('# Meaning\n\n## A section\n\nAccepted meaning.\n\n[Self](#a-section)\n\n[Bad](../../secret.md)\n\n<script>bad()</script>\n')
    first = service.document("area:example", "meaning.md", "traceability")
    assert first["anchors"]["a-section"] == "line-3"
    assert "graph=traceability&amp;document=meaning.md#a-section" in first["html"]
    assert "<script>" not in first["html"]
    assert first["diagnostics"][0]["code"] == "design-explorer.explanation-link-unavailable"
    doc.write_text("# Replacement")
    assert "Accepted meaning" in service.document("area:example", "meaning.md")["html"]


def test_article_images_and_empty_title_preserve_readable_content(tmp_path):
    service, area = fixture_service(tmp_path)
    (area / "explanations/flow.mmd").write_text("flowchart LR\n A-->B\n")
    (area / "meaning.md").write_text(
        "# ![](empty.png)\n\n![Request flow](explanations/flow.mmd)\n\n"
        "![Meaning](other.md)\n\n![Missing overview](missing.png)\n\n"
        "Before <script>hidden</script> after.\n")
    (area / "other.md").write_text("# Other\n")
    result = service.document("area:example", "meaning.md")
    assert result["label"] == "meaning.md"
    assert "graph=flow" in result["html"] and "Request flow</a>" in result["html"]
    assert "document=other.md" in result["html"] and "Meaning</a>" in result["html"]
    assert "Missing overview" in result["html"] and "hidden" not in result["html"]
    assert len(result["diagnostics"]) == 2
    assert all(d["code"] == "design-explorer.explanation-link-unavailable" for d in result["diagnostics"])


@pytest.mark.parametrize("tag", ["script", "svg"])
def test_unclosed_article_html_reports_failure_and_keeps_captured_source(tmp_path, tag):
    from html import escape

    service, area = fixture_service(tmp_path)
    text = f"# Install\n\nLoad a <{tag}> tag.\n\n## Configure\n\nSet the queue size.\n"
    path = area / "meaning.md"
    path.write_text(text)
    result = service.document("area:example", "meaning.md")
    assert result["html"] == f"<pre><code>{escape(text, quote=False)}</code></pre>"
    assert result["anchors"] == {}
    assert result["diagnostics"][0]["code"] == "design-explorer.explanation-render-unavailable"
    assert "showing the captured source" in result["diagnostics"][0]["message"]
    path.write_text("# Replacement\n")
    assert service.document("area:example", "meaning.md") == result


def test_linked_article_image_uses_authored_destination_and_uncollapsed_fragment(tmp_path):
    service, area = fixture_service(tmp_path)
    (area / "meaning.md").write_text("# A  B\n\n[![Flow &amp; `retry`](missing.png)](other.md)\n")
    (area / "other.md").write_text("# Other\n")
    result = service.document("area:example", "meaning.md")
    assert result["label"] == "A B" and result["anchors"] == {"a--b": "line-1"}
    assert result["html"].count("<a ") == 1
    assert "document=other.md" in result["html"] and ">Flow &amp; retry</a>" in result["html"]
    assert result["diagnostics"] == []


@pytest.mark.parametrize("depth", [99, 100])
def test_explanation_capacity_retains_captured_source_with_local_diagnostics(tmp_path, depth):
    service, area = fixture_service(tmp_path)
    text = "> " * depth + "<script>retained as source</script>\n"
    path = area / "deep.md"
    path.write_text(text)
    first = service.document("area:example", "deep.md")
    assert first["label"] == "deep.md" and first["anchors"] == {}
    if depth == 100:
        assert "&lt;script&gt;retained as source&lt;/script&gt;" in first["html"]
        assert first["html"].startswith("<pre><code>")
        assert first["diagnostics"][0]["code"] == "design-explorer.explanation-render-unavailable"
        assert "nesting" in first["diagnostics"][0]["message"]
    else:
        assert first["diagnostics"] == []
        assert "retained as source" not in first["html"]
    path.write_text("# Replacement\n")
    assert service.document("area:example", "deep.md") == first


def test_long_paragraph_retains_source_and_ordinary_articles_reuse_parsing(tmp_path, monkeypatch):
    from continuous_assurance_design_explorer.features.semantic_areas import explanation_sources
    from continuous_assurance.source_markdown.parser import MAX_INLINE_BYTES
    original = explanation_sources.parse_document
    parsed = Counter()
    def count(captured):
        parsed[captured.source.path] += 1
        return original(captured)
    monkeypatch.setattr(explanation_sources, "parse_document", count)
    service, area = fixture_service(tmp_path)
    (area / "large.md").write_text("a" * (MAX_INLINE_BYTES + 1))
    (area / "other.md").write_text("# Other\n")
    for _ in range(2):
        large = service.document("area:example", "large.md")
        assert large["diagnostics"][0]["code"] == "design-explorer.explanation-render-unavailable"
        assert large["html"].startswith("<pre><code>") and large["anchors"] == {}
        assert service.document("area:example", "other.md")["label"] == "Other"
    assert parsed["example/other.md"] == 1 and parsed["example/large.md"] == 2


def test_renderer_failure_retains_source_and_retry_uses_shared_adapter(tmp_path, monkeypatch):
    service, area = fixture_service(tmp_path)
    source = "flowchart LR\n A[Alpha]\n"
    (area / "explanations/one.mmd").write_text(source)
    module = "continuous_assurance_design_explorer.features.semantic_areas.explanation_graphs"
    def fail(*args):
        raise MermaidRenderError("Renderer unavailable")
    monkeypatch.setattr(module + ".render_mermaid_source", fail)
    failed = service.diagram("area:example", "one")
    assert failed["diagram"] is None
    assert failed["source"] == source
    assert failed["diagnostics"][0]["code"] == "design-explorer.graph-unavailable"
    svg = '<svg xmlns="http://www.w3.org/2000/svg" id="test" class="flowchart" aria-roledescription="flowchart-v2" viewBox="0 0 200 100"><a href="../meaning.md#meaning"><g class="node" id="test-flowchart-A-0" transform="translate(10,20)"><rect width="50" height="30"/><text class="nodeLabel">Alpha</text></g></a></svg>'
    (area / "meaning.md").write_text("# Meaning\n")
    monkeypatch.setattr(module + ".render_mermaid_source", lambda *args: svg)
    from continuous_assurance_design_explorer.features.semantic_areas import explanation_graphs
    adapt = explanation_graphs.adapt_diagram
    calls = []
    def adapt_after_retry(**inputs):
        calls.append(inputs["repo_path"])
        if len(calls) == 1:
            raise MermaidRenderError("Temporary adaptation failure")
        return adapt(**inputs)
    monkeypatch.setattr(module + ".adapt_diagram", adapt_after_retry)
    rejected = service.diagram("area:example", "one")
    assert rejected["diagram"] is None and rejected["source"] == source
    assert rejected["diagnostics"][0]["code"] == "design-explorer.graph-unavailable"
    result = service.diagram("area:example", "one")
    assert result["diagram"]["interactive"]
    assert result["diagram"]["graph"]["nodes"][0]["id"] == "A"
    assert result["node_links"][0]["node_id"] == "A"
    assert "document=meaning.md#meaning" in result["node_links"][0]["href"]
    assert "href=" not in result["diagram"]["svg"]
    # A second request must skip both subprocess rendering and SVG adaptation.
    original = result["diagram"]["graph"]["nodes"][0]["label"]
    result["diagram"]["graph"]["nodes"][0]["label"] = "changed by caller"
    def repeated(*args, **kwargs):
        pytest.fail("adapted an already captured area graph again")
    monkeypatch.setattr(module + ".render_mermaid_source", repeated)
    monkeypatch.setattr(module + ".adapt_diagram", repeated)
    second = service.diagram("area:example", "one")
    assert second["diagram"]["graph"]["nodes"][0]["label"] == original
    assert second["node_links"] == result["node_links"]


def test_adaptation_cache_belongs_to_the_captured_area_and_configuration(tmp_path, monkeypatch):
    calls = []
    def adapt(self, area, path, source, label, kind):
        calls.append((area.area_id, path, source))
        return {"svg": source}, ()
    monkeypatch.setattr(ExplanationGraphs, "_adapt_graph", adapt)
    service, first = fixture_service(tmp_path)
    areas = service.config.definition_catalog.sources.areas
    areas.append(SimpleNamespace(id="area:other", definition={},
        manifest=FileSelection("repo:semantic-areas", "other/manifest.yaml")))
    second = first.parent / "other"
    (second / "explanations").mkdir(parents=True)
    path = "explanations/one.mmd"
    source = "flowchart LR\n A --> B\n"
    for area in (first, second):
        (area / path).write_text(source)
    assert service.diagram("area:example", "one")["diagram"]
    assert service.diagram("area:other", "one")["diagram"]
    revised = source + "%% revised\n"
    (first / path).write_text(revised)
    assert service.diagram("area:example", "one")["source"] == source
    fresh = ExplanationGraphs(service.config)
    assert fresh.diagram("area:example", "one")["source"] == revised
    assert calls == [("area:example", path, source), ("area:other", path, source),
                     ("area:example", path, revised)]


def test_http_graph_catalog_and_document_work_without_a_corpus():
    config = compact_config()
    with running_server(config) as url:
        query = urlencode({"area_id": "area:domain"})
        with url.client.open("/api/design-explorer/semantic-areas/graphs?" + query) as response:
            graphs = json.load(response)["graphs"]
            assert len(graphs) == 10  # Six Facet views and four overview views.
            assert {"intentions", "domain-concepts"} <= {graph["id"] for graph in graphs}
        with url.client.open("/api/design-explorer/semantic-areas/explanation?" + query + "&path=semantic-model.md") as response:
            assert "Domain" in json.load(response)["html"]
        for selection in ("", "&path=../secret.md"):
            with pytest.raises(HTTPError) as error:
                url.client.open("/api/design-explorer/semantic-areas/explanation?" + query + selection)
            assert error.value.code == 400


@pytest.mark.parametrize("rejection", ["encoding", "shared-link"])
def test_failed_explanation_retries_do_not_exhaust_independent_reads(tmp_path, monkeypatch, rejection):
    from continuous_assurance import repository_files

    limits = repository_files.CaptureLimits(file_bytes=128, total_bytes=128, members=16)
    monkeypatch.setattr(repository_files, "DEFAULT_CAPTURE_LIMITS", limits)
    root = tmp_path / "areas"
    area = root / "example"
    area.mkdir(parents=True)
    (area / "good.md").write_bytes(b"# Good")
    (area / "oversized.md").write_bytes(b"x" * 129)
    if rejection == "encoding":
        (area / "bad.md").write_bytes(b"\xff" * 64)
        path, reason = "bad.md", "utf-8"
    else:
        (root / "README.md").symlink_to("example/good.md")
        path, reason = "../README.md", "Shared explanations must not redirect"
    reader = AreaExplanations(root, "area:example", "example", None)
    for _ in range(20):
        with pytest.raises(ExplanationGraphError, match=reason):
            reader.read(path)
    with pytest.raises(ExplanationGraphError, match="byte limit"):
        reader.read("oversized.md")
    good = reader.read("good.md")
    assert good.content == b"# Good"
    (area / "good.md").write_bytes(b"# Changed")
    assert reader.read("good.md") is good
