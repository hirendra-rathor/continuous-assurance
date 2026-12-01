"""Design Explorer adapter and HTTP integration checks use Compact and independent profiles.

The shared service owns definition validation. These tests verify transport,
scoped availability, graph meaning, nested display labels, and independence
from corpus configuration and the former Concept Register parser.
"""

from dataclasses import replace
import errno
import json
from pathlib import Path
import subprocess
import sys

import pytest

from continuous_assurance.contract_validation.schemas import validate_payload
from continuous_assurance.semantic_areas import SemanticAreaCatalog
from continuous_assurance_design_explorer.definitions import build_semantic_area_catalog
from continuous_assurance_design_explorer.config import DesignExplorerConfig
from continuous_assurance_design_explorer.features.semantic_areas.graph import (
    build_definition_graph,
)
from design_explorer_test_support import REPO_ROOT, compact_config, running_server
from tests.integration.corpus_cli.profile_support import profile_inputs
from test_snapshot_store import compilation_inputs, repository


def test_graph_projects_registered_kinds_and_preserves_predicate_constraints(
    monkeypatch,
):
    config = compact_config()

    def reject_instance_read(*args, **kwargs):
        raise AssertionError("Reusable exploration must not discover problem instances")

    assert not hasattr(DesignExplorerConfig, "discover_problems")
    catalog = build_semantic_area_catalog(config)
    before = json.dumps(catalog)
    assert config.definition_catalog is config.definition_catalog
    graph = build_definition_graph(catalog)
    assert json.dumps(catalog) == before
    assert all("facet_kinds" not in area["definition"] for area in graph["areas"])
    assert all("predicates" not in area["definition"] for area in graph["areas"])
    assert all(area["definition"]["competency_questions"] for area in graph["areas"])
    assert graph["complete"]
    facets = [
        facet
        for area in catalog["areas"]
        for facet in area["definition"]["facet_kinds"]
    ]
    aspects = [aspect for facet in facets for aspect in facet["aspects"]]
    assert graph["stats"]["facet_kind_count"] == len(facets)
    assert graph["stats"]["aspect_kind_count"] == len(aspects)
    nodes = {node["id"]: node for node in graph["nodes"]}
    for aspect in aspects:
        assert nodes[aspect["id"]]["details"]["fields"] == aspect["fields"]
    assert {
        (edge["source_id"], edge["target_id"])
        for edge in graph["edges"] if edge["category"] == "area-dependency"
    } == {
        (area["id"], dependency["target"])
        for area in catalog["areas"]
        for dependency in area["definition"]["dependencies"]
    }
    assert {node["kind"] for node in graph["nodes"]} == {
        "semantic-area",
        "facet-kind",
        "aspect-kind",
    }
    node_ids = {node["id"] for node in graph["nodes"]}
    assert len(node_ids) == len(graph["nodes"])
    assert len({edge["id"] for edge in graph["edges"]}) == len(graph["edges"])
    assert all(
        edge["source_id"] in node_ids and edge["target_id"] in node_ids
        for edge in graph["edges"]
    )
    containment = next(
        e for e in graph["edges"] if e["predicate"] == "architecture:part-of-participant"
    )
    assert containment["category"] == "predicate-definition"
    assert containment["details"]["cycles"] == "forbidden"
    assert containment["source"]["repository"] == "repo:semantic-areas"
    assert {e["category"] for e in graph["edges"]} == {
        "definition-structure",
        "area-dependency",
        "predicate-definition",
    }


def test_http_definitions_share_one_capture_and_reject_a_different_release():
    config = compact_config()
    version = config.definition_catalog.describe("area:architecture")["version"]
    with running_server(config) as url:
        for query in (
            "",
            f"?area_id=area:architecture&version={version}",
            "?area_id=area:architecture&version=9.0.0",
            "?area_id=area:missing",
        ):
            with url.client.open("/api/semantic-areas/definitions" + query) as response:
                payload = json.load(response)
            assert (
                validate_payload(REPO_ROOT, "semantic-area-definitions", payload) == []
            )
            rejected = "9.0.0" in query or "missing" in query
            assert payload["complete"] is not rejected
            assert bool(payload["definitions"]) is not rejected
            assert payload["inputs"]["repositories"] == [
                {"id": "repo:semantic-areas", "source": "local-files"}
            ]
        for path in (
            "/semantic-areas/area:architecture/",
            "/semantic-areas/area%3Aarchitecture/",
            "/semantic-areas/area:subsystem-interfaces/",
            "/semantic-areas/area:subsystem-design/",
            "/semantic-areas/area:verification/",
        ):
            with url.client.open(path) as response:
                assert response.status == 200


