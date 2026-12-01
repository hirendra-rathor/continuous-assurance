"""Mermaid CLI rendering and fail-closed flowchart SVG normalization."""

from __future__ import annotations

import re
from typing import Any
import xml.etree.ElementTree as ET

from .kinds import diagram_is_mindmap, diagram_is_state
from .errors import MermaidRenderError
from .renderer import render_mermaid_source as render_mermaid_source
from .svg_sanitizer import sanitize_svg
from .mindmap_svg_adapter import mindmap_graph
from .state_svg_adapter import state_diagram_graph
from .svg_dom import (
    class_tokens as _class_tokens,
    descendant_with_class as _descendant_with_class,
    element_text as _element_text,
    local_name as _local_name,
    translation as _translation,
)


SVG_NAMESPACE = "http://www.w3.org/2000/svg"
XLINK_NAMESPACE = "http://www.w3.org/1999/xlink"
_NODE_DOM_ID = re.compile(r"-flowchart-(.+)-(\d+)$")
_EDGE_DOM_ID = re.compile(r"^L_(.+)_(\d+)$")


def adapt_rendered_svg(
    svg: str,
    *,
    source: str,
    repo_path: str,
    kind: str,
) -> dict[str, Any]:
    return _adapt_rendered_svg(
        svg,
        source=source,
        repo_path=repo_path,
        kind=kind,
    )


def adapt_render_only_svg(
    svg: str,
    *,
    source: str,
    repo_path: str,
) -> dict[str, Any]:
    """Sanitize Mermaid SVG without deriving interactive graph handles."""

    return _adapt_rendered_svg(
        svg,
        source=source,
        repo_path=repo_path,
        kind=None,
    )


def _adapt_rendered_svg(
    svg: str,
    *,
    source: str,
    repo_path: str,
    kind: str | None,
) -> dict[str, Any]:
    try:
        root = ET.fromstring(svg)
    except ET.ParseError as exc:
        raise MermaidRenderError("Mermaid returned malformed SVG") from exc
    if _local_name(root.tag) != "svg":
        raise MermaidRenderError("Mermaid output root is not SVG")
    sanitize_svg(root)
    view_box = _view_box(root)
    root_id = root.get("id", "")
    if kind in {"flowchart", "graph"}:
        _normalize_linked_nodes(root)
        if not root_id:
            raise MermaidRenderError(
                "Mermaid flowchart SVG has no stable root identity"
            )
        role = root.get("aria-roledescription", "")
        if "flowchart" not in _class_tokens(root) or not role.startswith(
            "flowchart"
        ):
            raise MermaidRenderError(
                "Mermaid output does not satisfy the flowchart SVG contract"
            )
        graph = _flowchart_graph(root, root_id, source)
    elif kind is not None and diagram_is_state(kind):
        graph = state_diagram_graph(root, root_id, source)
    elif kind is not None and diagram_is_mindmap(kind):
        graph = mindmap_graph(root, root_id, source)
    else:
        graph = {"nodes": [], "edges": [], "groups": [], "annotations": []}
    ET.register_namespace("", SVG_NAMESPACE)
    ET.register_namespace("xlink", XLINK_NAMESPACE)
    return {
        "svg": ET.tostring(root, encoding="unicode"),
        "root_id": root_id,
        "view_box": view_box,
        "graph": graph,
        "source": {"path": repo_path},
    }


def _normalize_linked_nodes(root: ET.Element) -> None:
    """Put linked flowchart positions on the node that the canvas moves.

    Mermaid places a clickable node inside a translated anchor. Transfer that
    translation to its single node so lookup, focus, and dragging use the same
    coordinates as ordinary nodes. Navigation is supplied by the caller after
    the SVG sanitizer removes authored destinations.
    """
    for anchor in root.iter():
        if _local_name(anchor.tag) != "a" or not anchor.get("transform"):
            continue
        nodes = [child for child in anchor if "node" in _class_tokens(child)]
        translation = _translation(anchor.get("transform", ""), single=True)
        if len(nodes) != 1 or translation is None:
            raise MermaidRenderError("Mermaid node link must wrap one node with a translated position")
        node = nodes[0]
        own = _translation(node.get("transform", ""), single=True) if node.get("transform") else {"x": 0, "y": 0}
        if own is None:
            raise MermaidRenderError("Mermaid linked node has an unsupported transform")
        node.set("transform", f"translate({translation['x'] + own['x']}, {translation['y'] + own['y']})")
        del anchor.attrib["transform"]


