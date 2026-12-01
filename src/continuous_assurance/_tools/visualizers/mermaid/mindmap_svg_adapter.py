"""Fail-closed normalization for Mermaid ``mindmap`` SVG output."""

from __future__ import annotations

from collections import deque
import re
from typing import Any
import xml.etree.ElementTree as ET

from .errors import MermaidRenderError
from .svg_dom import (
    class_tokens as _class_tokens,
    descendant_with_class as _descendant_with_class,
    element_text as _element_text,
    local_name as _local_name,
    translation as _translation,
)


_EDGE_ID = re.compile(r"^edge_(\d+)_(\d+)$")


def mindmap_graph(
    root: ET.Element,
    root_id: str,
    source: str,
) -> dict[str, Any]:
    """Derive topic and parent-child handles from Mermaid's verified SVG."""

    if not root_id:
        raise MermaidRenderError(
            "Mermaid mind map SVG has no stable root identity"
        )
    if (
        "mindmapDiagram" not in _class_tokens(root)
        or root.get("aria-roledescription", "") != "mindmap"
    ):
        raise MermaidRenderError(
            "Mermaid output does not satisfy the mind map SVG contract"
        )

    source_lines = _source_node_lines(source)
    nodes_by_ordinal = _mindmap_nodes(root, root_id, source_lines)
    edges = _mindmap_edges(root, root_id, nodes_by_ordinal)
    nodes = [nodes_by_ordinal[ordinal] for ordinal in sorted(nodes_by_ordinal)]
    _annotate_hierarchy(nodes, edges)
    return {
        "nodes": nodes,
        "edges": edges,
        "groups": [],
        "annotations": [],
        "focus_policy": "hierarchy",
    }


def _mindmap_nodes(
    root: ET.Element,
    root_id: str,
    source_lines: list[int],
) -> dict[int, dict[str, Any]]:
    identity = re.compile(rf"^{re.escape(root_id)}-node_(\d+)$")
    nodes: dict[int, dict[str, Any]] = {}
    for element in root.iter():
        classes = _class_tokens(element)
        if (
            _local_name(element.tag) != "g"
            or "node" not in classes
            or "mindmap-node" not in classes
        ):
            continue
        dom_id = element.get("id", "")
        match = identity.match(dom_id)
        if not match:
            raise MermaidRenderError(
                f"Mermaid mind map topic has unsupported identity {dom_id!r}"
            )
        ordinal = int(match.group(1))
        if ordinal in nodes:
            raise MermaidRenderError(
                f"Mermaid mind map repeats topic ordinal {ordinal}"
            )
        point = _translation(element.get("transform", ""))
        if point is None:
            raise MermaidRenderError(
                f"Mermaid mind map topic {ordinal} has no translated position"
            )
        label_element = _descendant_with_class(element, "nodeLabel")
        label = _element_text(label_element)
        if not label:
            raise MermaidRenderError(
                f"Mermaid mind map topic {ordinal} has no rendered label"
            )
        # Mermaid 11 repeats a topic group's id on its background path. Remove
        # the redundant descendant id so the browser can address the group
        # without an ambiguous document identity.
        for descendant in element.iter():
            if descendant is not element and descendant.get("id") == dom_id:
                del descendant.attrib["id"]
        nodes[ordinal] = {
            "id": f"mindmap-node-{ordinal}",
            "dom_id": dom_id,
            "label": label,
            "point": point,
            "ordinal": ordinal,
            "is_root": "section-root" in classes,
        }

    if not nodes:
        raise MermaidRenderError("Mermaid mind map SVG contains no topics")
    expected_ordinals = list(range(len(nodes)))
    if sorted(nodes) != expected_ordinals:
        raise MermaidRenderError(
            "Mermaid mind map topic ordinals are not contiguous"
        )
    if len(source_lines) != len(nodes):
        raise MermaidRenderError(
            "Mermaid mind map source topics do not match rendered topics"
        )
    for ordinal, line in enumerate(source_lines):
        nodes[ordinal]["source_line"] = line
    return nodes


