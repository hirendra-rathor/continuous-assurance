"""Exercise reconciled incoming claims and rollups in the real Design Explorer browser.

The shared six-area fictional publication uses real compilation and policies;
this layer verifies controls, directed links, evidence pages, and mixed endpoints.
"""

from pathlib import Path
from urllib.parse import urlencode

import pytest

from browser_smoke_support import browser_executable, run_browser_scenario
from tests.integration.lenses.compact_support import navigation_inputs, compact_inputs
from test_reconciled_connections import (
    connected_runtime, compilation_inputs,
    workspace_inputs, repository, validation_inputs, ready,
)
from design_explorer_test_support import REPO_ROOT, running_server




def test_reconciled_navigation_in_browser(connected_runtime, tmp_path):
    snapshot = ready(connected_runtime)["snapshot_id"]
    with running_server(runtime=connected_runtime) as explorer:
        run_browser_scenario([
            "node", str(Path(__file__).with_name("reconciled_navigation_browser.mjs")),
            explorer.origin + "/continuous-assurance/facet-connection/?" + urlencode({
                "snapshot_id": snapshot,
                "focus_id": "perspective:architecture:architectural-participants/example:role-and-scope",
            }), str(explorer.launch_file), browser_executable(), str(tmp_path / "reconciled-navigation.png"),
        ], cwd=REPO_ROOT)