def _flowchart_graph(
    root: ET.Element,
    root_id: str,
    source: str,
) -> dict[str, list[dict[str, Any]]]:
    nodes = _nodes(root, source)
    if not nodes:
        raise MermaidRenderError("Mermaid flowchart SVG contains no nodes")
    node_ids = {node["id"] for node in nodes}
    edges = _edges(root, node_ids, source)
    groups = _groups(root, root_id, nodes, source)
    return {
        "nodes": nodes,
        "edges": edges,
        "groups": groups,
        "annotations": [],
    }


def _nodes(root: ET.Element, source: str) -> list[dict[str, Any]]:
    nodes: list[dict[str, Any]] = []
    seen: set[str] = set()
    for element in root.iter():
        if "node" not in _class_tokens(element):
            continue
        dom_id = element.get("id", "")
        match = _NODE_DOM_ID.search(dom_id)
        if not match:
            raise MermaidRenderError(
                f"Mermaid SVG node has unsupported identity {dom_id!r}"
            )
        node_id = match.group(1)
        if node_id in seen:
            raise MermaidRenderError(
                f"Mermaid SVG repeats node identity {node_id!r}"
            )
        point = _translation(element.get("transform", ""))
        if point is None:
            raise MermaidRenderError(
                f"Mermaid SVG node {node_id!r} has no translated position"
            )
        label_element = _descendant_with_class(element, "nodeLabel")
        label = _element_text(label_element) if label_element is not None else node_id
        nodes.append(
            {
                "id": node_id,
                "dom_id": dom_id,
                "label": label or node_id,
                "point": point,
                "source_line": _node_source_line(source, node_id),
            }
        )
        seen.add(node_id)
    return nodes


def _edges(
    root: ET.Element,
    node_ids: set[str],
    source: str,
) -> list[dict[str, Any]]:
    labels = {
        element.get("data-id", ""): _element_text(element)
        for element in root.iter()
        if "label" in _class_tokens(element) and element.get("data-id")
    }
    edges: list[dict[str, Any]] = []
    node_lengths = {len(node_id) for node_id in node_ids}
    for element in root.iter():
        if "flowchart-link" not in _class_tokens(element):
            continue
        render_id = element.get("data-id", "")
        dom_id = element.get("id", "")
        source_id, target_id = _edge_endpoints(render_id, node_ids, node_lengths)
        marker_start = bool(element.get("marker-start"))
        marker_end = bool(element.get("marker-end"))
        if marker_start and marker_end:
            direction = "both"
        elif marker_start:
            direction = "reverse"
        elif marker_end:
            direction = "forward"
        else:
            direction = "undirected"
        edges.append(
            {
                "id": render_id,
                "dom_id": dom_id,
                "render_id": render_id,
                "source": source_id,
                "target": target_id,
                "label": labels.get(render_id, ""),
                "direction": direction,
                "source_line": _edge_source_line(
                    source,
                    source_id,
                    target_id,
                ),
            }
        )
    return edges


def _groups(
    root: ET.Element,
    root_id: str,
    nodes: list[dict[str, Any]],
    source: str,
) -> list[dict[str, Any]]:
    groups: list[dict[str, Any]] = []
    prefix = f"{root_id}-" if root_id else ""
    for element in root.iter():
        if "cluster" not in _class_tokens(element):
            continue
        dom_id = element.get("id", "")
        group_id = dom_id.removeprefix(prefix)
        rectangle = next(
            (
                child
                for child in element.iter()
                if _local_name(child.tag) == "rect"
            ),
            None,
        )
        if rectangle is None:
            raise MermaidRenderError(
                f"Mermaid SVG group {group_id!r} has no frame"
            )
        frame = {
            "x": _float_attribute(rectangle, "x"),
            "y": _float_attribute(rectangle, "y"),
            "width": _float_attribute(rectangle, "width"),
            "height": _float_attribute(rectangle, "height"),
        }
        label_element = _descendant_with_class(element, "cluster-label")
        member_ids = [
            node["id"]
            for node in nodes
            if _contains(frame, node["point"])
        ]
        groups.append(
            {
                "id": group_id,
                "dom_id": dom_id,
                "label": _element_text(label_element) or group_id,
                "node_ids": member_ids,
                "frame": frame,
                "source_line": _group_source_line(source, group_id),
            }
        )
    return groups


