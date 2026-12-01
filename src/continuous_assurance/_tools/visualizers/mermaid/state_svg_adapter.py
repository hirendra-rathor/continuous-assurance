"""Fail-closed normalization for Mermaid ``stateDiagram-v2`` SVG output."""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any
import xml.etree.ElementTree as ET

from .errors import MermaidRenderError
from .svg_dom import (
    class_tokens as _class_tokens,
    descendant_with_class as _descendant_with_class,
    element_text as _svg_element_text,
    translation as _translation,
)


_HTML_BREAK = re.compile(r"<br\s*/?>", re.IGNORECASE)
_TRANSITION = re.compile(
    r"^\s*(\[\*\]|[A-Za-z0-9_-]+)\s*-->\s*"
    r"(\[\*\]|[A-Za-z0-9_-]+)"
    r"(?:\s*:\s*(.*))?$"
)
_STATE_DECLARATION = re.compile(
    r'^\s*state\s+"([^"]+)"\s+as\s+([A-Za-z0-9_-]+)\s*$'
)
_NOTE_DECLARATION = re.compile(
    r"^\s*note\s+(left|right)\s+of\s+([A-Za-z0-9_-]+)"
    r"(?:\s*:\s*(.*))?\s*$"
)


@dataclass(frozen=True, slots=True)
class _StateTransition:
    source: str
    target: str
    label: str
    source_line: int
    render_ordinal: int


@dataclass(frozen=True, slots=True)
class _StateNote:
    owner: str
    side: str
    source_line: int
    render_ordinal: int


@dataclass(frozen=True, slots=True)
class _StateSource:
    transitions: tuple[_StateTransition, ...]
    node_lines: dict[str, int]
    node_labels: dict[str, str]
    notes: tuple[_StateNote, ...]


def state_diagram_graph(
    root: ET.Element,
    root_id: str,
    source: str,
) -> dict[str, list[dict[str, Any]]]:
    """Derive state, transition, and attached-note handles from Mermaid SVG."""

    if not root_id:
        raise MermaidRenderError(
            "Mermaid state diagram SVG has no stable root identity"
        )
    role = root.get("aria-roledescription", "")
    if "statediagram" not in _class_tokens(root) or role != "stateDiagram":
        raise MermaidRenderError(
            "Mermaid output does not satisfy the state diagram SVG contract"
        )
    # Mermaid emits a `clusters` wrapper for every state diagram. Only this
    # state-specific class identifies a rendered composite-state region.
    if any(
        "statediagram-cluster" in _class_tokens(element)
        for element in root.iter()
    ):
        raise MermaidRenderError(
            "Nested Mermaid state diagrams are not supported by the interactive contract"
        )

    parsed = _parse_state_source(source)
    nodes = _state_nodes(root, root_id, parsed)
    node_ids = {node["id"] for node in nodes}
    edges = _state_edges(root, root_id, parsed, node_ids)
    annotations = _state_annotations(root, root_id, parsed, node_ids)
    return {
        "nodes": nodes,
        "edges": edges,
        "groups": [],
        "annotations": annotations,
    }


