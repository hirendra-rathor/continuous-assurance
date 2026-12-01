"""Build source and graph fixtures from maintained Semantic Area templates.

Repository package tests use real declarations, template bindings, and populated
example text to check the shared parser and policy interface.
"""

from copy import deepcopy
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit

from continuous_assurance.contract_validation.repository.area_documents import (
    _identity,
    _table,
    authored_template_targets,
    decode_template,
    local_source,
    load_profile_sources,
    project_model_definitions,
)
from continuous_assurance.repository_files import TOOLING_REPOSITORY
from continuous_assurance.source_layouts import load_layout, select_layout
from continuous_assurance.source_models import CapturedFile, FileSelection
from tools.yaml_loader import load_yaml


def selected_profile_sources(repository: Path, package: Path, manifest: dict) -> dict:
    """Capture test inputs with the layout selected by the real package entry point."""
    path = package / "manifest.yaml"
    entrypoint = CapturedFile(
        FileSelection(TOOLING_REPOSITORY, path.relative_to(repository).as_posix()), path.read_bytes(),
    )
    layout = select_layout(repository, entrypoint)
    return {"layout": layout, **load_profile_sources(repository, package, manifest)}


def profile_template_kinds(repository: Path, package: Path, manifest: dict) -> dict:
    # The profile is the template-to-kind authority, including supporting layouts.
    profile = local_source(repository, package / manifest["profile"]["path"])[
        "documents"
    ][0]
    table, rows = _table(
        profile, "Facet Templates", ("Facet kind", "Template", "Authoring structure")
    )
    template_kinds = {}
    for row, fact in zip(rows, table["rows"], strict=True):
        link = next(
            f
            for f in profile["facts"]
            if f["kind"] == "link" and f["span"] == fact["cells"][1]["span"]
        )
        path = (package / manifest["profile"]["path"]).parent / unquote(
            urlsplit(link["target"]).path
        )
        template_kinds[path.resolve()] = _identity(row[0])
    return template_kinds


def populated_profile_templates(repository: Path, package: Path, manifest: dict):
    """Yield each bound template, its optional Facet kind, and example text."""
    template_kinds = profile_template_kinds(repository, package, manifest)
    for binding in manifest["templates"]:
        path = package / binding["path"]
        text = re.sub(r"\{\{[a-z_]+\}\}", "example", path.read_text(encoding="utf-8"))
        yield path, template_kinds.get(path.resolve()), text


def template_fixture(repository: Path, package: Path) -> dict:
    corpus_layout = load_layout(repository, repository / "contracts/continuous-assurance/corpus-layout-release-resources.yaml")
    manifest = load_yaml(package / "manifest.yaml")
    area = manifest["id"].removeprefix("area:")
    profile_sources = selected_profile_sources(repository, package, manifest)
    definitions, errors = project_model_definitions(
        repository,
        local_source(repository, package / manifest["model"]["path"]),
        manifest["id"],
        version=manifest["version"],
        **profile_sources,
    )
    assert errors == []
    template_kinds = profile_template_kinds(repository, package, manifest)
    companion_templates = [
        (document, template_kinds[(repository / path).resolve()])
        for path, document in profile_sources["templates"].items()
        if (repository / path).resolve() in template_kinds
    ]
    authored_targets = authored_template_targets(definitions.model, companion_templates, corpus_layout=corpus_layout)
    nodes, documents, inputs = [], [], None
    for path, kind, text in populated_profile_templates(repository, package, manifest):
        source_path = (
            repository / (kind.replace(":", "/") + "/example.md") if kind else path
        )
        source = local_source(repository, source_path, text=text)
        assert source["complete"]
        inputs = inputs or deepcopy(source["inputs"])
        documents.extend(source["documents"])
        if kind is None:
            continue
        declarations, errors = decode_template(
            source["documents"][0], definitions, kind,
            authored_targets=authored_targets,
            corpus_layout=corpus_layout,
        )
        assert errors == [], path
        for located in declarations:
            value = deepcopy(located.value)
            form = value.pop("form")
            if form == "relationship":
                continue
            nodes.append(
                {
                    **value,
                    "node_kind": value.get("node_kind", form),
                    "location": located.location,
                }
            )
    assert (
        nodes and inputs is not None
    ), f"{package}: templates must supply corpus declarations."
    inputs["files"] = [document["source"] for document in documents]
    context_location = {**nodes[0]["location"], "path": "fixture-context.md"}
    nodes.append(
        {
            "id": f"example:{area}",
            "node_kind": "perspective",
            "content": {
                "title": area,
                "system": "example:system",
                "semantic_area": manifest["id"],
                "version": manifest["version"],
                "depends_on": [],
            },
            "location": context_location,
        }
    )
    graph = {
        "schema": "https://hirendra-rathor.github.io/continuous-assurance/schema/graph-facts",
        "inputs": inputs,
        "complete": True,
        "nodes": nodes,
        "claims": [],
        "content_references": [],
        "structural_edges": [],
        "registries": list(definitions.records),
    }
    source = {
        "schema": "https://hirendra-rathor.github.io/continuous-assurance/schema/source-facts",
        "inputs": inputs,
        "complete": True,
        "documents": documents,
    }
    legacy_source = deepcopy(source)
    # The parser supplies valid source facts for an unsupported declaration.
    document = legacy_source["documents"][0]
    text = document["text"] + "\n```corpus\nform: aspect\nencoding: table\n```\n"
    legacy_source["documents"][0] = local_source(
        repository, repository / document["source"]["path"], text=text
    )["documents"][0]
    return {"graph": graph, "source": source, "legacy_source": legacy_source}
