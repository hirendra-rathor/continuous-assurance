"""Qualify sanitized Mermaid output in the Design Explorer reader's HTML iframe sink.

This integration uses the real renderer, shared HTTP policy, and production
reader modules. Small diagram payloads isolate browser parsing and capabilities
from corpus acquisition, which the captured-reading journeys exercise.
"""

import os
from pathlib import Path
import threading

from browser_smoke_support import browser_executable, run_browser_scenario
from continuous_assurance._tools.visualizers.core.web import VisualizerApplication, VisualizerServer
from continuous_assurance._tools.visualizers.mermaid.svg_adapter import adapt_render_only_svg, render_mermaid_source
from continuous_assurance_design_explorer.server import APPLICATION


def test_reader_iframe_keeps_sanitized_diagrams_inert_and_readable(tmp_path):
    repo = Path(__file__).resolve().parents[3]
    index = tmp_path / "index.html"
    index.write_text(
        '<!doctype html><meta charset="utf-8"><title>Reader SVG boundary</title>'
        '<link rel="stylesheet" href="/assets/continuous-assurance/continuous-assurance.css">'
        '<link rel="stylesheet" href="/assets/design-explorer/theme-shell.css">'
        '<main id="continuousAssuranceApp" class="ca-app"></main>'
    )
    diagrams = {"/hostile": adapt_render_only_svg(
        (repo / "tests/fixtures/visualizers/hostile.svg").read_text(), source="", repo_path="hostile.mmd",
    )}
    for name, source in [
        ("flowchart", 'flowchart LR\n A["<b>Bold</b><br/>日本語"] --> B[Beta]\n'),
        ("state", 'stateDiagram-v2\n [*] --> Ready\n Ready --> Working: start\n Working --> [*]\n'),
    ]:
        svg = render_mermaid_source(source, os.environ.get("MMDC", "mmdc"))
        diagrams["/" + name] = adapt_render_only_svg(
            svg, source=source, repo_path=f"{name}.mmd",
        )
    for path, diagram in diagrams.items():
        diagram.update(source="Captured diagram source", source_file={"repository": "repo:test", "path": path + ".mmd"})
    application = VisualizerApplication(
        index, APPLICATION.static_mounts,
        {path: lambda request, config: diagrams[request.path] for path in diagrams}, {"ok": True},
    )
    with VisualizerServer(("127.0.0.1", 0), None, application) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            run_browser_scenario([
                "node", str(Path(__file__).with_name("diagram_safety_browser.mjs")),
                f"http://127.0.0.1:{server.server_port}", browser_executable(),
            ], cwd=repo, timeout=90)
        finally:
            server.shutdown()
            thread.join(timeout=5)