def _edge_endpoints(render_id: str, node_ids: set[str], node_lengths: set[int]) -> tuple[str, str]:
    match = _EDGE_DOM_ID.match(render_id)
    if not match:
        raise MermaidRenderError(
            f"Mermaid SVG edge has unsupported identity {render_id!r}"
        )
    encoded = match.group(1)
    matches = []
    for split, char in enumerate(encoded):
        if char != "_" or split not in node_lengths or len(encoded) - split - 1 not in node_lengths:
            continue
        left, right = encoded[:split], encoded[split + 1:]
        if left in node_ids and right in node_ids:
            matches.append((left, right))
            if len(matches) == 2:
                break
    if len(matches) != 1:
        raise MermaidRenderError(f"Mermaid SVG edge {render_id!r} has ambiguous endpoints")
    return matches[0]


def _view_box(root: ET.Element) -> dict[str, float]:
    values = root.get("viewBox", "").replace(",", " ").split()
    if len(values) != 4:
        raise MermaidRenderError("Mermaid SVG has no valid viewBox")
    try:
        x, y, width, height = (float(value) for value in values)
    except ValueError as exc:
        raise MermaidRenderError("Mermaid SVG has no valid viewBox") from exc
    if width <= 0 or height <= 0:
        raise MermaidRenderError("Mermaid SVG viewBox is empty")
    return {"x": x, "y": y, "width": width, "height": height}


def _contains(frame: dict[str, float], point: dict[str, float]) -> bool:
    return (
        frame["x"] <= point["x"] <= frame["x"] + frame["width"]
        and frame["y"] <= point["y"] <= frame["y"] + frame["height"]
    )


def _float_attribute(element: ET.Element, name: str) -> float:
    try:
        return float(element.get(name, ""))
    except ValueError as exc:
        raise MermaidRenderError(
            f"Mermaid SVG has an invalid {name} attribute"
        ) from exc


def _node_source_line(source: str, node_id: str) -> int | None:
    # A source hint binds the node's explicit shaped declaration. A bare use
    # such as ``A --> B`` is intentionally not treated as a declaration.
    token = re.compile(
        rf"(?<![A-Za-z0-9_-]){re.escape(node_id)}\s*(?=[\[({{])"
    )
    return _matching_line(source, token)


def _edge_source_line(
    source: str,
    source_id: str,
    target_id: str,
) -> int | None:
    source_token = _identifier_token(source_id)
    target_token = _identifier_token(target_id)
    for number, line in enumerate(source.splitlines(), start=1):
        first = source_token.search(line)
        if first is None:
            continue
        last = None
        for target in target_token.finditer(line, first.end()):
            last = target
        # Every candidate interval is contained in this widest interval. An
        # operator here therefore satisfies the same existential pair test.
        if last is not None and any(line.find(operator, first.end(), last.start()) >= 0
                                    for operator in ("-->", "-.->", "==>", "---")):
            return number
    return None


def _identifier_token(identifier: str) -> re.Pattern[str]:
    return re.compile(
        rf"(?<![A-Za-z0-9_-]){re.escape(identifier)}(?![A-Za-z0-9_-])"
    )


def _group_source_line(source: str, group_id: str) -> int | None:
    token = re.compile(rf"^\s*subgraph\s+{re.escape(group_id)}\b")
    return _matching_line(source, token)


def _matching_line(source: str, token: re.Pattern[str]) -> int | None:
    return next(
        (
            number
            for number, line in enumerate(source.splitlines(), start=1)
            if token.search(line)
        ),
        None,
    )