def _mindmap_edges(
    root: ET.Element,
    root_id: str,
    nodes: dict[int, dict[str, Any]],
) -> list[dict[str, Any]]:
    edges: list[dict[str, Any]] = []
    seen: set[str] = set()
    for element in root.iter():
        if (
            _local_name(element.tag) != "path"
            or "edge" not in _class_tokens(element)
            or element.get("data-edge") != "true"
        ):
            continue
        render_id = element.get("data-id", "")
        match = _EDGE_ID.match(render_id)
        if not match:
            raise MermaidRenderError(
                f"Mermaid mind map branch has unsupported identity {render_id!r}"
            )
        if render_id in seen:
            raise MermaidRenderError(
                f"Mermaid mind map repeats branch identity {render_id!r}"
            )
        source_ordinal, target_ordinal = map(int, match.groups())
        if source_ordinal not in nodes or target_ordinal not in nodes:
            raise MermaidRenderError(
                f"Mermaid mind map branch {render_id!r} has an unavailable endpoint"
            )
        dom_id = element.get("id", "")
        if dom_id != f"{root_id}-{render_id}":
            raise MermaidRenderError(
                f"Mermaid mind map branch {render_id!r} has no stable DOM identity"
            )
        source_id = nodes[source_ordinal]["id"]
        target_id = nodes[target_ordinal]["id"]
        edges.append(
            {
                "id": f"mindmap-edge-{source_ordinal}-{target_ordinal}",
                "dom_id": dom_id,
                "render_id": render_id,
                "source": source_id,
                "target": target_id,
                "label": "",
                "direction": "forward",
                "show_source_dot": False,
                "source_line": nodes[target_ordinal]["source_line"],
            }
        )
        seen.add(render_id)
    return edges


def _annotate_hierarchy(
    nodes: list[dict[str, Any]],
    edges: list[dict[str, Any]],
) -> None:
    by_id = {node["id"]: node for node in nodes}
    roots = [node for node in nodes if node["is_root"]]
    if len(roots) != 1:
        raise MermaidRenderError(
            "Mermaid mind map must expose exactly one rendered root topic"
        )
    if len(edges) != len(nodes) - 1:
        raise MermaidRenderError(
            "Mermaid mind map branches do not form a tree"
        )

    parents: dict[str, str] = {}
    children = {node_id: [] for node_id in by_id}
    edge_by_child: dict[str, dict[str, Any]] = {}
    for edge in edges:
        child = edge["target"]
        if child in parents:
            raise MermaidRenderError(
                f"Mermaid mind map topic {child!r} has more than one parent"
            )
        parents[child] = edge["source"]
        children[edge["source"]].append(child)
        edge_by_child[child] = edge

    root_id = roots[0]["id"]
    if root_id in parents or any(
        node_id != root_id and node_id not in parents for node_id in by_id
    ):
        raise MermaidRenderError(
            "Mermaid mind map root and parent relationships are inconsistent"
        )

    depths = {root_id: 0}
    queue = deque([root_id])
    while queue:
        parent = queue.popleft()
        for child in children[parent]:
            if child in depths:
                raise MermaidRenderError("Mermaid mind map contains a cycle")
            depths[child] = depths[parent] + 1
            edge_by_child[child]["depth"] = depths[child]
            queue.append(child)
    if len(depths) != len(nodes):
        raise MermaidRenderError("Mermaid mind map contains disconnected topics")

    for node in nodes:
        node_id = node["id"]
        child_ids = children[node_id]
        node["parent_id"] = parents.get(node_id)
        node["child_ids"] = child_ids
        node["depth"] = depths[node_id]
        node["kind"] = (
            "root" if node_id == root_id else "branch" if child_ids else "leaf"
        )


def _source_node_lines(source: str) -> list[int]:
    lines: list[int] = []
    found_directive = False
    in_markdown_string = False
    for number, line in enumerate(source.splitlines(), start=1):
        stripped = line.strip()
        if in_markdown_string:
            if '`"' in line:
                in_markdown_string = False
            continue
        if not stripped or stripped.startswith("%%"):
            continue
        if not found_directive:
            if re.match(r"^mindmap\b", stripped, re.IGNORECASE):
                found_directive = True
            continue
        if stripped.startswith(":::") or stripped.startswith("::icon("):
            continue
        lines.append(number)
        markdown_start = line.find('"`')
        if markdown_start >= 0 and line.find('`"', markdown_start + 2) < 0:
            in_markdown_string = True
    if not found_directive:
        raise MermaidRenderError("Mermaid mind map source has no directive")
    if in_markdown_string:
        raise MermaidRenderError(
            "Mermaid mind map source has an unterminated markdown string"
        )
    return lines