def _parse_state_source(source: str) -> _StateSource:
    transitions: list[_StateTransition] = []
    node_lines: dict[str, int] = {}
    node_labels: dict[str, str] = {}
    notes: list[_StateNote] = []
    in_note = False
    render_ordinal = 0
    for number, line in enumerate(source.splitlines(), start=1):
        stripped = line.strip()
        if in_note:
            if stripped == "end note":
                in_note = False
            continue
        note_match = _NOTE_DECLARATION.match(line)
        if note_match:
            side = note_match.group(1)
            owner = note_match.group(2)
            notes.append(
                _StateNote(
                    owner=owner,
                    side=side,
                    source_line=number,
                    render_ordinal=render_ordinal,
                )
            )
            node_lines.setdefault(owner, number)
            render_ordinal += 1
            in_note = note_match.group(3) is None
            continue
        declaration = _STATE_DECLARATION.match(line)
        if declaration:
            node_id = declaration.group(2)
            label = declaration.group(1)
            previous = node_labels.get(node_id)
            if previous is not None and previous != label:
                raise MermaidRenderError(
                    f"State {node_id!r} has conflicting source declarations"
                )
            node_lines.setdefault(node_id, number)
            node_labels[node_id] = label
            continue
        transition = _TRANSITION.match(stripped)
        if transition:
            source_id = _endpoint_id(transition.group(1), is_source=True)
            target_id = _endpoint_id(transition.group(2), is_source=False)
            transitions.append(
                _StateTransition(
                    source=source_id,
                    target=target_id,
                    label=(transition.group(3) or "").strip(),
                    source_line=number,
                    render_ordinal=render_ordinal,
                )
            )
            node_lines.setdefault(source_id, number)
            node_lines.setdefault(target_id, number)
            render_ordinal += 1
            continue
        if "-->" in line and not stripped.startswith("%%"):
            raise MermaidRenderError(
                f"Unsupported state transition syntax on source line {number}"
            )
    if in_note:
        raise MermaidRenderError("Mermaid state note is not terminated")
    if not transitions:
        raise MermaidRenderError("Mermaid state diagram source contains no transitions")
    return _StateSource(
        transitions=tuple(transitions),
        node_lines=node_lines,
        node_labels=node_labels,
        notes=tuple(notes),
    )


def _endpoint_id(value: str, *, is_source: bool) -> str:
    if value != "[*]":
        return value
    return "__start__" if is_source else "__end__"


def _state_nodes(
    root: ET.Element,
    root_id: str,
    parsed: _StateSource,
) -> list[dict[str, Any]]:
    nodes: list[dict[str, Any]] = []
    seen: set[str] = set()
    prefix = f"{root_id}-state-"
    for element in root.iter():
        classes = _class_tokens(element)
        if "node" not in classes or "statediagram-note" in classes:
            continue
        dom_id = element.get("id", "")
        if not dom_id.startswith(prefix):
            raise MermaidRenderError(
                f"Mermaid state SVG node has unsupported identity {dom_id!r}"
            )
        if "statediagram-state" in classes:
            encoded = dom_id.removeprefix(prefix)
            node_id, separator, ordinal = encoded.rpartition("-")
            if not separator or not node_id or not ordinal.isdigit():
                raise MermaidRenderError(
                    f"Mermaid state SVG node has unsupported identity {dom_id!r}"
                )
            kind = "state"
            label_element = _descendant_with_class(element, "nodeLabel")
            label = _element_text(label_element) or node_id
            source_label = parsed.node_labels.get(node_id)
            if source_label is not None and _normalized_text(source_label) != label:
                raise MermaidRenderError(
                    f"Mermaid state {node_id!r} label does not match its source"
                )
        elif "root_start" in dom_id and _descendant_with_class(
            element, "state-start"
        ) is not None:
            node_id = "__start__"
            kind = "initial"
            label = "Initial state"
        elif "root_end" in dom_id:
            node_id = "__end__"
            kind = "final"
            label = "Final state"
        else:
            raise MermaidRenderError(
                f"Mermaid state SVG node has unsupported identity {dom_id!r}"
            )
        if node_id in seen:
            raise MermaidRenderError(
                f"Mermaid state SVG repeats node identity {node_id!r}"
            )
        point = _translation(element.get("transform", ""))
        if point is None:
            raise MermaidRenderError(
                f"Mermaid state SVG node {node_id!r} has no translated position"
            )
        source_line = parsed.node_lines.get(node_id)
        if source_line is None:
            raise MermaidRenderError(
                f"Mermaid state SVG node {node_id!r} is not declared in source"
            )
        nodes.append(
            {
                "id": node_id,
                "dom_id": dom_id,
                "label": label,
                "kind": kind,
                "point": point,
                "source_line": source_line,
            }
        )
        seen.add(node_id)

    expected = {
        endpoint
        for transition in parsed.transitions
        for endpoint in (transition.source, transition.target)
    }
    missing = sorted(expected - seen)
    if missing:
        raise MermaidRenderError(
            f"Mermaid state SVG is missing source states: {', '.join(missing)}"
        )
    if not nodes:
        raise MermaidRenderError("Mermaid state diagram SVG contains no states")
    return nodes


