"""Unit checks of the shared Mermaid SVG boundary, including CSS and namespaces.

Synthetic renderer output isolates allowlist decisions; the Mermaid integration
suite inserts the same hostile fixture through the production browser mount.
"""

from pathlib import Path
import xml.etree.ElementTree as ET

import pytest

from continuous_assurance._tools.visualizers.mermaid.errors import MermaidRenderError
from continuous_assurance._tools.visualizers.mermaid.svg_adapter import adapt_render_only_svg
from continuous_assurance._tools.visualizers.mermaid.svg_sanitizer import SVG, HTML

FIXTURE = Path(__file__).resolve().parents[2] / 'fixtures/visualizers/hostile.svg'


def adapt(svg):
    return adapt_render_only_svg(svg, source='', repo_path='fixture.mmd')['svg']


def test_hostile_svg_loses_active_subtrees_attributes_and_css():
    output = adapt(FIXTURE.read_text())
    root = ET.fromstring(output)
    assert 'svg-attack.invalid' not in output
    assert 'capability-probe' not in output
    assert 'window.__svgExecuted' not in output
    assert 'Readable' in output and '日本語' in output and 'tail label' in output
    assert root.find(f'.//{{{HTML}}}b') is not None
    assert root.find(f'.//{{{SVG}}}a[@href="#safe-target"]') is not None
    assert root.find(f'.//{{{SVG}}}rect').get('marker-end') == 'url(#arrow)'
    assert root.find(f'.//{{{SVG}}}style').text == '#hostile .safe{fill:#123456;stroke:rgb(1,2,3);}'
    assert not any(name.startswith('on') or name in {'src', 'srcdoc', 'data', 'action', 'formaction', 'target'}
                   for e in root.iter() for name in e.attrib)


@pytest.mark.parametrize('namespace', ['', 'urn:not-svg', HTML])
def test_root_must_use_the_svg_namespace(namespace):
    with pytest.raises(MermaidRenderError, match='SVG'):
        adapt(f'<svg xmlns="{namespace}" viewBox="0 0 100 100"/>')


@pytest.mark.parametrize('style', [
    r'fill:u\72l(https://svg-attack.invalid/x)',
    'fill:url("data:image/svg+xml,active")',
    'fill:var(--injected)', 'filter:var(--injected)',
    'cursor:url(#local),auto', 'background-image:image-set("/capability-probe")',
    'animation:swap 1ms', '--injected:url(/capability-probe)',
    'fill:expression(alert(1))', 'fill:url(/**/https://svg-attack.invalid/x)',
    'fill:url("https://svg-attack.invalid/x"', 'fill:url(https://svg-attack.invalid/x);stroke:red',
])
def test_css_rejects_capabilities_and_malformed_values(style):
    escaped = style.replace('&', '&amp;').replace('"', '&quot;')
    root = ET.fromstring(adapt(f'<svg xmlns="{SVG}" id="test" viewBox="0 0 10 10"><rect style="{escaped}"/></svg>'))
    assert root[0].get('style', '') in {'', 'stroke:red;'}


def test_styles_keep_mermaid_selectors_and_local_paint_references():
    source = f'''<svg xmlns="{SVG}" id="test" viewBox="0 0 10 10">
      <style>#test .node&gt;*,#test [data-look="neo"].node rect{{fill:rgb(1,2,3)!important;filter:drop-shadow(1px 2px 2px rgba(1,2,3,1));}}</style>
      <path fill="url(#gradient)" marker-end="url('#arrow')" style="stroke-width:3px"/>
    </svg>'''
    root = ET.fromstring(adapt(source))
    assert 'drop-shadow' in root[0].text and '!important' in root[0].text
    assert root[1].get('fill') == 'url(#gradient)'
    assert root[1].get('marker-end') == "url('#arrow')"
    assert root[1].get('style') == 'stroke-width:3px;'
