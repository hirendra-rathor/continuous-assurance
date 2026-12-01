"""Component checks for Design Explorer's Mermaid adapter over captured source and SVG.

Small SVG fixtures exercise family selection and the render-only fallback.
The integration smoke suite runs the actual Mermaid CLI.
"""

import pytest

from continuous_assurance._tools.visualizers.mermaid.adapter import adapt_diagram
from continuous_assurance._tools.visualizers.mermaid.kinds import diagram_kind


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