def _state_edges(
    root: ET.Element,
    root_id: str,
    parsed: _StateSource,
    node_ids: set[str],
) -> list[dict[str, Any]]:
    transition_paths: dict[str, ET.Element] = {}
    for element in root.iter():
        if "transition" not in _class_tokens(element):
            continue
        render_id = element.get("data-id", "")
        dom_id = element.get("id", "")
        if not render_id or not dom_id:
            raise MermaidRenderError(
                "Mermaid state SVG transition has no stable identity"
            )
        if "note-edge" in _class_tokens(element):
            continue
        if render_id in transition_paths:
            raise MermaidRenderError(
                f"Mermaid state SVG repeats transition identity {render_id!r}"
            )
        transition_paths[render_id] = element

    parents = {child: parent for parent in root.iter() for child in parent}
    label_elements: dict[str, ET.Element] = {}
    for element in root.iter():
        if "label" not in _class_tokens(element) or not element.get("data-id"):
            continue
        render_id = element.get("data-id", "")
        if render_id in label_elements:
            raise MermaidRenderError(
                f"Mermaid state SVG repeats transition label identity {render_id!r}"
            )
        label_elements[render_id] = element
    existing_ids = {
        element.get("id", "") for element in root.iter() if element.get("id")
    }
    mapped_render_ids: set[str] = set()
    edges: list[dict[str, Any]] = []
    for transition in parsed.transitions:
        ordinal = transition.render_ordinal
        if transition.source not in node_ids or transition.target not in node_ids:
            raise MermaidRenderError(
                f"Mermaid state transition {ordinal} has an unavailable endpoint"
            )
        if transition.source == transition.target:
            render_ids = [
                f"{transition.source}-cyclic-special-1",
                f"{transition.source}-cyclic-special-mid",
                f"{transition.source}-cyclic-special-2",
            ]
        else:
            render_ids = [f"edge{ordinal}"]

        claimed = sorted(set(render_ids) & mapped_render_ids)
        if claimed:
            raise MermaidRenderError(
                f"Mermaid state transition {ordinal} reuses rendered segments: "
                + ", ".join(claimed)
            )

        paths: list[ET.Element] = []
        wrappers: list[ET.Element] = []
        texts: list[str] = []
        for segment, render_id in enumerate(render_ids):
            path = transition_paths.get(render_id)
            if path is None:
                raise MermaidRenderError(
                    f"Mermaid state transition {ordinal} is missing rendered segment {render_id!r}"
                )
            label_element = label_elements.get(render_id)
            if label_element is None:
                raise MermaidRenderError(
                    f"Mermaid state transition {ordinal} has no rendered label handle"
                )
            wrapper = _ancestor_with_class(label_element, parents, "edgeLabel")
            if wrapper is None:
                raise MermaidRenderError(
                    f"Mermaid state transition {ordinal} has no label wrapper"
                )
            if not wrapper.get("id"):
                candidate = f"{root_id}-state-edge-label-{ordinal}-{segment}"
                if candidate in existing_ids:
                    raise MermaidRenderError(
                        f"Mermaid state transition label identity {candidate!r} is not unique"
                    )
                wrapper.set("id", candidate)
                existing_ids.add(candidate)
            paths.append(path)
            wrappers.append(wrapper)
            text = _element_text(label_element)
            if text:
                texts.append(text)
            mapped_render_ids.add(render_id)

        distinct_texts = set(texts)
        if len(distinct_texts) > 1:
            raise MermaidRenderError(
                f"Mermaid state transition {ordinal} has inconsistent rendered labels"
            )
        rendered_label = texts[0] if texts else ""
        if _normalized_text(transition.label) != _normalized_text(rendered_label):
            raise MermaidRenderError(
                f"Mermaid state transition {ordinal} label does not match its source"
            )
        label_wrapper = next(
            (
                wrapper
                for wrapper, render_id in zip(wrappers, render_ids, strict=True)
                if _element_text(label_elements[render_id])
            ),
            wrappers[0],
        )
        edges.append(
            {
                "id": f"state-edge-{ordinal}",
                "dom_id": paths[0].get("id", ""),
                "dom_ids": [path.get("id", "") for path in paths],
                "render_id": render_ids[0],
                "render_ids": render_ids,
                "label_dom_id": label_wrapper.get("id", ""),
                "label_dom_ids": [wrapper.get("id", "") for wrapper in wrappers],
                "source": transition.source,
                "target": transition.target,
                "label": rendered_label,
                "direction": "forward",
                "source_line": transition.source_line,
            }
        )

    unmatched = sorted(set(transition_paths) - mapped_render_ids)
    if unmatched:
        raise MermaidRenderError(
            "Mermaid state SVG contains unmapped transitions: "
            + ", ".join(unmatched)
        )
    return edges


