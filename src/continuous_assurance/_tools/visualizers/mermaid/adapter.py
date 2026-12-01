"""Shared adapter for caller-owned Mermaid sources and rendered SVG."""

from __future__ import annotations

import hashlib
from typing import Any

from .kinds import (
    diagram_is_interactive,
    diagram_is_mindmap,
    diagram_is_state,
    diagram_reports_regions,
)
from .errors import MermaidRenderError
from .svg_adapter import (
    adapt_render_only_svg,
    adapt_rendered_svg,
)


def adapt_diagram(
    *,
    source: str,
    rendered_svg: str,
    repo_path: str,
    label: str,
    kind: str,
) -> dict[str, Any]:
    interactive = diagram_is_interactive(kind)
    try:
        rendered = adapt_rendered_svg(
            rendered_svg,
            source=source,
            repo_path=repo_path,
            kind=kind,
        )
        if interactive:
            _validate_interactive_graph(kind, rendered["graph"])
    except MermaidRenderError:
        if not (
            diagram_is_state(kind)
            or diagram_is_mindmap(kind)
        ):
            raise
        rendered = adapt_render_only_svg(
            rendered_svg,
            source=source,
            repo_path=repo_path,
        )
        interactive = False
    return {
        "path": repo_path,
        "label": label,
        "kind": kind,
        "interactive": interactive,
        "capabilities": {
            "regions": diagram_reports_regions(kind),
        },
        "digest": hashlib.sha256(source.encode("utf-8")).hexdigest(),
        **rendered,
    }


def _validate_interactive_graph(kind: str, graph: dict[str, Any]) -> None:
    nodes = graph.get("nodes", [])
    edges = graph.get("edges", [])
    if not nodes:
        raise MermaidRenderError(
            f"Interactive Mermaid {kind} produced an empty node model"
        )
    node_ids = [node.get("id") for node in nodes]
    edge_ids = [edge.get("id") for edge in edges]
    if any(not node_id for node_id in node_ids):
        raise MermaidRenderError(
            f"Interactive Mermaid {kind} produced a missing node identity"
        )
    if len(set(node_ids)) != len(node_ids):
        raise MermaidRenderError(
            f"Interactive Mermaid {kind} produced duplicate node identities"
        )
    if any(not edge_id for edge_id in edge_ids):
        raise MermaidRenderError(
            f"Interactive Mermaid {kind} produced a missing edge identity"
        )
    if len(set(edge_ids)) != len(edge_ids):
        raise MermaidRenderError(
            f"Interactive Mermaid {kind} produced duplicate edge identities"
        )
    known_nodes = set(node_ids)
    if any(
        edge.get("source") not in known_nodes
        or edge.get("target") not in known_nodes
        for edge in edges
    ):
        raise MermaidRenderError(
            f"Interactive Mermaid {kind} produced an edge with an unavailable endpoint"
        )
