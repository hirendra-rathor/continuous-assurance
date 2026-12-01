"""Unit checks for linked flowchart nodes in the shared Mermaid SVG adapter.

Synthetic renderer output isolates coordinate normalization and rejection of
unsupported wrappers. Source mapping covers repeated identifiers, ambiguous
edge endpoints and state transitions. The Mermaid smoke test uses the real CLI.
"""

import xml.etree.ElementTree as ET

import pytest

from continuous_assurance._tools.visualizers.mermaid.errors import MermaidRenderError
from continuous_assurance._tools.visualizers.mermaid import svg_adapter
from continuous_assurance._tools.visualizers.mermaid.svg_adapter import adapt_rendered_svg


def svg(wrapper="translate(20, 30)", node=""):
    return f'<svg xmlns="http://www.w3.org/2000/svg" id="test" class="flowchart" aria-roledescription="flowchart-v2" viewBox="0 0 200 100"><a href="meaning.md" transform="{wrapper}"><g class="node" id="test-flowchart-A-0" {node}><rect width="50" height="30"/><text class="nodeLabel">Alpha</text></g></a></svg>'


@pytest.mark.parametrize(("transform", "point"), [("", {"x":20,"y":30}), ('transform=" translate(3, -4) "', {"x":23,"y":26})])
def test_link_translation_moves_to_the_canvas_node(transform, point):
    result = adapt_rendered_svg(svg(node=transform), source="flowchart LR\n A[Alpha]", repo_path="view.mmd", kind="flowchart")
    assert result["graph"]["nodes"][0]["point"] == point
    root = ET.fromstring(result["svg"])
    anchor = next(e for e in root.iter() if e.tag.endswith("}a"))
    assert "transform" not in anchor.attrib
    assert "href" not in anchor.attrib
    assert list(anchor)[0].get("transform") == f"translate({float(point['x'])}, {float(point['y'])})"


@pytest.mark.parametrize(("rendered", "message"), [
    (svg(wrapper="rotate(30)"), "wrap one node"),
    (svg().replace('class="node"', 'class="other"'), "wrap one node"),
    (svg(node='transform="scale(2)"'), "unsupported transform"),
    (svg(wrapper="translate(20,30) scale(1.5)"), "wrap one node"),
    (svg(wrapper="rotate(90) translate(10,20)"), "wrap one node"),
    (svg(wrapper="translate(10,20) translate(3,4)"), "wrap one node"),
    (svg(node='transform="translate(10,20) rotate(90)"'), "unsupported transform"),
    (svg(node='transform="scale(1.5) translate(10,20)"'), "unsupported transform"),
])
def test_unsupported_link_transforms_are_rejected(rendered, message):
    with pytest.raises(MermaidRenderError, match=message):
        adapt_rendered_svg(rendered, source="flowchart LR\n A[Alpha]", repo_path="view.mmd", kind="flowchart")


@pytest.mark.parametrize('count', [1000, 2000])
def test_edge_source_mapping_visits_occurrences_linearly(monkeypatch, count):
    from continuous_assurance._tools.visualizers.mermaid import svg_adapter

    original = svg_adapter._identifier_token
    visits = 0

    class Pattern:
        def __init__(self, identity):
            self.pattern = original(identity)

        def search(self, text):
            return self.pattern.search(text)

        def finditer(self, *args):
            nonlocal visits
            for match in self.pattern.finditer(*args):
                visits += 1
                yield match

    monkeypatch.setattr(svg_adapter, '_identifier_token', Pattern)
    source = 'flowchart LR\n%% ' + 'A ' * count + 'B ' * count + '\nA --> B\n'
    assert svg_adapter._edge_source_line(source, 'A', 'B') == 3
    assert visits <= count + 1


@pytest.mark.parametrize('line,source,target,found', [
    ('A[x] --> B[y]', 'A', 'B', True),
    ('A --- B', 'A', 'B', True), ('A -.-> B', 'A', 'B', True),
    ('A ==> B', 'A', 'B', True), ('A --> A', 'A', 'A', True),
    ('prefixA --> Bsuffix', 'A', 'B', False),
    ('B --> A', 'A', 'B', False), ('A B -->', 'A', 'B', False),
])
def test_edge_source_hints_preserve_identifier_and_operator_semantics(line, source, target, found):
    from continuous_assurance._tools.visualizers.mermaid.svg_adapter import _edge_source_line

    assert _edge_source_line(line, source, target) == (1 if found else None)


def test_edge_endpoint_resolution_probes_only_possible_identifier_splits():
    class CountedNames(set):
        reads = 0

        def __contains__(self, name):
            self.reads += 1
            return super().__contains__(name)

        def __iter__(self):
            pytest.fail("an edge scanned the node inventory")

    names = {f"Node{i}" for i in range(4000)} | {"a_b", "c_d"}
    lengths = {len(name) for name in names}
    index = CountedNames(names)
    assert svg_adapter._edge_endpoints("L_a_b_c_d_0", index, lengths) == ("a_b", "c_d")
    assert index.reads == 2


@pytest.mark.parametrize("edge,names,reason", [
    ("other", {"a", "b"}, "unsupported identity"),
    ("L_a_b_c_1", {"a", "b"}, "ambiguous endpoints"),
    ("L_a_b_c_1", {"a", "a_b", "b_c", "c"}, "ambiguous endpoints"),
])
def test_edge_endpoint_failures_preserve_their_diagnostics(edge, names, reason):
    with pytest.raises(MermaidRenderError, match=reason):
        svg_adapter._edge_endpoints(edge, names, {len(name) for name in names})


def test_state_transition_whitespace_keeps_label_and_source_line():
    from continuous_assurance._tools.visualizers.mermaid.state_svg_adapter import _parse_state_source

    padding = ' ' * 50_000
    parsed = _parse_state_source('stateDiagram-v2\n  A --> B : x' + padding + 'y  \nB --> [*]   ')
    assert [(t.source, t.target, t.label, t.source_line) for t in parsed.transitions][:1] == [
        ('A', 'B', 'x' + padding + 'y', 2)]
    assert parsed.transitions[1].label == ''