def _state_annotations(
    root: ET.Element,
    root_id: str,
    parsed: _StateSource,
    node_ids: set[str],
) -> list[dict[str, Any]]:
    note_edges = [
        element
        for element in root.iter()
        if "note-edge" in _class_tokens(element)
    ]
    annotations: list[dict[str, Any]] = []
    mapped_edges: set[str] = set()
    prefix = f"{root_id}-state-"
    source_notes = {
        (note.owner, note.render_ordinal): note for note in parsed.notes
    }
    for element in root.iter():
        if "statediagram-note" not in _class_tokens(element):
            continue
        dom_id = element.get("id", "")
        if not dom_id.startswith(prefix):
            raise MermaidRenderError(
                f"Mermaid state note has unsupported identity {dom_id!r}"
            )
        encoded = dom_id.removeprefix(prefix)
        owner_id, separator, note_number = encoded.partition("----note-")
        if not separator or not owner_id or not note_number.isdigit():
            raise MermaidRenderError(
                f"Mermaid state note has unsupported identity {dom_id!r}"
            )
        if owner_id not in node_ids:
            raise MermaidRenderError(
                f"Mermaid state note refers to unavailable state {owner_id!r}"
            )
        source_note = source_notes.get((owner_id, int(note_number)))
        if source_note is None:
            raise MermaidRenderError(
                f"Mermaid state note {dom_id!r} is not declared in source"
            )
        if source_note.side == "right":
            expected_edge_id = f"{owner_id}-{owner_id}----note-{note_number}"
        else:
            expected_edge_id = f"{owner_id}----note-{note_number}-{owner_id}"
        matching_edges = [
            edge
            for edge in note_edges
            if edge.get("data-id", "") == expected_edge_id
        ]
        if len(matching_edges) != 1:
            raise MermaidRenderError(
                f"Mermaid state note {dom_id!r} has no unique connector"
            )
        connector = matching_edges[0]
        connector_id = connector.get("id", "")
        if not connector_id:
            raise MermaidRenderError(
                f"Mermaid state note {dom_id!r} connector has no stable identity"
            )
        point = _translation(element.get("transform", ""))
        if point is None:
            raise MermaidRenderError(
                f"Mermaid state note {dom_id!r} has no translated position"
            )
        label_element = _descendant_with_class(element, "noteLabel")
        annotations.append(
            {
                "id": f"state-note-{note_number}",
                "dom_id": dom_id,
                "edge_dom_id": connector_id,
                "owner_id": owner_id,
                "label": _element_text(label_element) or f"Note for {owner_id}",
                "point": point,
                "source_line": source_note.source_line,
            }
        )
        mapped_edges.add(connector_id)

    if len(annotations) != len(parsed.notes):
        raise MermaidRenderError(
            "Mermaid state SVG notes do not match the source declarations"
        )
    unmatched_edges = sorted(
        edge.get("id", "") for edge in note_edges if edge.get("id") not in mapped_edges
    )
    if unmatched_edges:
        raise MermaidRenderError(
            "Mermaid state SVG contains unmapped note connectors: "
            + ", ".join(unmatched_edges)
        )
    return annotations


def _ancestor_with_class(
    element: ET.Element,
    parents: dict[ET.Element, ET.Element],
    class_name: str,
) -> ET.Element | None:
    current = parents.get(element)
    while current is not None:
        if class_name in _class_tokens(current):
            return current
        current = parents.get(current)
    return None


def _element_text(element: ET.Element | None) -> str:
    return _normalized_text(_svg_element_text(element))


def _normalized_text(value: str) -> str:
    return " ".join(_HTML_BREAK.sub(" · ", value).split())
