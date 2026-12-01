"""Exercise the installed Mermaid CLI through the application's SVG adapter."""

from __future__ import annotations

import os
from pathlib import Path
import shutil

import pytest

from continuous_assurance._tools.visualizers.mermaid.adapter import adapt_diagram
from continuous_assurance._tools.visualizers.mermaid.errors import MermaidRenderError
from continuous_assurance._tools.visualizers.mermaid.svg_adapter import render_mermaid_source


def _mmdc() -> str:
    command = os.environ.get("MMDC", "mmdc")
    if not command.strip() or shutil.which(command) is None:
        raise RuntimeError(f"MMDC does not identify an executable: {command!r}")
    return command


def test_flowchart_renders_with_navigable_nodes_and_edges() -> None:
    source = 'flowchart LR\n  Source[Source] --> Assurance[Assurance]\n  click Source "meaning.md" "Read meaning"\n'
    diagram = adapt_diagram(
        source=source,
        rendered_svg=render_mermaid_source(source, _mmdc()),
        repo_path="validation-smoke.mmd",
        label="Validation smoke",
        kind="flowchart",
    )

    assert "<svg" in diagram["svg"]
    assert diagram["interactive"] is True
    assert diagram["view_box"]["width"] > 0
    assert len(diagram["graph"]["nodes"]) == 2
    assert len(diagram["graph"]["edges"]) == 1
    node_ids = {node["id"] for node in diagram["graph"]["nodes"]}
    edge = diagram["graph"]["edges"][0]
    assert edge["source"] in node_ids
    assert edge["target"] in node_ids
    assert "meaning.md" not in diagram["svg"]


def test_invalid_mermaid_is_reported_as_a_render_failure() -> None:
    with pytest.raises(MermaidRenderError, match="Mermaid rendering failed"):
        render_mermaid_source("this is not a Mermaid diagram", _mmdc())


def test_installed_renderer_runs_independently_of_checkout_configuration(monkeypatch):
    from continuous_assurance import private_workspace

    command = _mmdc()
    # Keep the parent short enough for Chromium's Linux singleton socket, while
    # exercising configuration discovery in both checkout and launch parents.
    with private_workspace.private_directory(prefix="mmdc-") as parent:
        checkout = parent / "checkout"
        checkout.mkdir()
        (checkout / "package.json").write_text('{"puppeteer":{"defaultBrowser":"unavailable"}}')
        (parent / ".puppeteerrc.json").write_text("invalid json")
        if os.name != "nt":
            check = private_workspace.trusted_directory
            monkeypatch.setattr(private_workspace, "trusted_directory",
                                lambda _path, **options: check(parent, **options))
        monkeypatch.chdir(checkout)
        svg = render_mermaid_source("flowchart LR\n Isolated --> Render", command, (checkout,))
        assert "Isolated" in svg and "Render" in svg


def test_missing_mermaid_cli_is_reported_as_a_render_failure(tmp_path: Path) -> None:
    with pytest.raises(MermaidRenderError, match="Mermaid CLI executable was not found"):
        render_mermaid_source("flowchart LR\n  A --> B", str(tmp_path / "missing-mmdc"))


@pytest.mark.parametrize("command", ["", "   ", "/missing/mermaid-executable"])
def test_invalid_mmdc_override_has_a_configuration_error(
    monkeypatch: pytest.MonkeyPatch, command: str,
) -> None:
    monkeypatch.setenv("MMDC", command)
    with pytest.raises(RuntimeError, match="MMDC does not identify an executable"):
        _mmdc()


def test_mmdc_uses_the_application_path_lookup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    executable = tmp_path / "mmdc"
    executable.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    executable.chmod(0o755)
    monkeypatch.delenv("MMDC", raising=False)
    monkeypatch.setenv("PATH", str(tmp_path))
    assert _mmdc() == "mmdc"


def test_sanitized_svg_in_the_production_browser_mount(tmp_path):
    """Real renderer labels and controls remain usable; hostile SVG has no capability."""
    import threading
    from browser_smoke_support import browser_executable, run_browser_scenario
    from continuous_assurance._tools.visualizers.core.web import (
        StaticMount, VisualizerApplication, VisualizerServer, visualizer_static_mounts,
    )
    from continuous_assurance._tools.visualizers.mermaid.config import STATIC_ROOT
    from continuous_assurance._tools.visualizers.mermaid.svg_adapter import adapt_render_only_svg

    repo = Path(__file__).resolve().parents[3]
    index = tmp_path / 'index.html'
    index.write_text('<!doctype html><title>SVG boundary probe</title>'
                     '<svg id="diagramCanvas" width="1000" height="650"></svg>')
    hostile = adapt_render_only_svg((repo / 'tests/fixtures/visualizers/hostile.svg').read_text(),
                                   source='', repo_path='hostile.mmd')
    hostile.update(kind='sequenceDiagram', interactive=False)
    diagrams = {'/hostile': hostile}
    for name, kind, source in [
        ('flowchart', 'flowchart', 'flowchart LR\n A["<b>Bold</b><br/>日本語"] -->|label| B[Beta]\n'
         ' classDef selected fill:#abcdef,stroke:#123456,stroke-width:3px\n class A selected\n'),
        ('state', 'stateDiagram-v2', 'stateDiagram-v2\n [*] --> Ready\n Ready --> Working: start\n Working --> [*]\n'),
    ]:
        diagram = adapt_diagram(
            source=source, rendered_svg=render_mermaid_source(source, _mmdc()),
            repo_path=f"{name}.mmd", label=name, kind=kind,
        )
        assert diagram['interactive'], diagram
        assert diagram['graph']['edges']
        diagrams['/' + name] = diagram
    application = VisualizerApplication(index, visualizer_static_mounts(tmp_path, extras=(
        StaticMount('/mermaid-core/', STATIC_ROOT),
    )), {path: lambda request, config: diagrams[request.path] for path in diagrams}, {'ok': True})
    with VisualizerServer(('127.0.0.1', 0), None, application) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            run_browser_scenario([
                'node', str(Path(__file__).with_name('svg_safety_browser.mjs')),
                f'http://127.0.0.1:{server.server_port}', browser_executable(),
            ], cwd=repo, timeout=90)
        finally:
            server.shutdown()
            thread.join(timeout=5)
