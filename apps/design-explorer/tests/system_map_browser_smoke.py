"""Qualify the System Map in Chrome against real captured corpus claims.

This application test covers entry, disclosure, cross-Perspective exploration,
guided design scopes, concept dependencies, article return, keyboard controls,
and narrow-screen layout.
"""

from pathlib import Path
import shutil

import pytest

from tests.lifecycle_test_support import register_fixture
import yaml

from browser_smoke_support import browser_executable, run_browser_scenario
from continuous_assurance_design_explorer.runtime import DesignExplorerRuntime
from tests.integration.lenses.compact_support import navigation_inputs, compact_inputs
from test_reconciled_connections import (
    connected_runtime, compilation_inputs, workspace_inputs, repository, ready,
)
from design_explorer_test_support import REPO_ROOT, prepare_recorded_source, record_model_validation, running_server


@pytest.fixture
def validation_inputs(navigation_inputs):
    # Article navigation remains available independently of the claims table.
    path = navigation_inputs.corpus / "architecture/architectural-participants/example.md"
    text = path.read_text().replace(
        "returning the accepted ID or a rejection.",
        "returning the accepted ID or a rejection. See [role details](#role-and-scope) "
        "and [submission requirements](../../domain/required-capabilities/example.md#capability-description).",
    )
    path.write_text(text)
    navigation_inputs.commit()
    return navigation_inputs


def test_system_map_in_browser(connected_runtime, tmp_path):
    ready(connected_runtime)
    with running_server(runtime=connected_runtime) as explorer:
        run_browser_scenario([
            'node', str(Path(__file__).with_name('system_map_browser.mjs')),
            explorer.origin + '/', str(explorer.launch_file),
            browser_executable(), str(tmp_path / 'system-map.png'),
        ], cwd=REPO_ROOT)


def test_follow_concept_dependency_in_browser(tmp_path):
    package = REPO_ROOT / "modelers/compact"
    fixture = package / "qualification/fixtures/room-calendar"
    source = tmp_path / "calendar"
    source.mkdir()
    shutil.copy2(fixture / "room_calendar.py", source)
    prepare_recorded_source(source)
    model = register_fixture(source) / "model"
    shutil.copytree(fixture / "model", model)
    # A recorded workspace can cite the local checkout as well as URI evidence.
    context_path = model / "source-references.yaml"
    context = yaml.safe_load(context_path.read_text())
    repeat = next(ref for ref in context["source_reference"] if ref["id"] == "calendar:repeat")
    del repeat["uri"], repeat["revision"]
    repeat.update(source="local-files", repository="repo:fixture", path="room_calendar.py",
                  lines={"start": 34, "end": 38})
    context_path.write_text(yaml.safe_dump(context))
    _, report = record_model_validation(source, modeler_root=package)
    assert report["outcome"] == "pass", report["diagnostics"]
    runtime = DesignExplorerRuntime(REPO_ROOT, source_root=source, modeler_root=package)
    with running_server(runtime=runtime) as explorer:
        run_browser_scenario([
            "node", str(Path(__file__).with_name("system_map_concept_dependencies_browser.mjs")),
            explorer.origin, str(explorer.launch_file), browser_executable(),
        ], cwd=REPO_ROOT)