def test_bad_definition_does_not_hide_usable_sibling_and_review_stays_valid(monkeypatch):
    config = compact_config()
    captured = config.definition_catalog.sources
    files = tuple(
        (
            replace(file, content=b"\xff")
            if file.source.path == "architecture/semantic-model.md"
            else file
        )
        for file in captured.files
    )
    broken = SemanticAreaCatalog.from_captured(
        captured.areas, files, tooling_root=REPO_ROOT
    )
    monkeypatch.setattr(DesignExplorerConfig, "definition_catalog", property(lambda self: broken))
    catalog = build_semantic_area_catalog(config)
    assert {a["id"] for a in catalog["areas"] if a["available"]} == {
        "area:domain"
    }
    assert all(a["diagnostics"] for a in catalog["areas"] if not a["available"])
    graph = build_definition_graph(catalog)
    assert {node["area_id"] for node in graph["nodes"]} == {"area:domain"}
    with running_server(config) as url:
        with url.client.open("/api/semantic-model/review-document") as response:
            review = json.load(response)
        assert review["diagnostics"]
        assert review["graph"]["nodes"]


def test_active_composition_does_not_import_the_concept_register_parser():
    script = """import sys
from continuous_assurance_design_explorer import server
from continuous_assurance.semantic_areas import SemanticAreaCatalog
assert not any(name.endswith("register_parser") for name in sys.modules)
"""
    result = subprocess.run(
        [sys.executable, "-c", script],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_http_version_requires_an_area_identity():
    from urllib.error import HTTPError
    import pytest

    with running_server() as url:
        with pytest.raises(HTTPError) as caught:
            url.client.open("/api/semantic-areas/definitions?version=0.5.0")
        assert caught.value.code == 400
        assert "area_id" in caught.value.read().decode()


def test_definition_acquisition_failure_is_retained_until_restart(monkeypatch):
    config = compact_config()
    import os
    from continuous_assurance.repository_files import LocalFiles
    original = os.fdopen
    faulted = False
    target = REPO_ROOT / "modelers/compact/semantic-areas/architecture/semantic-model.md"

    def opened(descriptor, *args, **kwargs):
        nonlocal faulted
        if not faulted and os.path.samestat(os.fstat(descriptor), target.stat()):
            faulted = True
            os.close(descriptor)
            raise OSError(errno.EMFILE, "Too many open files")
        return original(descriptor, *args, **kwargs)

    monkeypatch.setattr(os, "fdopen", opened)
    with running_server(config) as url:
        with url.client.open("/api/design-explorer/semantic-areas") as response:
            first = json.load(response)
        assert faulted
        architecture = next(area for area in first["areas"] if area["id"] == "area:architecture")
        assert not architecture["available"]
        assert any(d["code"] == "corpus.source-unavailable" for d in architecture["diagnostics"])
        with url.client.open("/api/semantic-areas/definitions") as response:
            retained = json.load(response)
        assert not retained["complete"]
        assert any(d["code"] == "corpus.source-unavailable" for d in retained["diagnostics"])
        restarted = compact_config().definition_catalog.to_dict()
        assert restarted["complete"] and not restarted["diagnostics"]
        catalog = config.definition_catalog

        def unexpected_read(reader, path):
            raise AssertionError(f"A prepared catalog must not reread {path}")

        monkeypatch.setattr(LocalFiles, "read", unexpected_read)
        assert config.definition_catalog is catalog


@pytest.mark.parametrize("inventory", [False, True])
def test_alternate_set_drives_standalone_navigation_without_inventory_selection(tmp_path, inventory):
    import shutil

    selected = tmp_path / "selected"
    shutil.copytree(REPO_ROOT / "modelers/compact/semantic-areas/domain", selected / "renamed-package")
    shutil.copy2(REPO_ROOT / "modelers/compact/semantic-areas/shared-fields.profile.md", selected)
    config = replace(compact_config(), area_root=selected)
    if not inventory:
        config = replace(config, semantic_sources=())
    catalog = build_semantic_area_catalog(config)
    assert catalog["complete"]
    assert [area["id"] for area in catalog["areas"]] == ["area:domain"]
    assert catalog["areas"][0]["manifest"] == {
        "repository": "repo:semantic-areas", "path": "renamed-package/manifest.yaml"
    }
    graphs = config.explanation_graphs.catalog("area:domain")
    assert any(graph["id"] == "domain-concepts" for graph in graphs["graphs"])
    with running_server(config) as url:
        with url.client.open(catalog["areas"][0]["href"]) as response:
            assert response.status == 200


@pytest.mark.parametrize("fault", ["manifest", "model"])
def test_unusable_alternate_package_keeps_diagnostics_without_inventing_sources(tmp_path, fault):
    import shutil

    selected = tmp_path / "selected"
    package = selected / "renamed-package"
    shutil.copytree(REPO_ROOT / "modelers/compact/semantic-areas/domain", package)
    shutil.copy2(REPO_ROOT / "modelers/compact/semantic-areas/shared-fields.profile.md", selected)
    missing = "manifest.yaml" if fault == "manifest" else "semantic-model.md"
    (package / missing).unlink()
    config = replace(compact_config(), area_root=selected)
    catalog = build_semantic_area_catalog(config)
    assert not catalog["complete"] and catalog["diagnostics"]
    assert any(d.get("location", {}).get("path") == f"renamed-package/{missing}"
               for d in catalog["diagnostics"])
    if fault == "manifest":
        # Navigation preferences cannot supply an identity for an unreadable package.
        assert catalog["areas"] == []
    else:
        area, = catalog["areas"]
        assert area["id"] == "area:domain" and not area["available"]
        assert area["source"] is None and area["diagnostics"]
        assert area["manifest"]["path"] == "renamed-package/manifest.yaml"


def test_definition_graph_preserves_every_permitted_endpoint_combination():
    config = compact_config()
    catalog = build_semantic_area_catalog(config)
    area = next(a for a in catalog['areas'] if a['id'] == 'area:architecture')
    predicate = next(p for p in area['definition']['predicates'] if p['id'] == 'architecture:part-of-participant')
    predicate['source_kinds'] = ['architecture:system-context:system-boundary-and-context', 'architecture:runtime-units:execution-context']
    predicate['target_kinds'] = ['architecture:architectural-participants:role-and-scope', 'architecture:system-context:system-boundary-and-context']
    graph = build_definition_graph(catalog)
    edges = [e for e in graph['edges'] if e['predicate'] == predicate['id']]
    assert len(edges) == 4
    assert len({e['id'] for e in edges}) == 4
    assert {(e['source_id'], e['target_id']) for e in edges} == {
        (source, target) for source in predicate['source_kinds'] for target in predicate['target_kinds']
    }
    assert all(e['details'] == predicate and e['category'] == 'predicate-definition' for e in edges)


def test_definition_display_labels_preserve_the_authored_exchange():
    config = compact_config()
    original = config.definition_catalog.definition_data("area:architecture")[0]
    catalog = build_semantic_area_catalog(config)
    graph = build_definition_graph(catalog)
    aspects = {node["id"]: node for node in graph["nodes"] if node["kind"] == "aspect-kind"}
    participant = aspects["architecture:architectural-participants:role-and-scope"]
    assert participant["label"] == "Role and scope"
    fields = {field["name"]: field for field in participant["details"]["fields"]}
    assert fields["implementation-mapping"]["label"] == "Implementation mapping"
    assert fields["role"]["label"] == "Role"
    assert fields["scope"]["label"] == "Scope"
    purpose = aspects["domain:purpose-and-scope:purpose-and-context"]
    assert purpose["label"] == "Purpose and context"
    assert purpose["details"]["fields"][1]["label"] == "Scope and exclusions"
    assert aspects["verification:tests:verification-approach"]["label"] == "Verification approach"
    assert config.definition_catalog.definition_data("area:architecture")[0] == original
    authored = next(facet for facet in original["facet_kinds"] if facet["id"].endswith(":architectural-participants"))
    assert authored["aspects"][0]["label"] == "role-and-scope"
    authored_fields = {field["name"]: field["label"] for field in authored["aspects"][0]["fields"]}
    assert authored_fields["implementation-mapping"] == "implementation-mapping"


def test_nested_definition_labels_preserve_names_locations_and_authored_exchange(profile_inputs):
    template = profile_inputs.tooling / "modelers/compact/semantic-areas/architecture/representation-profile/subsystem-record.template.md"
    text = template.read_text()
    for before, after in (
        ("### Details", "### details"),
        ("#### Failure And Recovery", "#### failure-and-recovery"),
        ("##### Retry Policy", "##### retry-policy"),
        ("###### Enabled", "###### enabled"),
        ("#### Check Results", "#### check-results"),
        ("Column.label.Type", "Column.check-label.Type"),
        ("| Label |", "| check-label |"),
    ):
        assert before in text
        text = text.replace(before, after)
    template.write_text(text)
    config = replace(compact_config(), repo_root=profile_inputs.tooling,
                     area_root=profile_inputs.tooling / "modelers/compact/semantic-areas")
    original = config.definition_catalog.definition_data("area:architecture")[0]
    catalog = build_semantic_area_catalog(config)
    assert catalog["complete"], catalog["diagnostics"]
    displayed = next(a["definition"] for a in catalog["areas"] if a["id"] == "area:architecture")

    def details(definition):
        aspect = next(a for f in definition["facet_kinds"] for a in f["aspects"]
                      if a["id"] == "architecture:subsystem:boundary")
        return next(field for field in aspect["fields"] if field["name"] == "details")

    shown, authored = details(displayed), details(original)
    for field, source, expected in (
        (shown, authored, "Details"),
        (shown["fields"][0], authored["fields"][0], "Failure and recovery"),
        (shown["fields"][0]["fields"][0], authored["fields"][0]["fields"][0], "Retry policy"),
        (shown["fields"][1], authored["fields"][1], "Check results"),
        (shown["fields"][1]["columns"][0], authored["fields"][1]["columns"][0], "Check label"),
    ):
        assert field["label"] == expected
        assert field["name"] == source["name"]
        assert field["location"] == source["location"]
    assert config.definition_catalog.definition_data("area:architecture")[0] == original
