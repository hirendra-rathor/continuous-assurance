"""Exercise connected corpus navigation and supporting evidence in real Chrome.

The shared integration fixture supplies local model files and real policies;
this smoke test owns browser disclosure, pagination and stale-link recovery.
"""

from pathlib import Path

import pytest
import yaml

from browser_smoke_support import browser_executable, run_browser_scenario
from test_connected_views import connected_runtime, lens_inputs, compact_inputs, ready
from test_snapshot_store import compilation_inputs, workspace_inputs, repository
from design_explorer_test_support import REPO_ROOT, running_server


@pytest.fixture
def validation_inputs(lens_inputs):
    inputs = lens_inputs
    context_path = inputs.corpus / "source-references.yaml"
    context = yaml.safe_load(context_path.read_text())
    context["source_reference"].append({**context["source_reference"][0],
        "id": "demo:evidence/benchmark", "title": "Independent claim benchmark"})
    context_path.write_text(yaml.safe_dump(context, sort_keys=False))
    source = inputs.corpus / "subsystem-design/local-capabilities/example.md"
    article, table = source.read_text().split("\n## relationships")
    source.write_text(article + "\n## relationships" + table.replace("example:put", "demo:evidence/benchmark"))
    inputs.commit()
    return inputs


def test_connected_views_in_browser(connected_runtime):
    ready(connected_runtime)
    with running_server(runtime=connected_runtime) as explorer:
        run_browser_scenario([
            "node", str(Path(__file__).with_name("connected_views_browser.mjs")),
            explorer.origin + "/", str(explorer.launch_file),
            browser_executable(),
        ], cwd=REPO_ROOT)
