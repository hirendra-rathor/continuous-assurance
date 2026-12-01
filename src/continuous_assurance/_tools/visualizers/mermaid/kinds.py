"""Classify captured Mermaid source for Design Explorer rendering."""

import re


_DIAGRAM_DIRECTIVE = re.compile(
    r"^(flowchart|graph|sequenceDiagram|stateDiagram(?:-v2)?|classDiagram|"
    r"erDiagram|journey|gantt|pie|mindmap|timeline|gitGraph|C4\w*)\b"
)
_STATE_DIAGRAM_KINDS = frozenset({"stateDiagram-v2"})
_MINDMAP_KINDS = frozenset({"mindmap"})
_INTERACTIVE_KINDS = (
    frozenset({"flowchart", "graph"})
    | _STATE_DIAGRAM_KINDS
    | _MINDMAP_KINDS
)


def diagram_is_interactive(kind: str) -> bool:
    """Return whether the viewer defines an interaction contract for a family."""

    return kind in _INTERACTIVE_KINDS


def diagram_is_state(kind: str) -> bool:
    """Return whether a Mermaid family uses state-machine terminology."""

    return kind in _STATE_DIAGRAM_KINDS


def diagram_is_mindmap(kind: str) -> bool:
    """Return whether a Mermaid family carries a topic hierarchy."""

    return kind in _MINDMAP_KINDS


def diagram_reports_regions(kind: str) -> bool:
    """Return whether the family exposes region counts in viewer summaries."""

    return not diagram_is_mindmap(kind)


def diagram_kind(source: str) -> str:
    """Return the declared Mermaid family without interpreting its graph."""

    for line in source.splitlines():
        candidate = line.strip()
        if not candidate or candidate.startswith("%%"):
            continue
        match = _DIAGRAM_DIRECTIVE.match(candidate)
        return match.group(1) if match else "unknown"
    return "unknown"
