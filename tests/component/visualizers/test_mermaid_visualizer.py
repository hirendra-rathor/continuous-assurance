"""Component checks for Design Explorer's Mermaid adapter over captured source and SVG.

Small SVG fixtures exercise family selection, state labels and the render-only fallback.
The integration smoke suite runs the actual Mermaid CLI.
"""

import pytest

from continuous_assurance._tools.visualizers.mermaid.adapter import adapt_diagram
from continuous_assurance._tools.visualizers.mermaid.errors import MermaidRenderError
from continuous_assurance._tools.visualizers.mermaid.kinds import diagram_kind
from continuous_assurance._tools.visualizers.mermaid.svg_adapter import adapt_rendered_svg


@pytest.mark.parametrize("family", ["sequenceDiagram", "stateDiagram-v2", "mindmap"])
def test_diagram_without_interactive_handles_keeps_its_rendered_label(family: str) -> None:
    source = f"%% comment before the diagram declaration\n{family}\n"
    svg = '<svg xmlns="http://www.w3.org/2000/svg" id="view" viewBox="0 0 80 40"><text>Diagram</text></svg>'
    result = adapt_diagram(
        source=source, rendered_svg=svg, repo_path="docs/view.mmd",
        label="View", kind=diagram_kind(source),
    )
    assert result["kind"] == family
    assert not result["interactive"]
    assert result["graph"]["nodes"] == []
    assert "Diagram</text>" in result["svg"]


def _state_svg(*, label: str | None = None, path: bool = True) -> str:
    transition = '<path class="transition" id="view-edge0" data-id="edge0"/>' if path else ""
    group = "" if label is None else (
        f'<g class="edgeLabel" id="caption"><g class="label" data-id="edge0"><text>{label}</text></g></g>'
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" id="view" viewBox="0 0 80 40"
        class="statediagram" aria-roledescription="stateDiagram">
        <g class="node statediagram-state" id="view-state-A-0" transform="translate(10,10)"/>
        <g class="node statediagram-state" id="view-state-B-1" transform="translate(50,10)"/>
        {transition}{group}
    </svg>"""


@pytest.mark.parametrize("label", [None, "", "start"])
def test_state_transition_keeps_its_path_with_or_without_a_label_group(label):
    source = "stateDiagram-v2\nA --> B" + (f": {label}" if label else "")
    result = adapt_diagram(
        source=source, rendered_svg=_state_svg(label=label), repo_path="state.mmd",
        label="State", kind="stateDiagram-v2",
    )
    assert result["interactive"]
    edge, = result["graph"]["edges"]
    assert (edge["source"], edge["target"], edge["dom_id"]) == ("A", "B", "view-edge0")
    assert edge["label"] == (label or "")
    assert edge["label_dom_id"] == ("" if label is None else "caption")
    assert edge["label_dom_ids"] == ([] if label is None else ["caption"])


@pytest.mark.parametrize("transition,svg,reason", [
    ("A --> B: start", _state_svg(), "has no rendered label handle"),
    ("A --> B", _state_svg(label="unexpected"), "label does not match its source"),
    ("A --> B", _state_svg(path=False), "is missing rendered segment 'edge0'"),
])
def test_state_transition_requires_a_path_and_matching_source_text(transition, svg, reason):
    data = dict(source=f"stateDiagram-v2\n{transition}", repo_path="state.mmd", kind="stateDiagram-v2")
    with pytest.raises(MermaidRenderError, match=reason):
        adapt_rendered_svg(svg, **data)
    result = adapt_diagram(rendered_svg=svg, label="State", **data)
    assert not result["interactive"]
    assert result["graph"]["edges"] == []
