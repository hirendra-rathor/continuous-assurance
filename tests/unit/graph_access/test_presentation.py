"""Graph Access presentation units verify labels and degraded scope descriptions.

Synthetic records exercise the projection boundary and real exchange schemas;
compiler qualification and real policy availability remain integration tests.
"""

from pathlib import Path
from types import SimpleNamespace

import pytest

from continuous_assurance.contract_validation.schemas import validate_payload
from continuous_assurance.diagnostics import diagnostic
from continuous_assurance.graph_access.index import GraphIndex
from continuous_assurance.graph_access.presentation import describe_snapshot, node_summary


REPOSITORY = Path(__file__).resolve().parents[3]


@pytest.mark.parametrize("title,expected", [
    ("Named repository", "Named repository"), ("", "repo:example"),
    (None, "repo:example"), (True, "repo:example"),
    ({"target": "repo:other"}, "repo:example"), (["one", "two"], "repo:example"),
])
def test_summary_labels_only_use_string_titles(title, expected):
    node = {"id": "repo:example", "node_kind": "repository", "content": {"title": title},
            "location": {"repository": "repo:corpus", "path": "corpus-context.yaml",
                         "span": {"start": {"line": 1, "column": 1},
                                  "end": {"line": 2, "column": 1}}}}
    summary = node_summary(node)
    assert summary["label"] == expected
    assert validate_payload(REPOSITORY, "graph-result", summary, definition="nodeSummary") == []
    assert node["content"]["title"] == title
    # Authored headings still take precedence over every profile title type.
    node["heading"] = {"text": "Authored heading"}
    assert node_summary(node)["label"] == "Authored heading"
    node.pop("heading")
    node["content"].clear()
    assert node_summary(node)["label"] == node["id"]


@pytest.mark.parametrize("content", [None, {}, {"system": "model:system"},
                                      {"semantic_area": "area:example"}])
def test_description_preserves_reasons_when_unavailable_declarations_lack_axes(content):
    valid = {"system": "model:system", "semantic_area": "area:example"}
    scopes = [{"perspective": "perspective:available", "available": True, "dependencies": [],
               "blocked_dependencies": [], "diagnostics": []},
              {"perspective": "perspective:unavailable", "available": False, "dependencies": [],
               "blocked_dependencies": [], "diagnostics": [diagnostic(
                   "corpus.context-invalid", "Perspective declaration is incomplete.")]}]
    nodes = [{"id": "perspective:available", "node_kind": "perspective", "content": valid},
             {"id": "model:system", "node_kind": "modeled-system",
              "content": {"repositories": ["repo:source"]}}]
    if content is not None:
        nodes.append({"id": "perspective:unavailable", "node_kind": "perspective", "content": content})
    snapshot = SimpleNamespace(id="11111111-1111-1111-1111-111111111111",
        build_id="22222222-2222-2222-2222-222222222222", availability=scopes,
        inputs={"repositories": [{"id": "repo:corpus", "source": "local-files"}],
                "areas": [{"id": "area:example", "version": "0.1.0"}]},
        graph={"nodes": nodes, "claims": [], "structural_edges": [],
               "content_references": [], "registries": []})
    index = GraphIndex(snapshot)
    description = describe_snapshot(snapshot, index)
    assert validate_payload(REPOSITORY, "snapshot-description", description) == []
    available, unavailable = description["perspectives"]
    assert unavailable == scopes[1]
    assert available == {**scopes[0], "system": "model:system", "area": "area:example",
                         "repositories": ["repo:source"]}
    assert index.require_node("perspective:available")["content"] == valid
